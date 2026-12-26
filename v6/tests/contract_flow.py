"""6.3 offline wire tests. Only the HTTP response from the provider is simulated.

Use the public BX slides, no saved conversations or configured credentials. These
tests exercise parsing, permissions and decisions, not a model's judgment.
"""
import contextlib
import json
import secrets
import socket
import sys
import unittest
from copy import deepcopy
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v6 import access, app, policy, provider, schema

ORIGIN = "http://contra.invalid"
TITLE = "in-memory-fixture"
SNAP = TITLE + "-2026-01-01"
OTHER = TITLE + "-2026-01-02"
COMPAT = "https://example.invalid/test/v1"
MODEL = dict(provider="openai", credential="OPENAI_API_KEY", model=TITLE, base=provider.OPENAI)
ALT = dict(provider="compatible", credential="CONTRA_TEST_API_KEY", model=TITLE, base=COMPAT)
QUOTES = {
    "scope": (4, "费用归属或金额改变，受影响的预算负责人重新确认。"),
    "system": (10, "禁止从作业台直接记账、改预算或发起银行支付。"),
}


def quote(topic):
    page, text = QUOTES[topic]
    return dict(p=page, quote=text)


def make_board():
    people = []
    for pid, name, support, power in [
        ("president", "经营负责人", 0, "approve"),
        ("cfo", "财务负责人", 2, "consent"),
        ("cto", "系统负责人", -1, "advise"),
    ]:
        people.append(dict(id=pid, name=name, title=name, concerns="试点边界",
                           focus=["scope", "system"], support=support,
                           powers={k: power for k in schema.IDS},
                           influence={k: 2 for k in schema.IDS}))
    return dict(people=people, relations=[], highest="president")


def proposed_seats(options):
    seats = []
    for person in make_board()["people"]:
        powers = person.pop("powers")
        influence = person.pop("influence")
        seats.append(dict(**person, background="合成职能经验", interests="减少两厂等待",
                          boundary="只讨论验证", rationale="需专业确认", evidence=quote("scope"),
                          mandates=[dict(topic=k, power=powers[k], influence=influence[k])
                                    for k in schema.IDS]))
    if options.get("badquote"):
        seats[0]["evidence"]["p"] = 10
    if options.get("duplicate"):
        seats[2]["id"] = seats[0]["id"]
    return dict(people=seats, highest="president",
                relations=[dict(source="cfo", target="president", relation="汇报", note="参会关系假设")])


def minutes(data, options):
    by_topic = {}
    for i, turn in enumerate(data["turns"], 1):
        by_topic.setdefault(turn["prompt"]["topic"], []).append(i)
    views = [dict(id=p["id"], opinion="合成评议", talk="核实责任范围", turns=[1])
             for p in data["board"]["people"]]
    reviews = [dict(topic=key, recommendation="先核查确认时间", nextStep="核对两厂分摊口径",
                    edit="补充试行边界", evidence=quote(key), turns=nums)
               for key, nums in by_topic.items()]
    if options.get("wrong_source"):
        reviews[0]["evidence"] = quote("system")
    if options.get("wrong_turn"):
        reviews[0]["turns"] = [99]
    if options.get("wrong_topic"):
        reviews[0]["turns"] = [len(data["turns"])]
    if options.get("missing_view"):
        views.pop()
    return dict(headline="离线合同测试", memo="只供测试", risk="仍需专业意见",
                viewpoints=views, reviews=reviews)


def council(data, options):
    """Build just the provider contract. The app computes trust and the final mode."""
    people = data["board"]["people"]
    answer = data["answer"]
    topic = data.get("manual") or (data["prompt"] or {}).get("topic") or "scope"
    next_topic = "system" if options.get("handoff") else topic
    speaker = "cfo" if next_topic == "scope" else "cto"
    cite = quote(next_topic)
    question = dict(speaker=speaker, topic=next_topic, refs=[cite["p"]], basis=[cite],
                    text="两厂分别确认后，中心可以接到哪一步？" if next_topic == "scope"
                    else "保留原记账通路，还需要另建作业台吗？",
                    hint="合成提示", reason="核实责任与投资边界", phase="discussion")
    positions = [dict(id=p["id"], support=p["support"] if answer else 2,
                      reason="核对原页", issue="ready" if answer else "unassessed",
                      answerQuote="", signal="unchanged") for p in people]
    sponsor = next(p for p in positions if p["id"] == "cfo")
    if "basis" in options:
        sponsor.update(signal="grounded", answerQuote=options["basis"])
    if options.get("reserve"):
        sponsor["issue"] = "reserved"
    if options.get("missed"):
        sponsor.update(issue="reserved", signal="unanswered", answerQuote=answer)

    target = "R_" + next_topic
    concerns = []
    if not any(x["key"] == target for x in data["meeting"].get("concerns", [])):
        concerns.append(dict(key=target, owner=speaker, topic=next_topic,
                             title="分摊责任" if next_topic == "scope" else "重复建设",
                             source=quote(next_topic)))
    updates = []
    judgment = None
    if answer:
        judgment = dict(kind="proposal", reading="仅拟验证", evidence=[quote(topic)],
                        action="先对照两厂样本", boundary="不移交业务确认权",
                        level="pilot", resolves=[])
        if options.get("conflict"):
            judgment.update(kind="conflict", level="hold")
        if options.get("withdraw"):
            judgment.update(kind="correction", resolves=[1])
        if options.get("unrelated"):
            judgment["evidence"][0]["p"] = 1
        if options.get("no_boundary"):
            judgment["boundary"] = ""
        if options.get("update"):
            updates.append(dict(key="R_" + topic, state=options["update"],
                                quote=options.get("update_quote", answer), why="核对已说出的边界"))
    if options.get("badquote"):
        cite["quote"] = "与本页相反的虚构判断"
    if options.get("badpage"):
        question["refs"] = [180]
    if options.get("missing"):
        positions.pop()
    if options.get("wrong_concern"):
        concerns[0]["owner"] = "absent"
    if options.get("fabricated_source"):
        concerns[0]["source"]["p"] = 10
    if options.get("no_concern"):
        concerns.clear()
    choice = options.get("choice", "continue")
    chair = dict(choice=choice, target=target, rationale="按待核条件决定",
                 statement="暂缓，先补证。" if choice == "defer" else "先做限定验证。")
    return dict(next=question, positions=positions, reactions=[], judgment=judgment,
                newConcerns=concerns, updates=updates, chair=chair, summary="合成会谈")


def fixture(kind, data, options):
    if kind == "probe":
        return {"status": "ok"}
    if kind == "agenda":
        topics = {x["id"]: x for x in app.example()["topics"]}
        return {"topics": [topics[k] for k in schema.IDS]}
    if kind == "stakeholders":
        return proposed_seats(options)
    if kind == "review":
        return minutes(data, options)
    return council(data, options)


def operation(data):
    if "check" in data:
        return "probe"
    if "board" not in data:
        return "stakeholders" if "discussion" in data else "agenda"
    if "reviewTurnIds" in data:
        return "review"
    return "turn" if data["answer"] else "opening"


class DispatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.demo = app.example()

    def setUp(self):
        stack = contextlib.ExitStack()
        stack.enter_context(patch.object(app.api.state, "fixture", True, create=True))
        self.addCleanup(stack.close)
        self.calls, self.traces, self.routes = [], [], []
        self.opts = {}
        self.manual = ""
        self.keys = {m["credential"]: secrets.token_hex(20) for m in (MODEL, ALT)}
        settings = dict(self.keys, CONTRA_TEST_BASE_URL=COMPAT)
        stack.enter_context(patch.object(access, "_registry", {}))
        stack.enter_context(patch.object(provider, "env", return_value=settings))
        fake = SimpleNamespace(**vars(httpx))
        fake.AsyncClient = partial(httpx.AsyncClient, transport=httpx.MockTransport(self.transport),
                                   trust_env=False)
        stack.enter_context(patch.object(provider, "httpx", fake))
        stack.enter_context(patch.object(socket.socket, "connect", side_effect=AssertionError("No sockets")))
        self.client = stack.enter_context(TestClient(app.app, base_url=ORIGIN))
        self.ctx = dict(board=make_board(), topics=self.demo["topics"], goal="虚构议事",
                        pages=self.demo["pages"], turns=[], engine=MODEL,
                        sessionId=secrets.token_hex(16), permissions=False, releaseToken="",
                        pinned="", deckSeal=self.demo["deckSeal"])

    def safe(self, text):
        self.assertFalse(any(v in text for v in self.keys.values()), "Credential leaked")

    def transport(self, request):
        is_openai = request.url.host == "api.openai.com"
        target = MODEL if is_openai else ALT
        self.assertTrue(request.headers["Authorization"] == "Bearer " + self.keys[target["credential"]])
        if request.method == "GET":
            self.assertEqual(str(request.url), target["base"] + "/models")
            self.assertFalse(request.content)
            self.calls.append("catalog")
            return httpx.Response(200, json={"data": [{"id": TITLE}, {"id": TITLE}]})
        self.assertEqual(request.method, "POST")
        self.safe(request.content.decode())
        envelope = json.loads(request.content)
        if is_openai:
            self.assertEqual(str(request.url), provider.OPENAI + "/responses")
            self.assertFalse(envelope["store"])
            fmt = envelope["text"]["format"]
            self.assertTrue(fmt["strict"])
            data = json.loads(envelope["input"])
            self.assertEqual(fmt["name"], "contra_" + operation(data))
        else:
            self.assertEqual(str(request.url), COMPAT + "/chat/completions")
            data = json.loads(envelope["messages"][-1]["content"])
            self.assertEqual(envelope["response_format"]["type"], "json_object")
        kind = operation(data)
        self.assertFalse(any(k in json.dumps(data) for k in (
            "deckSeal", "base64,", "draft", "releaseToken", "sessionId", "permissions",
            "credential", "api.openai.com", "example.invalid")))
        if kind == "probe":
            self.assertEqual(set(data), {"check"})
        if kind == "stakeholders":
            expected = {"pages", "goal", "topics", "discussion"}
            if getattr(self, "expected_purpose", ""):
                self.assertEqual(data["purpose"], self.expected_purpose)
                expected.add("purpose")
            self.assertEqual(set(data), expected)
        self.calls.append(kind)
        self.traces.append(data)
        self.routes.append(target["provider"])
        if self.opts.get("error"):
            return httpx.Response(429, json={"error": {"detail": self.keys[target["credential"]]}})
        made = fixture(kind, data, self.opts)
        raw = "invalid" if self.opts.get("invalid") else json.dumps(made, ensure_ascii=False)
        actual = self.opts.get("actual", SNAP if is_openai else OTHER)
        if is_openai:
            output = [{"type": "message", "content": [{"type": "output_text", "text": raw}]}]
            result = dict(model=actual, status="completed", output=output)
        else:
            result = dict(model=actual, choices=[{"finish_reason": "stop", "message": {"content": raw}}])
        return httpx.Response(200, json=result)

    def post(self, operation, values, code=200):
        r = self.client.post("/v6-api/" + operation, headers={"X-Contra": "6"}, json=values)
        self.safe(r.text)
        self.assertEqual(r.status_code, code, operation)
        return r.json()

    def grant(self, model=None, enabled=True):
        if model is not None:
            self.ctx.update(engine=model, pinned="")
        packet = {k: self.ctx[k] for k in ("engine", "sessionId", "pages", "deckSeal", "releaseToken")}
        n = len(self.calls)
        result = self.post("permission", dict(packet, permissions=enabled))
        self.assertEqual(len(self.calls), n)
        self.assertEqual(result["enabled"], enabled)
        self.ctx.update(permissions=enabled, releaseToken=result.get("token", ""))

    def move(self, answer="", manual="", code=200):
        ctx = self.ctx
        result = self.post("respond", dict(ctx, answer=answer, manual=manual), code)
        if code != 200:
            return result
        if answer:
            ctx["turns"].append(dict(prompt=ctx["prompt"], answer=answer, result=result,
                                     manual=bool(self.manual)))
        self.manual = manual
        actual = SNAP if ctx["engine"] == MODEL else OTHER
        self.assertEqual(result["engine"]["actual"], actual)
        self.assertTrue(result["engine"]["live"])
        ctx.update(prompt=result["next"], pinned=actual)
        return result

    def exercise(self, model):
        self.assertEqual(self.post("models", model)["models"], [TITLE])
        probe = self.post("probe", model)
        self.assertEqual(probe["actual"], SNAP if model == MODEL else OTHER)
        self.grant(model)
        r = self.post("agenda", self.ctx)
        self.ctx.update(topics=r["topics"], pinned=r["engine"]["actual"])
        opening = self.move()
        self.assertEqual([p["support"] for p in opening["positions"]], [0, 2, -1])
        self.assertEqual(opening["next"]["track"]["target"], "R_scope")
        self.opts = {"reserve": True}
        self.assertEqual(self.move("建议试核，暂不交账")["decision"]["code"], "verify")
        self.opts = {"update": "bounded"}
        self.assertEqual(self.move("先验证再决定")["decision"]["code"], "local")
        self.opts.clear()
        self.move(manual="system")
        self.assertEqual(self.traces[-1]["manual"], "system")
        self.assertEqual(self.ctx["prompt"]["track"]["target"], "R_system")
        self.opts = {"update": "answered", "choice": "limited"}
        final = self.move("只验证原有记账通路")
        self.assertEqual(final["next"]["track"]["mode"], "limited")
        review = self.post("minutes", self.ctx)
        self.assertEqual(len(review["analysis"]["reviews"]), 2)
        self.assertEqual(self.traces[-1]["turns"][2]["number"], 3)
        self.assertEqual(self.calls, ["catalog", "probe", "agenda", "opening", "turn", "turn",
                                      "opening", "turn", "review"])

    def test_responses(self):
        self.exercise(MODEL)

    def test_compatible(self):
        self.exercise(ALT)

    def test_rejections_do_not_commit_retry_or_fallback(self):
        self.grant()
        self.move()
        for option in ("error", "invalid", "missing", "badquote", "badpage", "unrelated",
                       "no_boundary", "actual"):
            with self.subTest(option=option):
                self.opts = {option: OTHER if option == "actual" else True}
                n = len(self.calls)
                self.move("这次不应写入", code=409 if option == "actual" else 502)
                self.assertEqual(len(self.calls), n + 1)
                self.assertEqual(self.routes[-1], "openai")
                self.assertFalse(self.ctx["turns"])

    def test_concern_evidence_and_owner_required(self):
        self.grant()
        for opt in ("no_concern", "wrong_concern", "fabricated_source"):
            self.opts = {opt: True}
            self.move(code=502)

    def test_material_session_and_destination_scope(self):
        for op in ("agenda", "stakeholders", "respond", "minutes"):
            self.post(op, dict(self.ctx, permissions=True), 403)
        self.grant()
        original = deepcopy(self.ctx)
        changes = [dict(deckSeal=""), dict(permissions=False), dict(sessionId="other"),
                   dict(engine=ALT), dict(engine=dict(MODEL, model="other")),
                   dict(releaseToken="not-issued"),
                   dict(pages=[dict(self.ctx["pages"][0], text="不同的材料")] + self.ctx["pages"][1:])]
        for change in changes:
            self.post("respond", dict(self.ctx, **change), 403)
        self.grant(ALT)
        self.post("respond", original, 403)
        other = deepcopy(self.ctx)
        self.grant(enabled=False)
        self.post("respond", other, 403)
        self.assertFalse(self.calls)

    def test_support_does_not_supply_missing_authority(self):
        for seat in self.ctx["board"]["people"]:
            seat["powers"]["scope"] = "advise"
            seat["support"] = 2
        self.grant()
        self.move()
        self.opts = dict(choice="limited", update="answered")
        result = self.move("建议先行核对确认时间")
        self.assertEqual(result["decision"]["code"], "escalate")
        self.assertEqual(result["next"]["track"]["mode"], "continue")

    def test_conflict_needs_explicit_correction(self):
        self.grant()
        self.move()
        close = dict(update="answered", choice="limited")
        self.opts = dict(close, conflict=True)
        failed = self.move("变更金额无需预算负责人重新确认")
        self.assertEqual(failed["decision"]["code"], "hold")
        self.assertEqual(failed["next"]["track"]["mode"], "continue")
        self.assertEqual(failed["positions"][1]["trust"], -1)
        self.opts = close
        same = self.move("我同意")
        self.assertEqual(same["decision"]["code"], "hold")
        self.assertTrue(same["next"]["track"]["blockers"])
        self.opts = dict(close, withdraw=True)
        fixed = self.move("撤回第一轮，金额改变后由受影响的预算负责人重新确认")
        self.assertEqual(fixed["decision"]["code"], "local")
        self.assertEqual(fixed["positions"][1]["trust"], 0)
        self.assertEqual(policy.outstanding(self.ctx["turns"]), {})
        self.assertEqual(fixed["next"]["track"]["mode"], "limited")
        self.move("我再撤回一次", code=502)

    def test_speaker_cannot_supply_an_unspoken_concession(self):
        self.grant()
        self.move()
        self.opts = {"basis": "已经授权交账"}
        self.move("建议不采购", code=502)
        self.opts = {"basis": ""}
        r = self.move("建议不采购")
        self.assertEqual((r["positions"][1]["trust"], r["positions"][1]["issue"],
                          r["decision"]["code"]), (0, "open", "verify"))
        self.opts = {"basis": "验证核算范围"}
        for answer in ("先验证核算范围，账务留属地", "还是验证核算范围，原账不动"):
            self.assertEqual(self.move(answer)["positions"][1]["trust"], 1)

    def test_stakeholder_proposal(self):
        for model in (MODEL, ALT):
            self.opts = {}
            self.grant(model)
            proposal = self.post("stakeholders", self.ctx)
            self.assertEqual(proposal["board"]["relations"][0]["from"], "cfo")
            self.assertEqual(proposal["board"]["people"][0]["powers"]["scope"], "approve")
            self.assertEqual(proposal["grounds"][0]["evidence"], quote("scope"))
            for opt in ("badquote", "duplicate"):
                self.opts = {opt: True}
                self.post("stakeholders", self.ctx, 502)

    def test_automatic_handoff_and_report_grounding(self):
        self.grant()
        self.move()
        self.opts = dict(handoff=True, update="bounded", choice="limited")
        followup = self.move("业务确认仍在两厂")
        self.assertEqual(followup["next"]["speaker"], "cto")
        self.assertEqual(followup["next"]["track"]["mode"], "continue")
        self.assertEqual(followup["next"]["track"]["target"], "R_system")
        self.opts = dict(update="bounded", choice="limited")
        self.move("只改费控派单，作业台另报")
        self.assertEqual(self.ctx["prompt"]["track"]["mode"], "limited")
        self.assertTrue(all(not t["manual"] for t in self.ctx["turns"]))
        for opt in ("wrong_source", "wrong_turn", "wrong_topic", "missing_view"):
            self.opts = {opt: True}
            self.post("minutes", self.ctx, 502)

    def test_forged_update_and_repeat_stall(self):
        self.grant()
        self.move()
        self.opts = dict(update="bounded", choice="limited", update_quote="保留两厂确认权")
        result = self.move("另行讨论")
        self.assertEqual(result["next"]["track"]["mode"], "continue")
        self.assertEqual(result["next"]["track"]["concerns"][0]["state"], "open")
        self.opts = dict(update="stalled", missed=True, choice="defer")
        result = self.move("暂时给不出任何验证安排")
        self.assertEqual(result["next"]["track"]["mode"], "defer")
        self.assertEqual(result["next"]["speaker"], "president")
        self.assertTrue(result["next"]["track"]["blockers"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
