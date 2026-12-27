"""Loopback-only host for the 6.12 workbench. No uploads, credentials or remote adapters."""
import asyncio
import json
from copy import deepcopy
from pathlib import Path
from time import monotonic
from secrets import token_urlsafe
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, ConfigDict, Field
from .schema import Board, Context
from .engine import speech
from .local_room import canon,signature
from .workroom import Workroom,publish

REGISTRY={"q35":(13621,"Qwen3.5-4B"),"q3":(13622,"Qwen3-4B-Instruct-2507")}
BOUND={"planning":"规划方向","alignment":"方案取舍","review":"评审准备"}
STAGES={"read":"各席正在分别通读原页","plan":"正在区分原案、建议和未确认条件",
        "seat":"三席正在形成各自判断","check":"正在逐席核对依据与授权"}
LIMITS={"read":400,"plan":600,"seat":540,"check":500}
STATIC={"desk.html","desk.js","desk.css","room.js","ui.js","room.css","mark.svg","presence.js","voice.js"}
Key=Literal["q3","q35"]

class Input(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True,strict=True)
class Start(Input):
    case:str=Field(min_length=1,max_length=16)
    model:Key
    purpose:Literal["planning","alignment","review"]
    goal:str=Field(min_length=1,max_length=250)
    board:Board
class Turn(Input):
    session:str=Field(max_length=64)
    model:Key
    seq:int=Field(ge=1,le=30)
    page:int=Field(ge=1,le=180)
    answer:str=Field(min_length=1,max_length=1000)
class Stop(Input):
    job:str=Field(min_length=16,max_length=64)

def url(key):
    return f"http://127.0.0.1:{REGISTRY[key][0]}/v1"

class LocalRuntime:
    """Trust neither proxy variables nor redirects. Validate the identity on every call."""
    async def ready(self,key):
        try:
            async with httpx.AsyncClient(trust_env=False,timeout=2.2,follow_redirects=False) as client:
                r=await client.get(url(key)+"/models")
                return r.status_code==200 and r.json()["data"][0]["id"]==key+"-612"
        except (httpx.HTTPError,ValueError,KeyError,IndexError,TypeError):
            return False

    async def infer(self,key,phase,q,progress=None):
        begin=monotonic()
        body=dict(model=key+"-612",seed=612,temperature=0.18,cache_prompt=True,
                  max_tokens=LIMITS[phase],messages=[dict(role="system",content=q["instructions"]+" 输出紧凑的中文 JSON 对象。"),
                      dict(role="user",content=canon(q["data"]))],
                  response_format=dict(type="json_schema",json_schema=dict(name="item",strict=True,schema=q["schema"])))
        body.update(stream=True,stream_options={"include_usage":True})
        async with httpx.AsyncClient(trust_env=False,timeout=httpx.Timeout(280,connect=3),
                                     follow_redirects=False) as client, asyncio.timeout(400):
            async with client.stream("POST",url(key)+"/chat/completions",json=body) as response:
                if response.status_code!=200:
                    raise RuntimeError("context" if response.status_code==400 else "model")
                visible=[]
                usage=None
                finish=None
                done=False
                async for line in response.aiter_lines():
                    if not line.startswith("data:"):continue
                    data=line[5:].lstrip()
                    if data=="[DONE]":
                        done=True
                        break
                    raw=json.loads(data)
                    if raw.get("model")!=key+"-612":raise RuntimeError("identity")
                    if raw.get("usage"):usage=raw["usage"]
                    for branch in raw["choices"]:
                        if branch.get("finish_reason"):finish=branch["finish_reason"]
                        # Never pass incomplete statements, draft judgments or
                        # unverified text to the UI. Only genuine activity events.
                        chunk=branch.get("delta",{}).get("content")
                        if chunk:
                            visible.append(chunk)
                            if progress:progress(len(visible))
        if finish!="stop" or not done or not usage:raise RuntimeError("cut")
        out=json.loads("".join(visible))
        fields=q['schema']['properties']
        if set(out)!=set(fields):raise ValueError("fields")
        for n,f in fields.items():
            if not isinstance(out[n],str) or len(out[n])>f.get("maxLength",4000) or (
                  "enum" in f and out[n] not in f["enum"]):
                raise ValueError("invalid output")
        return dict(model=raw["model"],hash=signature(q),seconds=round(monotonic()-begin,3),
                    usage=usage,result=out)

def describe(exc):
    tags={"context":"输入超出本机模型可处理的范围，请缩短发言。",
          "identity":"实际模型与所选模型不一致，已拒收结果。",
          "cut":"本机回答未完整生成。","model":"本机推理服务没有就绪。"}
    if isinstance(exc,(httpx.TimeoutException,TimeoutError)):return "本机模型等待超时。"
    if isinstance(exc,httpx.HTTPError):return "无法连接这台计算机上的所选模型。"
    if isinstance(exc,RuntimeError) and str(exc) in tags:return tags[str(exc)]
    return "本机返回的结构或原文依据未能核实。"

def app_for(library,*,runtime=None,observe=None):
    engine=runtime or LocalRuntime()
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    app.include_router(speech.router)
    web=Path(__file__).parent/'web'
    rooms,jobs={},{}
    cpu=asyncio.Semaphore(1)

    @app.middleware("http")
    async def restrict(request:Request,next_handler):
        host=request.headers.get("host","").split(":")[0]
        if host not in {"127.0.0.1","localhost"} or request.headers.get("sec-fetch-site")=="cross-site":
            return JSONResponse({"detail":"仅限本机使用。"},status_code=403)
        if request.method=="POST" and request.url.path!="/v6-api/speech":
            length=request.headers.get("content-length","")
            if (request.headers.get("x-contra")!="612" or 'application/json' not in request.headers.get("content-type","")
                or not length.isdecimal() or len(length)>6 or int(length)>32000):
                return JSONResponse({"detail":"请从本机会谈入口提交。"},status_code=403)
        try:
            res=await next_handler(request)
        except Exception:
            return JSONResponse({"detail":"本机服务暂不可用，请重新连接。"},status_code=503)
        res.headers.update({"Cache-Control":"no-store","Referrer-Policy":"no-referrer",
            "X-Content-Type-Options":"nosniff","Content-Security-Policy":
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; worker-src 'self'; "
            "connect-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"})
        return res

    @app.exception_handler(RequestValidationError)
    async def invalid(request,exc):
        return JSONResponse({"detail":"请检查会议资料、席位或输入长度。"},status_code=422)

    @app.get("/")
    def start():
        return RedirectResponse("/v612/")

    @app.get("/v612/")
    def home():
        return FileResponse(web/"desk.html")

    @app.get("/v612/{name}")
    def asset(name:str):
        if name not in STATIC:raise HTTPException(404)
        return FileResponse(web/name)

    @app.get("/api/catalog")
    async def catalog():
        values=await asyncio.gather(*(engine.ready(k) for k in REGISTRY))
        mode=[dict(id=k,name=REGISTRY[k][1],available=ok) for k,ok in zip(REGISTRY,values)]
        return dict(version="6.12",cases=list(library.values()),models=mode,defaultModel="q35",speech=speech.available())

    def clean():
        for sid,r in list(rooms.items()):
            if not r['active'] and monotonic()-r['used']>7200:
                rooms.pop(sid)
        for token,j in list(jobs.items()):
            if j["state"]!="running" and (monotonic()-j["start"]>7200 or j['room'] not in rooms):
                jobs.pop(token)

    def room(session):
        clean()
        if session not in rooms:raise HTTPException(410,"会谈已过期，请重新准备。")
        rec=rooms[session]
        rec["used"]=monotonic()
        return rec

    @app.post("/api/open")
    async def create(body:Start):
        clean()
        if body.case not in library:raise HTTPException(404,"找不到该虚构材料。")
        if len(rooms)>=32:raise HTTPException(429,"本机会谈已满，请稍后再试。")
        template=library[body.case]
        b=body.board
        if (len(b.people)!=3 or {p.id for p in b.people}!={p['id'] for p in template['board']['people']}
            or len({p.title for p in b.people})!=3 or len(b.relations)>6
            or any(len(l.note)>150 for l in b.relations)
            or any(len(p.title)>30 or max(map(len,[p.concerns,p.interests,p.background,p.boundary]))>150 for p in b.people)):
            raise HTTPException(422,"请保留三个不同的岗位，职责与关系各限150字。")
        pages=template["pages"]
        setup=Context.model_validate(dict(purpose="planning",board=b.model_dump(by_alias=True),
                  topics=[dict(id=t,title=n,refs=[p['p'] for p in pages][:6]) for t,n in
                          zip(("scope","system","staffing","value","mandate"),("范围与推进","既有能力","资源排期","经营成效","权责与取舍"))],
                  goal=BOUND[body.purpose]+" · "+body.goal+"（仅收集修订意见，不作决定。）",
                  pages=pages,turns=[],engine=dict(provider="demo",model="offline")))
        sid=token_urlsafe(24)
        rooms[sid]=dict(used=monotonic(),meeting=Workroom(setup),active=None,results=[],
                        setup=body.model_dump(by_alias=True))
        return dict(session=sid)

    @app.get("/api/state/{session}")
    async def state(session:str):
        r=room(session)
        return dict(results=r["results"],job=r["active"])

    def progress(j):
        activity=""
        if j['state']=='running' and j.get("lastChunk"):
            previous=max(0,int(monotonic()-j['lastChunk']))
            activity=" · 模型正在返回" if previous<=3 else f" · 上次返回在 {previous} 秒前"
        return dict(state=j['state'],stage=j["stage"]+activity,completed=j["completed"],total=j["total"],
            detail=j.get("detail",""),result=j.get("result"),elapsed=round(j.get("end",monotonic())-j['start'],1))

    async def execute(token,body,r):
        j=jobs[token]
        receipts=[]
        try:
            async with cpu:
                draft=deepcopy(r['meeting'])
                j.update(stage="正在连接所选本机模型")
                if not await engine.ready(body.model):raise RuntimeError("model")
                async def call(phase,seat,packet):
                    if j['state']!='running':raise asyncio.CancelledError
                    if j["stage"]!=STAGES[phase]:
                        j["stage"]=STAGES[phase]
                        j.pop("lastChunk",None)
                    def progress(n):
                        j["lastChunk"]=monotonic()
                    if isinstance(engine,LocalRuntime):
                        receipt=await engine.infer(body.model,phase,packet,progress)
                    else:
                        receipt=await engine.infer(body.model,phase,packet)
                    if receipt["model"]!=body.model+"-612" or signature(packet)!=receipt['hash']:
                        raise RuntimeError("identity")
                    receipts.append(dict(phase=phase,seat=seat,request=packet,**receipt))
                    j['completed']+=1
                    return receipt["result"]
                async with asyncio.timeout(600):
                    if not draft.ctx['memory']:await draft.read_all(call)
                    row=await draft.advance(dict(answer=body.answer,page=body.page),call)
                value=publish(row)
                value.update(model=body.model,modelName=REGISTRY[body.model][1],
                             seconds=round(monotonic()-j["start"],2))
                if j["state"]!="running" or token!=r["active"]:return
                if observe:observe(r['setup'],row,receipts,value)
                r['meeting']=draft
                r['results'].append(value)
                j.update(result=value,state="done",stage="本轮已记录")
        except asyncio.CancelledError:
            j.update(state="cancelled",stage="已取消")
        except Exception as exc:
            j.update(state="failed",stage="未完成",detail=describe(exc)+" 保留草稿与已有会谈，未切换模型。")
        finally:
            j["end"]=monotonic()
            if r["active"]==token:r["active"]=None
            r["used"]=monotonic()

    @app.post("/api/turn")
    async def turn(body:Turn):
        r=room(body.session)
        if r["active"]:raise HTTPException(409,"本轮还在进行，请稍候或取消。")
        if len(r['results'])+1!=body.seq or body.page>len(r['meeting'].pages):
            raise HTTPException(409,"席间记录已更新，请先恢复会谈。")
        token=token_urlsafe(24)
        r["active"]=token
        j=jobs[token]=dict(room=body.session,start=monotonic(),stage="本机正在等待可用算力",
            completed=0,total=7 if r["results"] else 10,state="running")
        j["task"]=asyncio.create_task(execute(token,body,r))
        return dict(job=token)

    @app.get("/api/job/{token}")
    async def status(token:str):
        clean()
        if token not in jobs:raise HTTPException(410,"任务已过期，请恢复会谈。")
        return progress(jobs[token])

    @app.post("/api/cancel")
    async def cancel(body:Stop):
        if body.job not in jobs:raise HTTPException(410,"任务已过期。")
        j=jobs[body.job]
        if j['state']=="running":
            j.update(state="cancelled",stage="已取消",end=monotonic())
            rec=rooms[j["room"]]
            if rec["active"]==body.job:rec['active']=None
            j['task'].cancel()
            await asyncio.gather(j['task'],return_exceptions=True)
        return progress(j)
    return app
