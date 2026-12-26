"""Explicit provider adapter. No token leaves this process except in an HTTPS auth header.
A server credential is inseparable from its approved origin. Never retry or downgrade a request.
"""
from __future__ import annotations
import json,os,re,stat
from urllib.parse import urlsplit
from pathlib import Path
from typing import Literal
from fastapi import HTTPException
from pydantic import ValidationError
import httpx
from .schema import Shape,Model

ROOT=Path(__file__).resolve().parent.parent
OPENAI='https://api.openai.com/v1'
DEFAULT='gpt-5-mini'
DEMO='议事规则 · 离线演示'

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
        return (u.scheme=='https' and bool(u.hostname) and not(u.query or u.fragment or u.username or u.password)
            and bool(re.fullmatch(r'https://[A-Za-z0-9.-]+(?::[0-9]{1,5})?(?:/[a-zA-Z0-9_.-]+)*/?',base))
            and '..' not in base and not u.hostname.startswith('127.') and u.hostname!='localhost')
    except ValueError:return False

def profiles():
    view=env()
    # Public metadata has no secret fragments, no fingerprint or length.
    r=[dict(credential='OPENAI_API_KEY',base=OPENAI,provider='openai',configured=bool(view.get('OPENAI_API_KEY','').strip()))]
    for name,url in sorted(view.items()):
        if name.startswith('CONTRA_') and name.endswith('_BASE_URL') and approved_base(url):
            alias=name.removesuffix('_BASE_URL')+'_API_KEY'
            r.append(dict(credential=alias,base=url.rstrip('/'),provider='compatible',configured=bool(view.get(alias,'').strip())))
    return r

def bind(m):
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9:/._@-]{0,98}',m.model):
        raise HTTPException(422,'请填写服务商提供的模型标识。')
    if not any(p['provider']==m.provider and p['base']==m.base.rstrip('/') and p['credential']==m.credential for p in profiles()):
        raise HTTPException(403,'这个地址与服务端凭证没有绑定。请先在服务器配对授权，当前没有发出请求。')
    secret=env().get(m.credential)
    if not secret or not secret.strip() or re.search(r'[\r\n]',secret) or not secret.isascii():
        raise HTTPException(409,'凭证尚未配置。请完成安全设置后再测，当前没有发出请求。')
    return secret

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
    schema=schema_of(cls)
    msg=json.dumps(payload,ensure_ascii=False,separators=(',',':'))
    if len(msg)>152000:
        raise HTTPException(413,'本次可见页文和会谈记录超过单次外部核验容量，已停止。请缩小方案范围。')
    base=m.base.rstrip('/')
    cap={'probe':700,'opening':5500,'turn':6500,'review':9500,'agenda':4500,'stakeholders':9400}.get(kind,5000)
    if m.provider=='openai':
        url=base+'/responses'
        body=dict(model=m.model,store=False,instructions=instructions,input=msg,
                  max_output_tokens=cap,text={'format':dict(type='json_schema',name='contra_'+kind,strict=True,schema=schema)})
        if m.model.startswith('gpt-5'): body['reasoning']={'effort':'low'}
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
        value=cls.model_validate_json(raw).model_dump()
    except (ValueError,KeyError,IndexError,TypeError,AttributeError,ValidationError):
        raise HTTPException(502,'模型未返回完整、可校验的结果。草稿保留，没有生成替代判断。') from None
    return value,metadata(m,actual)
