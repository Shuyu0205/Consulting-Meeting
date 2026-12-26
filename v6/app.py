"""Consulting Meeting 6.6, single-user service. Run as v6.app:app from source root."""
import asyncio, hashlib, json, re
from pathlib import Path
from functools import lru_cache
from fastapi import FastAPI, Request, HTTPException, File, UploadFile
from fastapi.responses import FileResponse,JSONResponse,Response
from fastapi.exceptions import RequestValidationError
from starlette.middleware.gzip import GZipMiddleware
from . import provider, policy, locator, access
from .schema import Context, Model, Board, Shape

HERE=Path(__file__).resolve().parent
WEB=HERE/'web'
from .engine import visible, speech
from .expense import build, NAME, AGENDA, pages as CASE_PAGES
HEAD = {"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store",
        "Referrer-Policy": "no-referrer", "Permissions-Policy": "camera=(), microphone=(self), geolocation=()"}
CSP="default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; worker-src 'self' blob:; media-src 'self' blob:; font-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'none'; connect-src 'self'"
gate=asyncio.Semaphore(2)

def digest(b):return hashlib.sha256(b).hexdigest()

def make_topics(pages,builtin):
    valid=[p for p in pages if p['text']]
    if not valid:raise HTTPException(422,'没有可核查页文。请用可编辑的 PPTX。')
    if builtin:
        return [dict(id=k,title=t,refs=refs)for k,t,refs in AGENDA]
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
            p['title']=CASE_PAGES[p['p']-1][1] if builtin else p['title']
        if len(pages)>180:raise ValueError()
    except Exception as e:
        msg='文件无法放映或缺少可核查的文字，请另存为未加密的 PPTX 后重试。'
        if type(e)==ValueError and re.search('[一-龥]',str(e)):msg=str(e)[:140]
        raise HTTPException(422,msg) from None
    source=digest(data)
    body=[{k:p[k] for k in ['p','text','kind','title','tables'] if k in p} for p in pages]
    return {'name':NAME if builtin else Path(filename).stem[:100],
            'pages':body,'images':images,'topics':make_topics(pages,builtin),'deckSeal':source,
            'expense':builtin,'synthetic':builtin,'excerpts':ext=='contra','authorized':False,
            'sha':source,'excluded':[p.get('excluded',{})for p in pages]}

@lru_cache(maxsize=1)
def example():
    return read_deck(build(), 'example.pptx', True)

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
    response.headers.update({**HEAD,'X-Contra-Interface':'6.6','Content-Security-Policy':CSP})
    return response

@api.api_route('/',methods=['GET','HEAD'])
@api.api_route('/v6/',methods=['GET','HEAD'])
def index():return FileResponse(WEB/'index.html')

@api.api_route('/v6/{file}',methods=['GET','HEAD'])
def assets(file:str):
    if file=='example.pptx' and getattr(api.state,'fixture',False):
        return Response(build(), media_type='application/vnd.openxmlformats-officedocument.presentationml.presentation',
                        headers={'Content-Disposition':'attachment; filename="example.pptx"'})
    if not re.fullmatch(r'[a-z0-9_-]+\.(?:css|js|svg)',file)or not(WEB/file).is_file():raise HTTPException(404)
    return FileResponse(WEB/file)

@api.get('/voice.js')
def voice():return FileResponse(WEB/'voice.js',media_type='text/javascript')

@api.get('/v6-api/status')
def status():
    return dict(version='6.6',providers=provider.profiles(),speech=speech.available(),default=provider.DEFAULT,
                legacy=False,automaticFallback=False)

@api.get('/v6-api/example')
def sample():
    if getattr(api.state, 'fixture', False):
        return JSONResponse(example())
    return JSONResponse({'name':'','pages':[],'images':[],'topics':[],'authorized':False})

@api.post('/v6-api/upload')
async def uploaded(deck:UploadFile=File(...)):
    data=await deck.read(41943041)
    if len(data)>41943040:raise HTTPException(413,'文件超过 40 MB。')
    name=deck.filename or '方案.pptx'
    async with gate:
        if getattr(api.state,"fixture",False) and data==build():return JSONResponse(await asyncio.to_thread(example))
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
    from . import mandate
    out={}
    for i,t in enumerate(ctx['turns']):
        k=t['prompt']['topic'];res=t['result']
        args=(ctx['turns'][:i],k,res['positions'],res['judgment'])
        out[k]=dict(turn=i+1,before=res['decision'],after=mandate.compare(ctx,i,board,policy.apply_decision(board,*args)))
    return out

@api.post('/v6-api/permission')
async def permission(body:access.Permission):
    # This endpoint makes no network call and never probes a credential.
    return access.change(body)

@api.post('/v6-api/{operation}')
async def dispatch(operation:str,body:Context):
    if operation not in ('agenda','respond','minutes','stakeholders'):raise HTTPException(404)
    ctx=body.model_dump(by_alias=True)
    if operation=='respond' and len(body.turns)>=30:raise HTTPException(409,'本场已有 30 次发言，请先复盘或另开会议。')
    if provider.external(body.engine):
        access.require(body)
    ctx['synthetic']=False  # Never apply historical demo judgments to a new document.
    task={'agenda':policy.agenda,'respond':policy.act,'minutes':policy.review,'stakeholders':policy.suggest_people}[operation]
    async with gate:
        if provider.external(body.engine):
            access.require(body)  # permission may have expired while queued
        if body.purpose and provider.external(body.engine):
            from . import agents
            # Resolve every configured target before issuing the first request.
            for target in [body.engine,*body.seatModels.values()]:
                provider.bind(target)
            if operation=='respond':
                return await agents.meet(ctx,body,lambda:access.require(body))
            if operation=='minutes':
                return await agents.minutes(ctx,body,lambda:access.require(body))
        return await task(ctx,body.engine)

app = api
