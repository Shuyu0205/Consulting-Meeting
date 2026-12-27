"""Contract probes with human fixtures. No model, token usage or network.

The tests call the ASGI app including its unmodified 6.13 plan / bid / vet /
allocation and update paths. A frozen receipt proves transport and accounting
only. It cannot establish naturalness or decision quality.
"""
import asyncio
from copy import deepcopy
import json
from pathlib import Path
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

import httpx

from v6.choice613 import ChoiceRoom
from v6.local_room import signature
from v6.studio614 import app_for


def synthetic():
    # Use the same wholly invented briefing that is bundled with the UI.
    return json.loads((Path(__file__).parents[2] / "demo614.json").read_bytes())


OPEN = "我的建议是保留主馆续约专场。我会先请合作馆确认能否错开首站。"
ASIDE = "对方还没有同意，不能先把档期写死。我建议把改期列为再谈条件。"
MAIN = "如果合作馆不同意改期，我建议保住主馆专场，首站暂缓。"
FIRST = "主馆续约的窗口不能丢。如果对方不同意改期，巡展首站还办不办？"
SECOND = "对方把派讲师列为签约条件，这个条件现在有变动吗？"
REFRAME = "日期还没谈妥。我关心的是，有没有必要把首站保留在本季规划里？"
CLOSED = "那就先保住主馆专场，首站只列为备选。这一点我没别的意见。"


class Frozen:
    """Controlled replies keyed to a named test step, never served as a model."""
    def __init__(self):
        self.step = "offer"
        self.block = asyncio.Event()
        self.entered = asyncio.Event()
        self.fail = None
        self.calls = []
        self.names = {p["title"]:p["id"] for p in synthetic()["board"]["people"]}

    async def ready(self, key):
        return key in {"q35", "q3"}

    async def infer(self, key, phase, packet):
        data = packet["data"]
        seat = self.names.get(data.get("席位") or data.get("本席", {}).get("本职"), "")
        self.calls.append((key,phase,seat,deepcopy(packet)))
        if self.fail == phase:
            raise RuntimeError("cut")
        if self.block.is_set():
            self.entered.set()
            await asyncio.sleep(60)
        props = packet["schema"]["properties"]
        reply = {field:prop["enum"][0] if "enum" in prop else "模拟。" for field,prop in props.items()}
        if phase == "read":
            reply.update(主张=seat+"预读",底线="不影响主馆续约。",待议="能否错开档期？",
                         依据="P3.3",关联="P4.5")
        if phase == "plan":
            reply.update(事项="资源排期",基线="P3.3",限制="P3.5",未确认="P4.5",
                         现行条件="无",失效片段="无",仍有效片段="无",
                         承接="D1" if "D1" in data["历次选择"] and self.step != "new" else "另议",
                         变化="延续" if "D1" in data["历次选择"] else "新提")
        opening = self.step in ("offer", "missing", "veto", "same", "extra", "wrap", "leak")
        is_main = seat == ("F" if self.step=="other" else "M") and self.step != "listen"
        is_aside = seat == "T" and opening
        extra = is_aside and self.step == "extra"
        line = (CLOSED if self.step in ("close","new","wrap","other") else FIRST if opening else REFRAME)
        if phase == "seat":
            reply.update(本职判断=seat+"保持续约窗口。",行为="听取",发言="",单项="待议",
                         依据="P3.3",关联="P3.5")
            if is_main:
                reply.update(行为="收束" if line == CLOSED else "质疑",发言=line,
                             单项="接受" if line == CLOSED else "待议")
            if is_aside:
                reply.update(行为="补充" if extra else "质疑",
                              发言="补充一句，对方要求讲师驻场。" if extra else SECOND,
                              依据="P4.4",关联="P4.5")
                if self.step == "leak":reply.update(本职判断=SECOND)
                if extra:
                    reply["回应片段"] = props["回应片段"]["enum"][-1]
            if seat == "T" and self.step=="reframe":
                reply.update(本职判断="已把改期列作条件，尚不能确定讲师排期。",单项="保留",
                             顾问信任="增加",全案立场="更支持")
        if phase == "check":
            reply.update(事实依据="P3.3",必要前提="P3.5",理由="保持续约窗口",变化依据="仅局部",
                         角色="主责" if seat=="M" else "关联",推进="新障碍")
            if is_main:
                reply["推进"]="确认边界" if line==CLOSED else "新障碍" if opening else "新事实改变取舍"
            if is_aside:
                reply.update(事实依据="P4.4",必要前提="P4.5",理由="驻场仍是签约条件",
                             推进="独立补充" if extra else "未回应的条件")
                if self.step=="missing":reply["事实依据"]="缺证"
                if self.step=="veto":reply["权限"]="越权"
                if self.step=="same":reply.update(事实依据="P3.3",必要前提="P3.5")
            if seat=="T" and self.step=="reframe":
                reply.update(变化依据="新增依据",全案变化有据="是")
        for field,prop in props.items():
            if "enum" in prop:
                assert reply[field] in prop["enum"],(field,reply[field],prop["enum"])
        return dict(model=key+"-612",hash=signature(packet),result=reply)


class ContextDelivery(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.fixture = Frozen()
        self.audit = []
        self.case = synthetic()
        app = app_for({self.case["id"]:self.case},runtime=self.fixture,
                      observe=lambda *args:self.audit.append(deepcopy(args)))
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                     base_url="http://localhost",headers={"X-Contra":"614"})
        self.config = dict(case=self.case["id"],model="q35",purpose="alignment",
                           totalMinutes=65,openingMinutes=7,board=self.case["board"],
                           **{k:self.case[k] for k in ("goal","constraint","outcome")})
        self.sid = await self.open()

    async def asyncTearDown(self):
        await self.client.aclose()

    async def open(self):
        res = await self.client.post("/api/open",json=self.config)
        self.assertEqual(res.status_code,200,res.text)
        return res.json()["session"]

    async def state(self):
        return (await self.client.get("/api/state/"+self.sid)).json()

    async def start(self, answer=OPEN, lane="opening", **extra):
        seq = len((await self.state())["results"])+1
        fields = dict(session=self.sid,seq=seq,page=3,model="q35",answer=answer,lane=lane)
        fields.update(extra)
        return await self.client.post("/api/turn",json=fields)

    async def play(self, answer=OPEN, lane="opening", success=True, **extra):
        res = await self.start(answer,lane,**extra)
        self.assertEqual(res.status_code,200,res.text)
        for _ in range(100):
            msg = (await self.client.get("/api/job/"+res.json()["job"])).json()
            if msg["state"]!="running":
                self.assertEqual(msg["state"],"done" if success else "failed",msg)
                return msg["result"]
            await asyncio.sleep(.01)
        self.fail("Fixture stalled")

    async def aside(self, **extra):
        return await self.play(ASIDE,"aside",replyTo=1,asideSeat="T",**extra)

    async def test_opening_context_for_every_seat(self):
        result = await self.play()
        self.assertEqual(ChoiceRoom.version,"6.13")
        self.assertEqual(result["permission"],"feedback_only")
        self.assertEqual(len(self.fixture.calls),10)
        for phase in ("read","seat","check"):
            self.assertEqual({c[2] for c in self.fixture.calls if c[1]==phase},{"M","F","T"})
        for key,phase,seat,packet in self.fixture.calls:
            agenda = packet["data"]["会议约定"]
            self.assertEqual(agenda["会议分钟"],65)
            self.assertEqual(agenda["开场分钟"],7)
            self.assertEqual(agenda["审议目标"],self.config["goal"])
            self.assertEqual(agenda["约束"],self.config["constraint"])
            self.assertEqual(agenda["希望形成"],self.config["outcome"])
            self.assertIn("无权",agenda["本次授权"])
            self.assertEqual(packet["data"]["发言关系"]["阶段"],"顾问开场")
            if phase=="read":
                self.assertEqual(packet["data"]["顾问开场原话"],OPEN)
                self.assertIn("P4.5",packet["data"]["材料原文"])
            if phase in ("seat","check"):
                self.assertEqual(packet["data"]["当轮"]["顾问现在说"],OPEN)
            if phase=="seat":
                for other in set(["M","F","T"])-{seat}:
                    self.assertNotIn(other+"预读",str(packet))
        self.assertEqual(result["speaker"],"M")
        self.assertEqual(result["text"],FIRST)
        self.assertEqual(result["reactions"][0]["text"],SECOND)
        self.assertTrue(result["reactions"][0]["pending"])

    async def test_frozen_aside_changing_state_then_main_preserves_sources(self):
        initial = await self.play()
        self.fixture.step = "reframe"
        other = await self.aside(model="q3")
        self.assertEqual(len(self.fixture.calls),17)
        self.assertEqual(other["resume"],dict(kind="reframe",text=REFRAME))
        self.assertEqual(other["lane"],"aside")
        self.assertTrue(other["heardAside"])
        self.assertEqual(other["model"],"q3")
        self.assertEqual(other["decision"]["track"],"D1")
        self.assertFalse(other["reactions"])
        for key,phase,seat,packet in self.fixture.calls[10:]:
            self.assertEqual(key,"q3")
            relation = packet["data"]["发言关系"]
            self.assertEqual(relation["主发言"]["原话"],FIRST)
            self.assertEqual(relation["插问"]["原话"],SECOND)
            self.assertNotIn(MAIN,str(packet))
            if phase=="seat":
                self.assertEqual(packet["data"]["当轮"]["顾问现在说"],ASIDE)
        prev = {p["id"]:p for p in initial["positions"]}
        nxt = {p["id"]:p for p in other["positions"]}
        self.assertEqual([(nxt[k]["support"]-prev[k]["support"],nxt[k]["trust"]-prev[k]["trust"])
                          for k in ("M","F","T")],[(0,0),(0,0),(1,1)])
        self.assertEqual(nxt["T"]["issue"],"reserved")
        self.assertEqual(nxt["T"]["assent"],"not_requested")
        self.assertTrue(nxt["T"]["answerQuote"])
        self.assertIn(nxt["T"]["answerQuote"],ASIDE)
        state = await self.state()
        self.assertFalse(state["results"][0]["reactions"][0]["pending"])
        self.assertEqual((await self.start(ASIDE,"aside",replyTo=1,asideSeat="T")).status_code,409)
        self.fixture.step="close"
        finish = await self.play(MAIN,"main",replyTo=1)
        self.assertEqual(finish["answer"],MAIN)
        self.assertEqual(finish["phase"],"wrap")
        self.assertEqual(finish["permission"],"feedback_only")
        for key,phase,seat,packet in self.fixture.calls[17:]:
            relation = packet["data"]["发言关系"]
            self.assertEqual(relation["已回应插问原话"],ASIDE)
            self.assertEqual(relation["主发言"]["原话"],FIRST)
            self.assertEqual(relation["插问后的发言"]["原话"],REFRAME)
            self.assertEqual(relation["插问"]["原话"],SECOND)

    async def test_pending_event_not_in_hidden_history_if_never_delivered(self):
        await self.play()
        self.fixture.step="close"
        await self.play(MAIN,"main",replyTo=1)
        self.assertEqual((await self.state())["results"][0]["reactions"],[])
        for _,_,_,p in self.fixture.calls[10:]:
            self.assertNotIn(SECOND,str(p))

    async def test_heard_but_skipped_is_not_an_aside_response(self):
        await self.play()
        self.fixture.step="listen"
        nxt=await self.play(MAIN,"main",replyTo=1,heardAside=True)
        self.assertNotIn("resume",nxt)
        self.assertEqual(nxt["lane"],"main")
        self.assertFalse((await self.state())["results"][0]["reactions"][0]["pending"])
        for _,_,_,p in self.fixture.calls[10:]:
            self.assertIn(SECOND,str(p))

    async def test_same_author_verified_wrap_only_can_finish_the_main_point(self):
        await self.play()
        self.fixture.step="close"
        self.assertEqual((await self.aside())["resume"],dict(kind="closed",text=CLOSED))
        for step in ("listen","new","other"):
            self.sid=await self.open()
            self.fixture.step="offer"
            await self.play()
            self.fixture.step=step
            nxt=await self.aside()
            self.assertEqual(nxt["resume"],dict(kind="continue",text=""))
            self.assertEqual(nxt["permission"],"feedback_only")

    async def test_rejected_candidate_wrap_or_duplicate_never_made_an_interrupt(self):
        for step in ("missing","veto","same","wrap"):
            self.sid=await self.open()
            self.fixture.step=step
            nxt=await self.play()
            self.assertFalse(nxt["reactions"],step)
            self.assertNotIn(SECOND,str(nxt))

    async def test_ordinary_613_supplement_remains_a_supplement(self):
        self.fixture.step="extra"
        nxt=await self.play()
        self.assertEqual(nxt["reactions"][0]["kind"],"supplement")
        self.assertEqual((await self.start(ASIDE,"aside",replyTo=1,asideSeat="T")).status_code,409)

    async def test_bad_target_no_opening_or_edited_draft_never_starts(self):
        self.assertEqual((await self.start(MAIN,"main")).status_code,409)
        self.assertEqual((await self.start(OPEN,mainDraft="不要出站")).status_code,422)
        await self.play()
        self.assertEqual((await self.start(OPEN)).status_code,409)
        for spec in (dict(replyTo=0,asideSeat="T"),dict(replyTo=1,asideSeat="F"),
                     dict(replyTo=13,asideSeat="T")):
            self.assertEqual((await self.start(ASIDE,"aside",**spec)).status_code,409)
        self.assertEqual(len(self.fixture.calls),10)

    async def test_cancel_and_inference_error_do_not_spend_an_aside(self):
        await self.play()
        initial=await self.state()
        self.fixture.step="reframe"
        self.fixture.fail="check"
        await self.aside(success=False)
        self.assertEqual(await self.state(),initial)
        self.fixture.fail=None
        self.fixture.block.set()
        job=(await self.start(ASIDE,"aside",replyTo=1,asideSeat="T")).json()
        await asyncio.wait_for(self.fixture.entered.wait(),1)
        self.assertEqual((await self.start(MAIN,"main")).status_code,409)
        cancelled=(await self.client.post("/api/cancel",json=job)).json()
        self.assertEqual(cancelled["state"],"cancelled")
        self.assertEqual(await self.state(),initial)
        self.fixture.block.clear()
        self.assertEqual((await self.aside())["resume"]["kind"],"reframe")

    async def test_timing_and_transport_limits(self):
        for update in (dict(totalMinutes=4),dict(openingMinutes=0),dict(openingMinutes=60,totalMinutes=60),
                       dict(outcome="甲"*151),dict(constraint="甲"*151)):
            self.assertEqual((await self.client.post("/api/open",json={**self.config,**update})).status_code,422)
        self.assertEqual((await self.start("甲"*5001)).status_code,422)
        opening=("这是一段模拟陈述。"*600)[:4999]+"。"
        row=await self.play(opening)
        self.assertEqual(row["answer"],opening)
        self.assertEqual((await self.start("甲"*1001,"main")).status_code,422)
        self.assertEqual([q["data"]["顾问开场原话"] for _,p,_,q in self.fixture.calls if p=="read"],
                         [opening]*3)

    async def test_no_provider_changed_no_other_version_or_cross_origin(self):
        cfg=(await self.client.get("/api/catalog")).json()
        self.assertEqual(cfg["version"],"6.14")
        self.assertEqual({m["id"] for m in cfg["models"]},{"q3","q35"})
        self.assertEqual((await self.client.get("/v613/")).status_code,404)
        self.assertEqual((await self.client.get("/api/catalog",headers={"sec-fetch-site":"cross-site"})).status_code,403)
        self.assertEqual((await self.client.post("/api/open",headers={"x-contra":"613"},json=self.config)).status_code,403)
        self.assertEqual((await self.client.post("/api/open",json={**self.config,"model":"remote"})).status_code,422)

    async def test_pending_bid_does_not_leak_into_seat_detail(self):
        self.fixture.step="leak"
        first=await self.play()
        self.assertTrue(first["reactions"][0]["pending"])
        pos = next(p for p in first["positions"] if p["id"]=="T")
        self.assertTrue(pos["assessed"])
        self.assertEqual(pos["issue"],"open")
        self.assertNotIn(SECOND,str({k:v for k,v in first.items() if k!="reactions"}))
        # Independent judgment is intact inside the engine.
        self.assertEqual(self.audit[-1][1]["votes"]["T"]["after"]["reason"],SECOND)
        self.fixture.step="listen"
        await self.play(MAIN,"main",replyTo=1)
        self.assertNotIn(SECOND,str((await self.state())["results"]))

    async def test_previous_version_prompts_gates_and_positions_with_same_receipts(self):
        from v6.studio613 import app_for as old
        await self.play()
        self.fixture.step="close"
        await self.play(MAIN,"main",replyTo=1)
        fixture = Frozen()
        receipts = []
        app = old({self.case["id"]:self.case},runtime=fixture,
                  observe=lambda *args:receipts.append(deepcopy(args)))
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                    base_url="http://localhost",headers={"X-Contra":"613"}) as c:
            prev={k:self.config[k] for k in ("case","model","purpose","goal","board")}
            sid=(await c.post("/api/open",json=prev)).json()["session"]
            for seq,answer in enumerate((OPEN,MAIN),1):
                if seq==2: fixture.step="close"
                body=dict(session=sid,seq=seq,answer=answer,model="q35",page=3)
                job=(await c.post("/api/turn",json=body)).json()["job"]
                for _ in range(100):
                    msg=(await c.get("/api/job/"+job)).json()
                    if msg["state"]!="running":
                        self.assertEqual(msg["state"],"done")
                        break
                    await asyncio.sleep(.01)
        self.assertEqual(len(receipts),2)
        self.assertEqual(len(fixture.calls),17)
        for earlier,now in zip(receipts,self.audit,strict=True):
            for field in ("selection","assessments","exclusions","speaker","text","positions","choice","floor"):
                a,b=deepcopy(earlier[1][field]),deepcopy(now[1][field])
                if field=="selection":
                    a.pop("ticket")
                    b.pop("ticket")
                self.assertEqual(a,b,field)
            for a,b in zip(earlier[2],now[2],strict=True):
                after=deepcopy(b["request"])
                for field in ("发言关系","会议约定","顾问开场原话"):
                    after["data"].pop(field,None)
                self.assertEqual(after,a["request"])

    async def test_import_board_separated_from_rehearsal_and_voice_endpoint_preserved(self):
        default=deepcopy(self.config["board"])
        default["people"][0]["interests"]="经营成果与投入的平衡。"
        app=app_for({self.case["id"]:self.case},runtime=self.fixture,default_board=default)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                    base_url="http://localhost",headers={"X-Contra":"614"}) as c:
            data=(Path(__file__).parents[2]/"examples613"/"demo.pdf").read_bytes()
            req=await c.post("/api/import",headers={
                "Content-Type":"application/octet-stream","X-Filename":"sample.pdf"},content=data)
            self.assertEqual(req.status_code,200,req.text[:100])
            record=req.json()
            self.assertEqual(record["board"],default)
            self.assertEqual(len(record["views"]),4)
            self.assertEqual((await c.get(record["views"][2])).headers["content-type"],"image/png")
            voice=await c.get("/v6-api/speech",headers={"X-Contra":"4"})
            self.assertIn(voice.status_code,(200,503))

    async def test_restore_original_prompt_if_aside_did_not_move_main(self):
        actual_begin = ChoiceRoom.begin
        prompts=[]
        def observe(room, turn, final):
            prompts.append(deepcopy(room.ctx["prompt"]))
            return actual_begin(room, turn, final)
        with patch.object(ChoiceRoom,"begin",observe):
            await self.play()
            self.fixture.step="listen"
            kept = await self.aside()
            self.assertEqual(kept["resume"]["kind"],"continue")
            self.fixture.step="close"
            await self.play(MAIN,"main",replyTo=1)
        self.assertIsNone(prompts[0])
        self.assertEqual((prompts[1]["speaker"],prompts[1]["text"]),("T",SECOND))
        self.assertEqual((prompts[2]["speaker"],prompts[2]["text"]),("M",FIRST))

    async def test_receipt_failure_on_opening_does_not_freeze_an_abandoned_speech(self):
        self.fixture.fail="plan"
        await self.play(OPEN,success=False)
        self.assertEqual((await self.state())["results"],[])
        self.fixture.fail=None
        second="我们需要讨论改期，尚未许诺什么时候开场。"
        n=len(self.fixture.calls)
        await self.play(second)
        after=self.fixture.calls[n:]
        self.assertEqual(len(after),10)
        for _,phase,seat,q in after:
            self.assertNotIn(OPEN,str(q))
            if phase=="read":
                self.assertEqual(q["data"]["顾问开场原话"],second)
