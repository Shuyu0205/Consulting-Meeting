"""Opt-in host for a planning meeting. Never imports a key or selects a provider.

A host registers vetted documents and its own authorised inference function.
By default it accepts only the registered transcript, in order. Replay also
uses the normal session state machine. There is no live-to-replay fallback.

Use make_candidate with a non-public mapping of code to Script. The async
infer(case, seq, phase, seat, envelope) returns a validated model object
as a dict. The owner must enforce access, model identity, spending limits
and payload review in that callback. Use a single local worker. The original
application is not mounted. GET /v69/ opens this session only.
"""
import asyncio
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from secrets import token_urlsafe
from time import monotonic

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pydantic import Field

from .hybrid import Hybrid, Record
from .schema import Context


class Open(Record):
    case: str = Field(min_length=1, max_length=50)


class Line(Record):
    session: str
    seq: int = Field(ge=1, le=30)
    page: int = Field(gt=0)
    answer: str = Field(min_length=1, max_length=3900)


@dataclass
class Script:
    title: str
    setup: Context
    turns: list
    briefs: dict | None = None


def public(row):
    """A rejected or losing speech must not leak through another display field."""
    next_floor = row["floor"]
    return dict(speaker=row["speaker"], text=row["text"], pageRefs=row["refs"],
                topic=next_floor["topic"], phase=next_floor["phase"], basis=next_floor["basis"],
                positions=row["positions"], permission=row["permission"],
                heard=[k for k, v in row["triggers"].items() if v],
                issues=[{k: r[k] for k in ("key", "subject", "condition", "owner", "status", "links")}
                        for r in row["ledger"].values() if r["public"]])


def make_candidate(library, infer, *, model, replay, observe=None, max_sessions=24, free=False):
    """Only a trusted host can register a source. No client URLs, roles or histories."""

    if free and replay:
        raise ValueError("Replay cannot infer novel input")
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    rooms = {}
    web = Path(__file__).parent / "web"

    @app.middleware("http")
    async def protect(request: Request, call_next):
        if request.url.path.startswith("/v69"):
            if request.method == "POST":
                size = request.headers.get("content-length", "")
                if (request.headers.get("x-contra") != "69" or not size.isdecimal()
                        or len(size) > 6 or int(size) > 24000
                        or request.headers.get("sec-fetch-site") == "cross-site"):
                    return JSONResponse({"detail": "请用本会谈入口提交。"}, status_code=403)
            try:
                response = await call_next(request)
            except Exception:
                response = JSONResponse({"detail": "本轮未通过核验或模型不可用。记录未改动。"}, status_code=502)
            response.headers.update({"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
                                      "Referrer-Policy": "no-referrer",
                                      "Content-Security-Policy": "default-src 'self'; object-src 'none'; "
                                      "style-src 'self' 'unsafe-inline'; base-uri 'none'"})
            return response
        return await call_next(request)

    @app.get("/")
    def landing():
        return RedirectResponse("/v69/")

    @app.get("/v69/")
    def page():
        return FileResponse(web / "hybrid.html")

    @app.get("/v69-api/catalog")
    def catalog():
        return dict(version="6.9", replay=replay, model=model, free=free,
                    cases=[dict(id=k, title=v.title) for k, v in library.items()])

    @app.post("/v69-api/begin")
    async def open_room(body: Open):
        for key, rec in list(rooms.items()):
            if monotonic() - rec["used"] > 3600 and not rec["lock"].locked():
                del rooms[key]
        if body.case not in library or len(rooms) >= max_sessions:
            raise HTTPException(409, "材料不可用或会谈已满。")
        spec = library[body.case]
        session = token_urlsafe(24)
        meeting = Hybrid(deepcopy(spec.setup))
        if spec.briefs is not None:
            meeting.initialize(spec.briefs)
            if not all(x["verified"] for x in meeting.ctx["memory"].values()):
                raise HTTPException(422, "会前引文无法定位。")
        else:
            await meeting.read_all(lambda phase, k, q: infer(body.case, 0, phase, k, q))
        rooms[session] = dict(lock=asyncio.Lock(), meeting=meeting, used=monotonic(), case=body.case)
        return dict(session=session, pages=meeting.pages, board=meeting.ctx["board"],
                    goal=meeting.ctx["goal"], script=[] if free else spec.turns, replay=replay,
                    model=model, verified=list(meeting.ctx["memory"]))

    @app.post("/v69-api/respond")
    async def respond(body: Line):
        rec = rooms.get(body.session)
        if not rec or monotonic() - rec["used"] > 3600:
            raise HTTPException(409, "会谈已过期。")
        async with rec["lock"]:
            case = rec["case"]
            spec = library[case]
            meeting = rec["meeting"]
            line = dict(page=body.page, answer=body.answer)
            if body.seq != len(meeting.history) + 1 or body.page > len(meeting.pages):
                raise HTTPException(409, "发言顺序或页面不正确。")
            if not free and (body.seq > len(spec.turns) or spec.turns[body.seq-1] != line):
                raise HTTPException(403, "当前仅授权原定的虚构会段。")
            rec["used"] = monotonic()
            row = await meeting.advance(line, lambda phase, k, q: infer(case, body.seq, phase, k, q))
            if observe:
                observe(case, body.seq, deepcopy(row))
            return public(row)

    # Reuse the room renderer, without exposing the original provider or upload APIs.
    @app.get("/v6/{name}")
    def asset(name: str):
        if name not in {"ui.js", "presence.js", "room.js", "room.css", "hybrid.js", "hybrid.css"}:
            raise HTTPException(404)
        return FileResponse(web / name)

    return app
