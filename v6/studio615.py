"""Private 6.15 meeting. External dispatch requires an explicit session grant."""
import os
import re
from urllib.parse import unquote
from fastapi.responses import Response
from .desk_host import describe
from . import gateway615 as remote
from .choice613 import Evidence
from .council615 import Council, publish_exchange, acknowledged_extra
from .context614 import validate_thread, envelope, enrich, deliver
from .folios613 import render, MAX_FILE, MIB
import asyncio
import json
from copy import deepcopy
from pathlib import Path
from time import monotonic
from secrets import token_urlsafe
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, ConfigDict, Field
from .schema import Board, Context
from .engine import speech
from .local_room import signature


REGISTRY={"q35":(13621,"Qwen3.5-4B"),"q3":(13622,"Qwen3-4B-Instruct-2507")}
BOUND={"planning":"规划方向","alignment":"方案取舍","review":"评审准备"}
STAGES={"read":"各席正在分别研读材料","plan":"正在定位本轮取舍与变动",
        "seat":"各席正在独立判断","check":"正在回查各席判断的原文依据"}
STATIC={"work615.html","work615.js","work615.css","room.css","work613.css","ui.js",
        "table615.css","table615.js","practice615.js","sample614.js","voice.js","mark.svg"}
STATIC.update({"providers615.js","settings.css","route.js"})
Key=Literal["remote","q3","q35"]

class Input(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True,strict=True)
class Start(Input):
    case:str=Field(min_length=1,max_length=50)
    model:Key
    purpose:Literal["planning","alignment","review"]
    goal:str=Field(min_length=1,max_length=250)
    board:Board
    totalMinutes:int=Field(default=60,ge=5,le=480)
    openingMinutes:int=Field(default=5,ge=1,le=60)
    constraint:str=Field(default="",max_length=150)
    outcome:str=Field(default="",max_length=150)
class Turn(Input):
    targets:remote.Targets | None = None
    releaseToken:str=Field(default="",max_length=72,pattern="^[A-Za-z0-9_-]*$")
    pickup:int=Field(default=0,ge=0,le=29)
    session:str=Field(max_length=64)
    model:Key
    seq:int=Field(ge=1,le=30)
    page:int=Field(ge=1,le=180)
    answer:str=Field(min_length=1,max_length=5000)
    lane:Literal["opening","main","aside"]
    replyTo:int=Field(default=0,ge=0,le=29)
    asideSeat:str=Field(default="",max_length=48)
    heardAside:bool=False
class Stop(Input):
    job:str=Field(min_length=16,max_length=64)

def app_for(library,*,runtime=None,observe=None,preview_host=None,default_board=None,official=False,archive=False,local_hosts=(),gateway=None):
    # runtime is injected only by the deterministic engineering fixtures.
    online=runtime is None
    engine=runtime
    if online and gateway is None:gateway=remote.Direct()
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    app.include_router(speech.router)
    web=Path(__file__).parent/'web'
    rooms,jobs={},{}
    cpu=asyncio.Semaphore(1)
    allow={"127.0.0.1","localhost"}
    if preview_host:
        if not re.fullmatch(r"[a-zA-Z0-9.-]+",preview_host):raise ValueError("bad host")
        allow.add(preview_host.lower())
    # Only the local machine addresses supplied by the owner launcher.
    if local_hosts:
        from ipaddress import ip_address
        allow.update(str(ip_address(x)) for x in local_hosts)
    uploads={}
    pending=False
    def clean_uploads():
        for handle,detail in list(uploads.items()):
            if monotonic()-detail["time"]>7200 and not any(
               r['setup']['case']==handle and (r['active'] or monotonic()-r['used']<=7200)
               for r in rooms.values()):
                del uploads[handle]

    def custom(handle):
        clean_uploads()
        item=uploads.get(handle)
        if not item:raise HTTPException(410,"这份导入材料已过期，请重新导入。")
        item["time"]=monotonic()
        return item

    @app.middleware("http")
    async def restrict(request:Request,next_handler):
        host=request.headers.get("host","").split(":")[0]
        entry=(request.method in ("GET","HEAD") and request.url.path in ("/","/v615/") and
               request.headers.get("sec-fetch-mode")=="navigate")
        if host.lower() not in allow or (request.headers.get("sec-fetch-site")=="cross-site" and not entry):
            return JSONResponse({"detail":"仅限本机使用。"},status_code=403)
        if request.method=="POST" and request.url.path!="/v6-api/speech":
            length=request.headers.get("content-length","")
            upload=request.url.path=="/api/import"
            content_type="application/octet-stream" if upload else "application/json"
            if (request.headers.get("x-contra")!="615" or
                content_type!=request.headers.get("content-type","").split(";")[0].lower()
                or len(length)>9 or not length.isascii() or not length.isdigit()
                or int(length)>(MAX_FILE if upload else 80000)):
                if upload and length.isascii() and length.isdigit() and (len(length)>9 or int(length)>MAX_FILE):
                    return JSONResponse({"detail":"文件不能超过 25 MiB。"},status_code=413)
                return JSONResponse({"detail":"请从本机会谈入口提交。"},status_code=403)
        try:
            res=await next_handler(request)
        except Exception:
            return JSONResponse({"detail":"本机服务暂不可用，请重新连接。"},status_code=503)
        res.headers.update({"X-Contra-Interface":"6.15","Cross-Origin-Resource-Policy":"same-origin","Permissions-Policy":"microphone=(self)","Cache-Control":"no-store","Referrer-Policy":"no-referrer",
            "X-Content-Type-Options":"nosniff","Content-Security-Policy":
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; worker-src 'self'; "
            "connect-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'self' https://chatgpt.com"})
        return res

    @app.exception_handler(RequestValidationError)
    async def invalid(request,exc):
        return JSONResponse({"detail":"请检查会议资料、席位或输入长度。"},status_code=422)

    @app.api_route("/",methods=["GET","HEAD"])
    def start():
        if official:
            return home()
        return RedirectResponse("/v615/")

    @app.api_route("/v615/",methods=["GET","HEAD"])
    def home():
        if official:
            html=(web/"work615.html").read_text(encoding="utf-8")
            html=html.replace('="./','="/v615/').replace('· 会谈室 6.15','· 6.15 正式版')
            html=html.replace('<span class="version">6.15</span>','<span class="version">6.15 正式版</span>')
            if archive:
                html=html.replace('<!-- archive-slot -->','<a id="archive66" href="/v66/" target="_blank" rel="noopener noreferrer">历史版本 · 6.6</a>')
            return Response(html,media_type="text/html")
        return FileResponse(web/"work615.html")

    @app.get("/v615/{name}")
    def asset(name:str):
        if name not in STATIC:raise HTTPException(404)
        return FileResponse(web/name)

    @app.get("/api/sample")
    async def sample():
        return FileResponse(web.parents[1]/"examples613"/"demo.pdf",media_type="application/pdf")

    @app.post("/api/import")
    async def upload(req:Request):
        nonlocal pending
        if pending:raise HTTPException(409,"正在渲染另一份材料。")
        clean_uploads()
        if len(uploads)>=8 or sum(x["size"]for x in uploads.values())>128*MIB:
            raise HTTPException(429,"本次导入容量已满。请移除不用的材料再导入。")
        pending=True
        try:
            total=bytearray()
            async for block in req.stream():
                if len(total)+len(block)>MAX_FILE:raise HTTPException(413,"文件不能超过 25 MiB。")
                total.extend(block)
            name=unquote(req.headers.get("x-filename",""))
            try:doc=await asyncio.to_thread(render,name,bytes(total),page_limit=100)
            except ValueError as exc:raise HTTPException(422,str(exc))from None
            if sum(len(p['text'])for p in doc['pages'])>82000 or any(len(p['text'])>9000 for p in doc['pages']):
                raise HTTPException(422,"可读文本过长，请拆分材料。每页不超过 9,000 字，合计不超过 82,000 字。")
            index=Evidence(doc['pages'])
            if not index.src or all(len(v['quote'])>1200 for v in index.src.values()):
                raise HTTPException(422,"没有可用的原句，请改用可选中文字的 PDF。")
            handle='u-'+token_urlsafe(24)
            info=dict(id=handle,title=doc['title'],pages=doc['pages'],uploaded=True,
                       board=deepcopy(default_board or next(iter(library.values()))["board"]),purpose="planning",
                       goal='比较首期的两种安排，听取管理层的保留意见，准备下一次修订。',
                       excerpt=len(index.src)>48 or sum(len(v['quote'])+len(k)+4 for k,v in index.src.items())>2780,
                       views=[f"/api/page/{handle}/{n}"for n in range(1,len(doc['pages'])+1)])
            uploads[handle]=dict(info=info,images=doc['images'],time=monotonic(),size=sum(map(len,doc['images'])))
            return info
        finally:
            pending=False

    @app.get("/api/material/{handle}")
    async def material(handle:str):
        return custom(handle)["info"]

    @app.get("/api/page/{handle}/{n}")
    async def original(handle:str,n:int):
        data=custom(handle)
        if not 1<=n<=len(data["images"]):raise HTTPException(404)
        return Response(data["images"][n-1],media_type="image/png")

    @app.post("/api/discard")
    async def discard(request:Request):
        handle=(await request.json()).get('case')
        if not isinstance(handle,str)or handle not in uploads:raise HTTPException(404)
        matches=[(key,r)for key,r in rooms.items() if r['setup']['case']==handle]
        if any(r["active"] for _,r in matches):raise HTTPException(409,"请先结束处理。")
        for key,r in matches:
            del rooms[key]
            for t,j in list(jobs.items()):
                if j['room']==key:del jobs[t]
        del uploads[handle]
        return dict(removed=True)

    @app.get("/v6-api/status")
    async def current_status():
        data=await catalog()
        return {k:v for k,v in data.items() if k!="cases"}

    @app.get("/api/catalog")
    async def catalog():
        if online:
            cap=await remote.capabilities(gateway)
            return dict(version="6.15",defaultMode="remote" if official else "demo",
                        official=official,automaticFallback=False,externalInference=True,
                        archive="/v66/" if archive else None,cases=list(library.values()),models=[],
                        defaultModel="remote",speech=speech.available(),**cap)
        values=await asyncio.gather(*(engine.ready(k) for k in REGISTRY))
        mode=[dict(id=k,name=REGISTRY[k][1],available=ok) for k,ok in zip(REGISTRY,values)]
        return dict(version="6.15",defaultMode="local" if official else "demo",
                    official=official,automaticFallback=False,externalInference=False,
                    archive="/v66/" if archive else None,cases=list(library.values()),models=mode,defaultModel="q35",speech=speech.available())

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

    if online:remote.mount(app,room,gateway)

    @app.post("/api/open")
    async def create(body:Start):
        clean()
        if online!=(body.model=="remote"):
            raise HTTPException(422,"请刷新页面并选择正式会谈模型。")
        if body.openingMinutes>=body.totalMinutes:
            raise HTTPException(422,"请给交流留出时间，开场时长须短于会议总时长。")
        if body.case not in library and not body.case.startswith("u-"):raise HTTPException(404,"找不到该虚构材料。")
        if len(rooms)>=32:raise HTTPException(429,"本机会谈已满，请稍后再试。")
        template=library[body.case] if body.case in library else custom(body.case)['info']
        b=body.board
        if not 3<=len(b.people)<=8 or len({p.title for p in b.people})!=len(b.people):
            raise HTTPException(422,"请设置 3 至 8 个可区分的席位。")
        if (any(len(l.note)>150 for l in b.relations) or
            any(len(p.title)>30 or max(map(len,[p.concerns,p.interests,p.background,p.boundary]))>150 for p in b.people)):
            raise HTTPException(422,"岗位称谓限 30 字，职责与关系各限 150 字。")
        pages=template["pages"]
        setup=Context.model_validate(dict(purpose="planning",board=b.model_dump(by_alias=True),
                  topics=[dict(id=t,title=n,refs=[p['p'] for p in pages if p['text']][:6]) for t,n in
                          zip(("scope","system","staffing","value","mandate"),("范围与推进","既有能力","资源排期","经营成效","权责与取舍"))],
                  goal=BOUND[body.purpose]+" · "+body.goal+"（仅收集修订意见，不作决定。）",
                  pages=pages,turns=[],engine=dict(provider="demo",model="offline")))
        sid=token_urlsafe(24)
        rooms[sid]=dict(used=monotonic(),meeting=Council(setup),active=None,results=[],
                        setup=body.model_dump(by_alias=True))
        return dict(session=sid,workload=rooms[sid]["meeting"].workload())

    @app.get("/api/state/{session}")
    async def state(session:str):
        r=room(session)
        return dict(results=r["results"],job=r["active"],workload=r["meeting"].workload())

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
                j.update(stage="正在核对模型与授权" if online else "正在准备会谈")
                if online:
                    batch=remote.Batch(gateway,r,body)
                    remote.require(r,body)
                elif not await engine.ready(body.model):raise RuntimeError("model")
                context,prior=envelope(draft,r["setup"],r["results"],body)
                picked=acknowledged_extra(r["results"],body)
                if picked:
                    context['发言关系']['顾问明确承接的公开意见']=dict(来自=draft.offices[picked['id']],
                        原话=picked['text'],原页=picked['refs'],轮次=picked['seq'])
                limiter=asyncio.Semaphore(3)
                async def call(phase,seat,packet):
                    async with limiter:
                        return await query(phase,seat,packet)
                async def query(phase,seat,packet):
                    packet=enrich(packet,phase,context,body)
                    if j['state']!='running':raise asyncio.CancelledError
                    if j["stage"]!=STAGES[phase]:
                        j["stage"]=STAGES[phase]
                        j.pop("lastChunk",None)
                    if online:
                        receipt=await batch.infer(phase,seat,packet)
                        j["lastChunk"]=monotonic()
                    else:
                        receipt=await engine.infer(body.model,phase,packet)
                        if receipt["model"]!=body.model+"-612" or signature(packet)!=receipt['hash']:
                            raise RuntimeError("identity")
                    receipts.append(dict(phase=phase,seat=seat,request=packet,**receipt))
                    j['completed']+=1
                    return deepcopy(receipt["result"])
                async with asyncio.timeout(max(600, j["total"]*110)):
                    if not draft.ctx['memory']:await draft.read_all(call)
                    row=await draft.advance(dict(answer=body.answer,page=body.page),call)
                value=publish_exchange(draft,row,r["results"],body,deliver)
                value.update(model=body.model,seconds=round(monotonic()-j["start"],2))
                if online:
                    value.update(**batch.describe())
                else:value["modelName"]=REGISTRY[body.model][1]
                if j["state"]!="running" or token!=r["active"]:return
                if observe:observe(r['setup'],row,receipts,value)
                if prior is not None:
                    r['results'][-1]['reactions']=prior['reactions']
                if online:r['pins']=batch.pins
                r['meeting']=draft
                r['results'].append(value)
                j.update(result=value,state="done",stage="本轮已记录")
        except asyncio.CancelledError:
            j.update(state="cancelled",stage="已取消")
        except Exception as exc:
            detail=describe(exc)
            if online:
                if r["active"]==token:r.pop("grant",None)
                detail=(str(exc.detail) if isinstance(exc,HTTPException) else
                        "模型等待超时。" if isinstance(exc,TimeoutError) else "返回结构或证据核验未完成。")
                detail+=" 已发出的请求可能产生费用。"
            j.update(state="failed",stage="未完成",detail=detail+" 保留草稿与已有会谈，未切换模型。")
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
        if body.lane!="opening" and len(body.answer)>1000:
            raise HTTPException(422,"开场以外的每次发言请控制在 1,000 字以内。")
        try:
            validate_thread(r["results"],body)
            acknowledged_extra(r["results"],body)
        except ValueError as exc:
            raise HTTPException(409,str(exc)) from None
        if online!=(body.model=="remote"):
            raise HTTPException(403,"不允许自动切换会谈模式。")
        if online:remote.require(r,body)
        token=token_urlsafe(24)
        r["active"]=token
        j=jobs[token]=dict(room=body.session,start=monotonic(),stage="正在准备本轮会谈",
            completed=0,total=r["meeting"].workload(),state="running")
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
            if rec["active"]==body.job:
                rec['active']=None
                rec.pop("grant",None)
            j['task'].cancel()
            await asyncio.gather(j['task'],return_exceptions=True)
        return progress(j)
    return app
