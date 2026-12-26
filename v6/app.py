"""CONTRA 6.1, single-user service. Run as v6.app:app from source root."""
import asyncio, hashlib, hmac, json, os, re, secrets
from pathlib import Path
from functools import lru_cache
from fastapi import FastAPI, Request, HTTPException, File, UploadFile
from fastapi.responses import FileResponse,JSONResponse,Response
from fastapi.exceptions import RequestValidationError
from starlette.middleware.gzip import GZipMiddleware
from . import provider, policy, locator
from .schema import Context, Model, Board, Shape

HERE=Path(__file__).resolve().parent
WEB=HERE/'web'
from .engine import visible, speech
from .examples import build
HEAD = {"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store",
        "Referrer-Policy": "no-referrer", "Permissions-Policy": "camera=(), microphone=(self), geolocation=()"}
CSP="default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; worker-src 'self' blob:; media-src 'self' blob:; font-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'none'; connect-src 'self'"
SECRET=secrets.token_bytes(32)
gate=asyncio.Semaphore(2)
default_names=['首批范围','平台与投入','定编与分工','收益口径','授权与扩围']
fixed=[[2,3],[4,5],[6,7],[8,9],[10]]

def digest(b):return hashlib.sha256(b).hexdigest()

def pack(page_list):
    return json.dumps([(p['p'],p['text'].strip(),p['title'].strip(),p['kind'])for p in page_list],ensure_ascii=False,separators=(',',':')).encode()

def seal(source,pages):
    return source+'.'+hmac.new(SECRET,source.encode()+pack(pages),hashlib.sha256).hexdigest()

def allow_source(s):
    # Only explicitly listed documents, by exact bytes. No filename or browser checkbox can add one.
    return s in [x.strip() for x in os.environ.get('CONTRA_AUTHORIZED_SHA256','').split(',')] and len(s)==64

def make_topics(pages,builtin):
    valid=[p for p in pages if p['text']]
    if not valid:raise HTTPException(422,'没有可核查页文。请用可编辑的 PPTX。')
    if builtin:
        return [dict(id=k,title=default_names[i],refs=fixed[i])for i,k in enumerate(policy.IDS)]
    return locator.locate(valid,policy.IDS)

def read_deck(data,filename,builtin=False):
    ext=filename.lower().rsplit('.',1)[-1]
    if ext not in ('pptx','contra'):raise HTTPException(415,'请上传 .pptx 文件或 .contra 逐页摘录。')
    try:
        if ext=='contra':
            if len(data)>6_000_000:raise ValueError()
            doc=json.loads(data)
            if doc.get('format')!='contra.text/1' or not 1<=len(doc['pages'])<=180:raise ValueError()
            pages=[]
            for i,q in enumerate(doc['pages'],1):
                if q.get('p')!=i or not isinstance(q.get('text'),str)or len(q['text'])>9000:raise ValueError()
                allow=q.get('kind')=='text'
                pages.append(dict(p=i,kind='text'if allow else 'hidden',text=q['text'] if allow else ''))
            images=['']*len(pages)
        else:
            pages,images=visible.load(data,ext)
        locator.name_pages(pages)
        for p in pages:
            p['text']=p['text'].strip()
            p['title']=p['text'].split(' · ')[2][:82] if builtin and p['text'].count(' · ')>=2 else p['title']
        if len(pages)>180:raise ValueError()
    except Exception as e:
        msg='文件无法放映或缺少可核查的文字，请另存为未加密的 PPTX 后重试。'
        if type(e)==ValueError and re.search('[一-龥]',str(e)):msg=str(e)[:140]
        raise HTTPException(422,msg) from None
    source=digest(data)
    body=[{k:p[k] for k in ['p','text','kind','title']}for p in pages]
    return {'name':'澜序实业 · 财务共享一期决策方案' if builtin else Path(filename).stem[:100],
            'pages':body,'images':images,'topics':make_topics(pages,builtin),'deckSeal':seal(source,body) if ext=='pptx' else '',
            'synthetic':builtin,'excerpts':ext=='contra','authorized':builtin or (ext=='pptx' and allow_source(source)),
            'sha':source,'excluded':[p.get('excluded',{})for p in pages]}

@lru_cache(maxsize=1)
def example():
    return read_deck(build(), 'example.pptx', True)

def document_status(ctx):
    signature=ctx['deckSeal']
    source=signature.split('.')[0]
    good=hmac.compare_digest(seal(source,ctx['pages']).encode(),signature.encode())
    # Restore a saved synthetic browser meeting across restarts only on a byte/visible text match.
    demo=bool(source==digest(build()) and pack(ctx['pages'])==pack(example()['pages']))
    return demo,demo or (good and allow_source(source))

api=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
api.add_middleware(GZipMiddleware,minimum_size=5000,compresslevel=2)
api.include_router(speech.router)

@api.exception_handler(RequestValidationError)
async def bad(request,exc):
    # Validation payloads may contain confidential content. Only show a generic field location.
    loc=' / '.join(str(v)for v in exc.errors()[0].get('loc',[])[1:5] if isinstance(v,int) or v in ('pages','turns','board','people','topics','answer','goal','manual','engine','notes','influence','powers','support','relations','focus'))
    return JSONResponse({'detail':'会谈数据不完整或超过长度上限'+('（'+loc+'）' if loc else '')+'。请核对当前设置。'},422)

@api.middleware('http')
async def guard(req:Request,call_next):
    if req.method=='POST':
        if not req.url.path.startswith('/v6-api/speech') and req.headers.get('x-contra')!='6':
            return JSONResponse({'detail':'请通过会谈页面提交。'},403)
        if req.headers.get('sec-fetch-site')=='cross-site':return JSONResponse({'detail':'请使用本工作区页面。'},403)
        length=req.headers.get('content-length','')
        if not length.isdigit() or len(length)>9 or int(length)>(42_500_000 if req.url.path.endswith('/upload')else 12_000_000):
            return JSONResponse({'detail':'上传超出容量限制。'},413)
    try:response=await call_next(req)
    except Exception:
        response=JSONResponse({'detail':'会谈未能完成本次处理。已保留当前内容，请检查材料和服务状态。'},500)
    response.headers.update({**HEAD,'X-Contra-Interface':'6.1','Content-Security-Policy':CSP})
    return response

@api.api_route('/',methods=['GET','HEAD'])
@api.api_route('/v6/',methods=['GET','HEAD'])
def index():return FileResponse(WEB/'index.html')

@api.api_route('/v6/{file}',methods=['GET','HEAD'])
def assets(file:str):
    if file=='example.pptx':
        return Response(build(), media_type='application/vnd.openxmlformats-officedocument.presentationml.presentation',
                        headers={'Content-Disposition':'attachment; filename="example.pptx"'})
    if not re.fullmatch(r'[a-z0-9_-]+\.(?:css|js|svg)',file)or not(WEB/file).is_file():raise HTTPException(404)
    return FileResponse(WEB/file)

@api.get('/voice.js')
def voice():return FileResponse(WEB/'voice.js',media_type='text/javascript')

@api.get('/v6-api/status')
def status():
    return dict(version='6.1',providers=provider.profiles(),speech=speech.available(),default=provider.DEFAULT,
                legacy=False,automaticFallback=False)

@api.get('/v6-api/example')
def sample():return JSONResponse(example())

@api.post('/v6-api/upload')
async def uploaded(deck:UploadFile=File(...)):
    data=await deck.read(41943041)
    if len(data)>41943040:raise HTTPException(413,'文件超过 40 MB。')
    name=deck.filename or '方案.pptx'
    async with gate:
        if data==build():return JSONResponse(await asyncio.to_thread(example))
        return JSONResponse(await asyncio.to_thread(read_deck,data,name))

@api.post('/v6-api/models')
async def models(m:Model):
    async with gate:
        return await provider.list_models(m)

@api.post('/v6-api/probe')
async def probe(m:Model):
    if not provider.external(m):raise HTTPException(409,'当前为演示推演，无外部连接。')
    async with gate:
        result,meta=await provider.ask(m,'probe','Return exactly one JSON object with status set to ok. No commentary.',{'check':'synthetic connectivity check'},provider.Probe)
        return meta

class Comparison(Shape):
    board:Board
    ctx:Context

@api.post('/v6-api/compare')
def compare(req:Comparison):
    ctx=req.ctx.model_dump(by_alias=True)
    board=req.board.model_dump(by_alias=True)
    if [p['id']for p in board['people']]!=[p['id'] for p in ctx['board']['people']]:raise HTTPException(422,'对照只可调整原席位权限。')
    out={}
    for i,t in enumerate(ctx['turns']):
        k=t['prompt']['topic'];res=t['result']
        args=(ctx['turns'][:i],k,res['positions'],res['judgment'])
        out[k]=dict(turn=i+1,before=policy.apply_decision(ctx['board'],*args),after=policy.apply_decision(board,*args))
    return out

@api.post('/v6-api/{operation}')
async def dispatch(operation:str,body:Context):
    if operation not in ('agenda','respond','minutes','stakeholders'):raise HTTPException(404)
    ctx=body.model_dump(by_alias=True)
    if operation=='respond' and len(body.turns)>=30:raise HTTPException(409,'本场已有 30 次发言，请先复盘或另开会议。')
    synth,authorized=await asyncio.to_thread(document_status,ctx)
    ctx['synthetic']=synth
    if provider.external(body.engine):
        if not authorized:raise HTTPException(403,'这份材料没有服务端外发授权。没有发送任何模型请求，请选择内置虚构案例。')
        if not body.permissions:raise HTTPException(403,'外部推理尚未得到本次明确同意。没有发送资料。')
    task={'agenda':policy.agenda,'respond':policy.act,'minutes':policy.review,'stakeholders':policy.suggest_people}[operation]
    async with gate:return await task(ctx,body.engine)

app = api
