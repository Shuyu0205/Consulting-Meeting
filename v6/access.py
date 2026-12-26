"""Ephemeral outbound permission for one document, conversation and provider profile.

Only the single-user worker holds grants. No file, request log, browser DB or
provider payload should ever include an active grant. Use a single worker.
"""
from dataclasses import dataclass
from hashlib import sha256
from time import monotonic
import json
import secrets
from fastapi import HTTPException
from pydantic import Field
from .schema import Key, Model, Page, Shape

DURATION = 4 * 3600

class Permission(Shape):
    sessionId: str = Field(min_length=1,max_length=100)
    deckSeal: str = Field(max_length=160)
    pages: list[Page] = Field(min_length=1,max_length=180)
    engine: Model
    seatModels:dict[Key,Model]=Field(default_factory=dict,max_length=8)
    releaseToken: str = Field(default='',max_length=100)
    permissions: bool

@dataclass(frozen=True)
class Lease:
    end: float
    scope: bytes
    session: str

_registry: dict[bytes, Lease] = {}

def _key(token):
    return sha256(token.encode()).digest()

def _scope(body):
    # Use all visible text, page order and provenance, even for excerpt uploads.
    target = [body.engine.model_dump(), {k:v.model_dump() for k,v in body.seatModels.items()}]
    value = [body.sessionId, body.deckSeal, [p.model_dump() for p in body.pages], target]
    return sha256(json.dumps(value, ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).digest()

def change(body):
    now = monotonic()
    for k,v in list(_registry.items()):
        if v.end <= now:
            _registry.pop(k,None)
    if body.releaseToken:
        _registry.pop(_key(body.releaseToken),None)
    if not body.permissions:
        return {'enabled':False}
    if any(m.provider == 'demo' or not m.model for m in (body.engine,*body.seatModels.values())):
        raise HTTPException(400,'请先在设置中选择外部模型。')
    if not body.deckSeal and not any(p.text for p in body.pages):
        raise HTTPException(400,'没有可核对的材料。')
    for k,v in list(_registry.items()):
        if v.session==body.sessionId:
            _registry.pop(k,None)
    if len(_registry)>=512:
        raise HTTPException(429,'请关闭不用的会谈后重试。')
    token=secrets.token_urlsafe(32)
    _registry[_key(token)]=Lease(now+DURATION,_scope(body),body.sessionId)
    return {'enabled':True,'token':token,'seconds':DURATION}

def require(body):
    lease = _registry.get(_key(body.releaseToken))
    if not (body.permissions and body.sessionId and lease and lease.end>monotonic()
            and secrets.compare_digest(lease.scope,_scope(body))):
        raise HTTPException(403,'材料、会谈或目标模型的外发授权未生效。已停止后续外发，请重新确认。已经发出的请求无法撤回。')
