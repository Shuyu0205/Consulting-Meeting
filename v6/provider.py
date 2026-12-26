"""Explicit provider adapter. No token leaves this process except in an HTTPS auth header.
A server credential is inseparable from its approved origin. Never retry or downgrade a request.
"""
from __future__ import annotations
import ipaddress,json,os,re,stat,time
from urllib.parse import urlsplit
from pathlib import Path
from typing import Literal
from fastapi import HTTPException
from pydantic import ValidationError
import httpx
from .schema import Shape,Model

ROOT=Path(__file__).resolve().parent.parent
OPENAI='https://api.openai.com/v1'
DEFAULT='gpt-6.2-sol'
DEMO='本地资料引导'

def env():
    # Only server-side credential aliases and base URLs. Never source an env file as code.
    allowed=re.compile(r'^(?:OPENAI_API_KEY|CONTRA_[A-Z][A-Z0-9_]{0,26}_(?:API_KEY|BASE_URL))$')
    out={}
    path=ROOT/'.env.local'
    if path.is_file() and not path.is_symlink():
        try:
            info=path.stat()
            if info.st_uid==os.geteuid() and stat.S_IMODE(info.st_mode)&0o077==0 and info.st_size < 131072:
                for row in path.read_text(encoding='utf-8').splitlines():
                    k,sep,v=row.removeprefix('export ').partition('=')
                    if sep and allowed.fullmatch(k.strip()):
                        out[k.strip()]=v.strip().strip('"').strip("'")
        except (OSError,UnicodeError):pass
    out.update({k:v for k,v in os.environ.items() if allowed.fullmatch(k)})
    return out

def approved_base(base):
    try:
        u=urlsplit(base)
        if not re.fullmatch(r'https://[A-Za-z0-9.-]+(?::[0-9]{1,5})?(?:/[a-zA-Z0-9_.~-]+)*/?',base):return False
        if len(base)>260 or u.port==0 or any(p in ('.','..') for p in u.path.split('/')):return False
        if u.hostname=='localhost' or u.hostname.endswith('.localhost') or '..' in u.hostname:return False
        if re.fullmatch(r'[0-9.]+',u.hostname):
            return ipaddress.ip_address(u.hostname).is_global
        return all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',label) for label in u.hostname.split('.'))
    except ValueError:return False

def _configured(view,alias):
    value=view.get(alias,'')
    if not value or not value.isascii() or re.search(r'\s',value):return False
    # A copied secret must never authorize a second service, even by mistake.
    return alias=='OPENAI_API_KEY' or not any(
        other!=alias and other.endswith('_API_KEY') and token==value for other,token in view.items())

def _profiles(view):
    # Public metadata has no secret fragments, no fingerprint or length.
    r=[dict(credential='OPENAI_API_KEY',base=OPENAI,provider='openai',configured=_configured(view,'OPENAI_API_KEY'))]
    tokens=[v for k,v in view.items() if k.endswith('_API_KEY') and v]
    for name,url in sorted(view.items()):
        if name.startswith('CONTRA_') and name.endswith('_BASE_URL') and approved_base(url):
            if any(token in url for token in tokens):continue
            alias=name.removesuffix('_BASE_URL')+'_API_KEY'
            r.append(dict(credential=alias,base=url.rstrip('/'),provider='compatible',configured=_configured(view,alias)))
    return r

def profiles():
    return _profiles(env())

def _credential(m):
    view=env()
    if not approved_base(m.base) or not any(
            p['provider']==m.provider and p['base']==m.base.rstrip('/') and p['credential']==m.credential
            for p in _profiles(view)):
        raise HTTPException(403,'这个地址与服务端凭证没有绑定。请先在服务器配对授权，当前没有发出请求。')
    if not _configured(view,m.credential):
        raise HTTPException(409,'凭证尚未配置或与其他服务重复。请检查服务端设置，当前没有发出请求。')
    return view[m.credential]

MODEL_ID=re.compile(r'[a-zA-Z0-9][a-zA-Z0-9:/._@-]{0,98}')

def bind(m):
    if not MODEL_ID.fullmatch(m.model):
        raise HTTPException(422,'请填写服务商提供的模型标识。')
    return _credential(m)

async def list_models(m:Model):
    """Discover IDs only. No model is probed, selected or switched by this request."""
    secret=_credential(m)
    base=m.base.rstrip('/')
    headers={'Authorization':'Bearer '+secret,'Accept':'application/json','Accept-Encoding':'identity'}
    try:
        async with httpx.AsyncClient(follow_redirects=False,timeout=httpx.Timeout(15,connect=7)) as client:
            async with client.stream('GET',base+'/models',headers=headers) as response:
                code=response.status_code
                if code in (404,405,501):
                    raise HTTPException(502,'此服务未提供模型列表，请手填模型 ID。')
                if code!=200:
                    reason={401:'凭证未获接受',403:'无权读取模型列表',429:'读取模型列表受限'}.get(code,'服务没有返回模型列表')
                    raise HTTPException(502,f'{reason}（HTTP {code}）。未切换服务。')
                raw=bytearray()
                async for chunk in response.aiter_bytes(chunk_size=65536):
                    raw.extend(chunk)
                    if len(raw)>2_097_152:
                        raise HTTPException(502,'模型列表过大，请手填模型 ID。')
    except httpx.TimeoutException:
        raise HTTPException(504,'读取模型列表超时，未自动重试。') from None
    except (httpx.HTTPError,ValueError,UnicodeError):
        raise HTTPException(502,'无法获取模型列表，请检查服务和网络或手填模型 ID。') from None
    try:
        payload=json.loads(raw)
    except (ValueError,RecursionError):
        payload=None
    rows=payload.get('data',payload.get('models')) if isinstance(payload,dict) else payload
    if not isinstance(rows,list):
        raise HTTPException(502,'模型列表格式不兼容，请手填模型 ID。')
    ids=set()
    partial=isinstance(payload,dict) and bool(payload.get('has_more') or payload.get('next_page_token'))
    for row in rows:
        key=row.get('id') if isinstance(row,dict) else row
        if isinstance(key,str) and MODEL_ID.fullmatch(key) and secret not in key:
            ids.add(key)
        else:
            partial=True
    if rows and not ids:
        raise HTTPException(502,'列表未包含可识别的模型 ID，请手填。')
    return dict(provider=m.provider,base=base,credential=m.credential,
                models=sorted(ids)[:1000],truncated=partial or len(ids)>1000)

def external(m):
    return m.provider!='demo'

def metadata(m,actual=''):
    remote=external(m)
    return {'provider':m.provider,'requested':m.model if remote else DEMO,'actual':actual if remote else DEMO,
           'base':m.base if remote else '', 'live':remote and bool(actual)}

def schema_of(cls):
    # Limit to the shared strict schema subset. Domain limits are checked again in Python.
    schema=cls.model_json_schema()
    def clean(s):
        if isinstance(s,list):return [clean(x)for x in s]
        if not isinstance(s,dict):return s
        d={k:({name:clean(part) for name,part in v.items()} if k in ('properties','$defs') else clean(v)) for k,v in s.items() if k not in ('title','default','minLength','maxLength','minimum','maximum','minItems','maxItems','pattern')}
        if 'const'in d:d['enum']=[d.pop('const')]
        if d.get('type')=='object':
            d.update(additionalProperties=False,required=list(d['properties']))
        return d
    return clean(schema)

class Probe(Shape):
    status:Literal['ok']

async def ask(m:Model,kind:str,instructions:str,payload:dict,cls,pinned=''):
    secret=bind(m)
    started=time.monotonic()
    schema=schema_of(cls)
    if kind in ('digest','read','lead','reply','chair','preside') and m.provider=='openai':
        schema['properties']['links'].update(minItems=1,maxItems=6)
        if 'asideLinks' in schema['properties']:
            schema['properties']['asideLinks']['maxItems']=3
        for name in ('Judgment','Objection'):
            if name in schema.get('$defs',{}):
                schema['$defs'][name]['properties']['evidence']['maxItems']=6
    if kind in ('turn','opening'):
        # A seat can abstain for lack of jurisdiction, but an unassessed
        # opening stance is not a valid assessment after the advisor speaks.
        position=schema['$defs']['Position']['properties']
        position['issue']['enum']=(['unassessed'] if kind=='opening' else
              [v for v in position['issue']['enum'] if v!='unassessed'])
        if kind=='opening':
            position['signal']['enum']=['unchanged']
            schema['properties']['judgment']={'type':'null'}
        else:
            schema['properties']['judgment']={'$ref':'#/$defs/Judgment'}
        count=len(payload['board']['people'])
        schema['properties']['positions'].update(minItems=count,maxItems=count)
    if kind in ('lead','reply','chair','preside') and m.provider=='openai':
        # There is no way to amend another participant's item in this response.
        settled=[u['key']for u in payload['memory'].get('settled',[])]
        if 'reconsider' in schema['properties']:
            if not settled:
                schema['properties']['reconsider']={'type':'null'}
            else:
                schema['$defs']['Reconsider']['properties']['key']['enum']=settled
        keys=[u['key'] for u in payload['memory']['pending']]
        schema['properties']['revisit']['enum']=['',*keys]
        schema['properties']['findings']['maxItems']=len(keys)
        if keys:schema['$defs']['Finding']['properties']['key']['enum']=keys
    if kind in ('record','review') and m.provider=='openai':
        # The minutes contract is tied to THIS transcript, not all configured agenda items.
        topics=list(payload['reviewTurnIds'])
        seats=[x['id'] for x in payload['board']['people']] if kind=='review' else []
        ns=[x['number']for x in payload['turns']]
        schema['$defs']['Review']['properties']['topic']['enum']=topics
        if seats:schema['$defs']['Viewpoint']['properties']['id']['enum']=seats
        for name,total,label in [('Review',len(topics),'reviews'),('Viewpoint',len(seats),'viewpoints')]:
            if not total:continue
            schema['properties'][label].update(minItems=total,maxItems=total)
            nums=schema['$defs'][name]['properties']['turns']
            nums.update(minItems=1,maxItems=len(ns))
            nums['items']['enum']=ns
        instructions+='\n必须覆盖且仅覆盖 reviewTurnIds 的键。每个 turns 至少一个编号，不得留空；每项文字非空。每项建议和角色意见各用一句短句，每段不超过80个汉字。首选 reviewSources 中已核对的原句。'
    msg=json.dumps(payload,ensure_ascii=False,separators=(',',':'))
    if len(msg)>152000:
        raise HTTPException(413,'本次可见页文和会谈记录超过单次外部核验容量，已停止。请缩小方案范围。')
    base=m.base.rstrip('/')
    cap={'probe':700,'read':2600,'digest':1800,'reply':2800,'lead':3300,'chair':3500,'preside':3900,'record':4500,'opening':5500,'turn':6500,'review':9500,'agenda':4500,'stakeholders':9400}.get(kind,5000)
    if m.provider=='openai':
        url=base+'/responses'
        body=dict(model=m.model,store=False,instructions=instructions,input=msg,
                  max_output_tokens=cap,text={'format':dict(type='json_schema',name='contra_'+kind,strict=True,schema=schema)})
        if m.model.startswith(('gpt-5','gpt-6')): body['reasoning']={'effort':'low'}
    else:
        url=base+'/chat/completions'
        # The compatible protocol requires JSON-object mode. Do not retry with a weaker protocol.
        system=instructions+'\n仅返回符合下列 JSON Schema 的对象。\n'+json.dumps(schema,ensure_ascii=False)
        body={'model':m.model,'messages':[{'role':'system','content':system},{'role':'user','content':msg}],
              'response_format':{'type':'json_object'},'max_tokens':cap,'stream':False}
    try:
        async with httpx.AsyncClient(follow_redirects=False,timeout=httpx.Timeout(110,connect=12)) as c:
            res=await c.post(url,json=body,headers={'Authorization':'Bearer '+secret,'Accept':'application/json'})
    except httpx.TimeoutException:
        raise HTTPException(504,'模型响应超时。会谈未推进，未自动重试。') from None
    except (httpx.HTTPError,ValueError,UnicodeError):
        raise HTTPException(502,'无法连接所选服务，请核对服务地址和网络权限。未切换模型。') from None
    code=res.status_code
    if not 200<=code<300:
        why={400:'请求格式或模型能力不兼容',401:'凭证未获接受',402:'服务要求可用额度',403:'模型或网络访问未获授权',404:'找不到模型或接口路径',429:'服务限流或额度不足'}.get(code,'服务未完成请求')
        raise HTTPException(502,f'{why}（HTTP {code}）。未重试或切换模型。')
    try:
        data=res.json()
        actual=data['model']
        if not isinstance(actual,str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9:/._@-]{0,139}',actual):raise ValueError()
        # Platform returns a resolved dated snapshot for an alias.
        names_match=actual==m.model or re.fullmatch(re.escape(m.model)+r'-\d{4}-\d{2}-\d{2}',actual)
        if not names_match or (pinned and pinned!=actual):
            raise HTTPException(409,'服务回报的模型与选定模型或本场快照不一致。已停止会谈推进，请重新测试。')
        if m.provider=='openai':
            if data.get('status')!='completed':raise ValueError()
            raw=''.join(item['text'] for row in data['output'] if row.get('type')=='message'
                        for item in row.get('content',[]) if item.get('type')=='output_text')
        else:
            choice=data['choices'][0]
            if choice.get('finish_reason') not in ('stop',None):raise ValueError()
            raw=choice['message']['content']
        if not isinstance(raw,str) or len(raw)>110000 or secret in raw or secret in actual:raise ValueError()
        try:value=cls.model_validate_json(raw).model_dump()
        except ValidationError as exc:
            reason=exc.errors(include_input=False,include_context=False,include_url=False)[0]
            location='.'.join(str(v) for v in reason['loc'] if re.fullmatch('[A-Za-z0-9_]{1,26}',str(v)))[:80]
            raise HTTPException(502,'返回值未通过字段校验（'+location+' / '+reason['type']+'）。会谈记录未变。') from None
    except (ValueError,KeyError,IndexError,TypeError,AttributeError,ValidationError):
        raise HTTPException(502,'模型未返回完整、可校验的结果。草稿保留，没有生成替代判断。') from None
    meta=metadata(m,actual)
    meta['elapsedMs']=round((time.monotonic()-started)*1000)
    usage=data.get('usage')
    if isinstance(usage,dict):
        # Never forward vendor-supplied text, arbitrary fields or auth data.
        stats={}
        def add(key,source,*names):
            if isinstance(source,dict):
                for name in names:
                    n=source.get(name)
                    if type(n) is int and 0<=n<1_000_000_000:
                        stats[key]=n
                        return
        add('input',usage,'input_tokens','prompt_tokens')
        add('write',usage.get('input_tokens_details'),'cache_write_tokens')
        add('output',usage,'output_tokens','completion_tokens')
        for prefix in ('input','prompt'):
            add('cached',usage.get(prefix+'_tokens_details'),'cached_tokens')
        for prefix in ('output','completion'):
            add('reasoning',usage.get(prefix+'_tokens_details'),'reasoning_tokens')
        if stats:meta['tokens']=stats
    return value,meta
