"""Opt-in, transport-free comparison for synthetic planning discussions.

Not an app route. The host controls input screening, sampling, budget and
persistence. No provider calls, disk access or implicit history here.
"""
from copy import deepcopy
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict

from v6 import presence
from v6.agents import Forum, indexed, verify_links
from v6.continuity import PARSE, RESPOND, Thread
from v6.schema import Context, TopicKey


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Span(Record):
    p: int
    quote: str


class Brief(Record):
    concern: str
    criterion: str
    links: list[Span]


class Bid(Record):
    topic: TopicKey
    thought: str
    reason: str
    links: list[Span]
    answerQuote: str
    issue: Literal["ready", "reserved", "open", "outside"]
    direction: Literal["raise", "keep", "lower"]
    signal: Literal["grounded", "limited", "unanswered", "overreach", "unchanged"]
    changeReason: str
    decisive: bool
    intervention: Literal["pursue", "shift", "yield"]
    question: str


READ = """你是虚构规划会中的 self 席。按页读完全案，独立概括本席关切的管理选择 concern 和判断条件 criterion。不要替别席表态。各限一句。links 从不同原页摘二至三条与判断直接相关的短原文，每条含页序 p 与连续原句片段 quote，逐字摘录。"""
ROUTE = PARSE + """只作公开议程分流，给出 seat 编号和一句 reason 说明为什么此时应由该席回应。不拟台词，不推定个人态度。"""
SPEAK = RESPOND + """
仅 question 是现场说的话，其他字段是本席简短判断记录。可以反驳、提出具体修订意见或保留，不必问句。只听到 history 的公开内容和当前 answer，立场不随主持席走。区分方案原文、最新提议与尚未证实的推断。回应当前取舍，有实质增量，不泛谈。最后一轮收住有依据的意见或待证项。
thought 一句还原对象、当前主张与限定，reason 一句说明影响取舍的依据。links 摘一至三条能核实前提的原页连续短引文，逐字不改。answerQuote 从本次顾问发言中连续逐字摘录关键短语。issue 为本席对本项建议认可、保留、待证或无关，绝不表示批准。direction 仅表示整体方向支持度变化。signal 单独反映对顾问信任的依据，依次为有据、有边界、回避、越界、无变化。changeReason 一句分别说明二者变化或不变，不因礼貌、重复或职位加分。decisive 只在本席的意见实质改变规划取舍时为真。intervention 为接续、另起或让出，另起须有结转理由，无新增意见可让出并留空 question。"""


def envelope(instruction, data, schema):
    return dict(instructions=instruction, data=data, schema=schema)


def verified(links, pages):
    try:
        verify_links(links, indexed(pages))
        return all(v["quote"] in pages[v["p"] - 1]["text"] for v in links)
    except (HTTPException, KeyError, IndexError):
        return False


class Replay:
    """One independent history. Every response is sourced to one bid."""

    def __init__(self, setup: Context):
        if setup.turns or setup.prompt or setup.memory or setup.answer or setup.purpose != "planning":
            raise ValueError("Start with a fresh planning session")
        if any(power != "advise" for p in setup.board.people for power in p.powers.values()):
            raise ValueError("Only feedback sessions")
        if any((page.kind != 'text' or not page.text) and not (getattr(self, 'permit_empty_images', False) and page.kind=='none' and not page.text) for page in setup.pages):
            raise ValueError("Only synthetic text")
        self.setup = setup
        self.ctx = setup.model_dump(by_alias=True)
        self.ctx["manual"] = ""
        self.topics = {t.id: t.title for t in setup.topics}
        self.offices = {p.id: p.title for p in setup.board.people}
        self.pages = [dict(p=p.p, text=p.text) for p in setup.pages]
        self.history = []

    def forum(self):
        return Forum(self.ctx, self.setup, None)

    def base(self):
        return dict(goal=self.ctx["goal"], topics=self.topics, pages=self.pages)

    def reading(self, k):
        profile = self.forum().common(k)["self"]
        return envelope(READ, dict(**self.base(), self=profile), Brief.model_json_schema())

    def initialize(self, briefs):
        if set(briefs) != set(self.offices) or self.ctx["memory"]:
            raise ValueError("Expected exactly one reading per seat")
        for k, value in briefs.items():
            brief = Brief.model_validate(deepcopy(value)).model_dump()
            self.ctx["memory"][k] = dict(brief=brief, thought=brief["concern"],
                                         verified=verified(brief["links"], self.ctx["pages"]))

    def begin(self, turn, final):
        if len(self.ctx["turns"]) != len(self.history) or self.ctx["answer"]:
            raise ValueError("Finish the pending turn first")
        if not self.ctx["memory"] or not turn["answer"] or not 1 <= turn["page"] <= len(self.pages):
            raise ValueError("Missing reading, active page or answer")
        self.ctx.update(activePage=turn["page"], answer=turn["answer"])
        thread = Thread.read(self.ctx)
        self.public = dict(**self.base(), offices=self.offices, floorState=thread.pointers(),
                           history=deepcopy(self.history), answer=thread.now.consultant, final=final)

    def route(self):
        data = dict(**self.public, responsibilities={p.id: p.interests for p in self.setup.board.people})
        schema = dict(type="object", additionalProperties=False, required=["seat", "reason"],
                      properties={"seat": dict(type="string", enum=list(self.offices)),
                                  "reason": dict(type="string")})
        return envelope(ROUTE, data, schema)

    def opinion(self, k):
        forum = self.forum()
        doc = self.ctx["memory"][k]
        seat = dict(forum.common(k)["self"])
        seat["initialSupport"] = seat.pop("support")
        prev = forum.previous[k]
        own = dict(brief=doc["brief"], prior=doc.get("prior"), support=prev["support"], trust=prev["trust"])
        return envelope(SPEAK, dict(**self.public, self=seat, own=own), Bid.model_json_schema())

    async def requests(self, seats):
        async def prepare(k):
            return self.opinion(k)
        return await self.forum().parallel(prepare, seats)

    def finish(self, raw, route=None):
        if not self.ctx["answer"]:
            raise ValueError("Call begin first")
        required = {route["seat"]} if route else set(self.offices)
        if set(raw) != required:
            raise ValueError("Missing or extra opinions")
        bids = {k: Bid.model_validate(raw[k]).model_dump() for k in self.offices if k in raw}
        forum = self.forum()
        checks = {}
        for k, v in bids.items():
            checks[k] = dict(source=verified(v["links"], forum.pages),
                             quote=bool(v["answerQuote"] and v["answerQuote"] in self.ctx["answer"]))
            v.update(revisit="", aside="")
        # Ranking is deliberately identical to the app, including tie breaks.
        pool = dict(bids)
        order = []
        while pool:
            winner = forum.floor_order(pool)
            order.append(winner)
            del pool[winner]
        key = order[0]
        selected = bids[key]
        floor = forum.question(key, selected)
        if selected["intervention"] == "yield":
            floor["text"] = ""
        positions = []
        for k in self.offices:
            bid = bids.get(k)
            if bid and not all(checks[k].values()):
                # Flag the original. Do not give credit or generate a replacement.
                bid = None
            # No opening chair question. Use the bid topic, never a stale floor topic.
            forum.topic = bid["topic"] if bid else selected["topic"]
            pos = forum.ballot(k, bid)
            if bid:
                # Independent evidence signals, no global adjudicator or approval.
                local = dict(self.ctx, prompt=dict(topic=bid["topic"], speaker=key))
                event = dict(kind="proposal", level="hold" if not bid["answerQuote"] else "evidence",
                             action=bid["answerQuote"], boundary=bid["thought"],
                             evidence=bid["links"], reading=bid["reason"])
                presence.annotate(local, [pos], event, remote=True)
                self.ctx["memory"][k].update(thought=bid["thought"], prior={
                    field: bid[field] for field in ("thought", "reason", "issue", "changeReason")})
            else:
                pos["trust"] = forum.previous[k]["trust"]
            positions.append(pos)
        # Entry i stores the previous floor, the current consultant and next floor.
        prior = self.ctx["prompt"] or dict(speaker=None, text="", refs=[],
                                            topic=selected["topic"], basisMethod="record")
        self.ctx["turns"].append(dict(prompt=prior, answer=self.ctx["answer"],
                                      result=dict(positions=positions, next=floor, reactions=[])))
        shared = dict(answer=self.ctx["answer"], speaker=key, text=floor["text"], refs=floor["refs"])
        self.history.append(shared)
        self.ctx.update(prompt=floor, answer="")
        return dict(**shared, checks=checks, bids=deepcopy(raw), order=order, route=route,
                    positions=positions, authorization="feedback_only")
