"""Isolated 6.4 seat contracts, using the public BX-0726 slides.

All responses come from local HTTPX MockTransport. No provider credentials,
saved traces or external sockets are used. These cases check transport and
application behavior, not the commercial quality of the scripted answers.
"""
import contextlib
from copy import deepcopy
from functools import partial
import json
from pathlib import Path
import secrets
import socket
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v6 import access, app, expense, provider, schema

HOST = "https://trial.invalid/v1"
PRIMARY = dict(provider="openai", credential="OPENAI_API_KEY",
               model="meeting-test", base=provider.OPENAI)
SECONDARY = dict(provider="compatible", credential="CONTRA_TRIAL_API_KEY",
                 model="meeting-test", base=HOST)
SEATS = ("president", "cfo", "cto", "service")
ORIGINAL = (0, 2, -1, 0)
RATES = {"president": ("approve", 3), "cfo": ("consent", 3),
         "cto": ("advise", 2), "service": ("advise", 2)}
SAY = "先做两周对照，两厂保留确认权，暂不采购。"
FOLLOW = "两厂留工和借出组积压也要算进投入。"


def board():
    people = []
    for sid, title, support in zip(SEATS, ("总裁", "财务负责人", "系统负责人", "售后负责人"), ORIGINAL):
        power, weight = RATES[sid]
        people.append(dict(id=sid, name=title, title=title, support=support,
                           interests="售后员工用时", concerns="减少两厂等待",
                           focus=["scope", "value"],
                           background="本席专业经历" + sid,
                           powers={k: power for k in schema.IDS},
                           influence={k: weight for k in schema.IDS}))
    return dict(people=people, highest="president", relations=[])


def wire(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class IndependentSeats(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.deck = app.example()
        assert cls.deck["synthetic"] and len(cls.deck["pages"]) == 16

    def setUp(self):
        scope = contextlib.ExitStack()
        scope.enter_context(patch.object(app.api.state, "fixture", True, create=True))
        self.addCleanup(scope.close)
        self.keys = {m["credential"]: secrets.token_hex(20) for m in (PRIMARY, SECONDARY)}
        scope.enter_context(patch.object(provider, "env",
                                         return_value=dict(self.keys, CONTRA_TRIAL_BASE_URL=HOST)))
        scope.enter_context(patch.object(access, "_registry", {}))
        private_httpx = SimpleNamespace(**vars(httpx))
        private_httpx.AsyncClient = partial(httpx.AsyncClient, trust_env=False,
                                            transport=httpx.MockTransport(self.dispatch))
        scope.enter_context(patch.object(provider, "httpx", private_httpx))
        scope.enter_context(patch.object(socket.socket, "connect", side_effect=AssertionError("No network")))
        self.client = scope.enter_context(TestClient(app.app, base_url="https://meeting.invalid"))
        self.traces = []
        self.opts = {}
        self.ctx = dict(board=board(), topics=deepcopy(self.deck["topics"]), goal=expense.GOAL,
                        pages=deepcopy(self.deck["pages"]), turns=[], engine=dict(PRIMARY),
                        sessionId=secrets.token_hex(12), deckSeal=self.deck["deckSeal"],
                        seatModels={"cto": dict(SECONDARY)}, purpose="planning", memory={},
                        permissions=False, releaseToken="", pinned="")

    def dispatch(self, req):
        self.traces.append({})
        change = self.traces[-1]
        hosted = req.url.host == "api.openai.com"
        route = PRIMARY if hosted else SECONDARY
        self.assertEqual(str(req.url), route["base"] + ("/responses" if hosted else "/chat/completions"))
        self.assertTrue(req.headers["authorization"] == "Bearer " + self.keys[route["credential"]])
        envelope = json.loads(req.content)
        self.assertFalse(any(k in wire(envelope) for k in self.keys.values()))
        if hosted:
            self.assertFalse(envelope["store"])
            self.assertTrue(envelope["text"]["format"]["strict"])
            data = json.loads(envelope["input"])
        else:
            self.assertEqual(envelope["response_format"]["type"], "json_object")
            data = json.loads(envelope["messages"][-1]["content"])
        change.update(data=data, model=envelope["model"], provider=route["provider"])
        for field in ("permissions", "releaseToken", "sessionId", "credential", "deckSeal", "seatModels"):
            self.assertNotIn('"' + field + '":', wire(data))
        value = self.generate(change)
        if self.opts.get("fail") == change.get("seat"):
            return httpx.Response(429, json={"error": "simulated rejection"})
        raw = wire(value)
        actual = envelope["model"]
        if self.opts.get("snapshot"):
            actual += "-" + self.opts["snapshot"]
        if self.opts.get("mismatch") == change.get("seat"):
            actual = "unrequested-model"
        result = dict(model=actual, usage=dict(input_tokens=50, output_tokens=15))
        if hosted:
            msg = dict(type="message", content=[dict(type="output_text", text=raw)])
            result.update(status="completed", output=[msg])
        else:
            result.update(choices=[dict(finish_reason="stop", message=dict(content=raw))])
        return httpx.Response(200, json=result)

    def request(self, action="respond", ctx=None, expected=200):
        r = self.client.post("/v6-api/" + action, json=ctx if ctx is not None else self.ctx,
                             headers={"X-Contra": "6"})
        self.assertFalse(any(k in r.text for k in self.keys.values()))
        self.assertIn(r.status_code, expected if isinstance(expected, tuple) else (expected,),
                      "%s HTTP %d %s" % (action, r.status_code, r.json().get("detail", "")))
        return r.json()

    def authorize(self, on=True):
        body = {k: self.ctx[k] for k in ("sessionId", "engine", "deckSeal", "pages", "seatModels",
                                         "releaseToken")}
        n = len(self.traces)
        out = self.request("permission", dict(body, permissions=on))
        self.assertEqual(len(self.traces), n)
        self.assertEqual(out["enabled"], on)
        self.ctx.update(permissions=on, releaseToken=out.get("token", ""))

    def speak(self, text=""):
        context = dict(self.ctx, answer=text)
        result = self.request(ctx=context)
        if text:
            self.ctx["turns"].append(dict(prompt=self.ctx["prompt"], result=result, answer=text,
                                          manual=False))
        self.ctx.update(memory=result["memory"], prompt=result["next"])
        return result

    def blocked(self, ctx):
        original = len(self.traces)
        self.request(ctx=ctx, expected=(400, 403, 409, 422))
        self.assertEqual(len(self.traces), original)

    def test_whole_route_table_requires_a_fresh_grant(self):
        self.blocked(self.ctx)
        self.authorize()
        alt = dict(SECONDARY, model="another-model")
        for key, value in [
            ("seatModels", {}), ("seatModels", {"president": SECONDARY}),
            ("seatModels", {"cto": alt}), ("seatModels", {"cto": PRIMARY}),
            ("seatModels", {"cto": SECONDARY, "cfo": PRIMARY}),
            ("engine", SECONDARY), ("deckSeal", "other"), ("sessionId", "other"),
            ("permissions", False), ("releaseToken", "")]:
            with self.subTest(field=key):
                self.blocked(dict(self.ctx, **{key: value}))
        changed = deepcopy(self.ctx)
        changed["pages"][1]["text"] += "变更"
        self.blocked(changed)
        prior = deepcopy(self.ctx)
        self.authorize(False)
        self.blocked(prior)
        self.authorize()
        self.blocked(prior)
        with patch.object(access, "monotonic", return_value=float("inf")):
            self.blocked(self.ctx)

    def test_queued_opening_rechecks_grant(self):
        self.authorize()
        revoke = access.Permission.model_validate(dict(self.ctx, permissions=False))

        class RevokeOnEntry:
            async def __aenter__(self):
                access.change(revoke)

            async def __aexit__(self, *args):
                return None

        with patch.object(app, "gate", RevokeOnEntry()):
            self.blocked(self.ctx)

    def test_invalid_last_route_fails_before_first_egress(self):
        for config in (dict(SECONDARY, credential=PRIMARY["credential"]),
                       dict(SECONDARY, base="https://unknown.invalid/v1"),
                       dict(PRIMARY, model="")):
            with self.subTest(provider=config["provider"]):
                self.ctx.update(seatModels={"service": config})
                grant = self.request("permission", dict(self.ctx, permissions=True),
                                     (200, 400, 403, 409, 422))
                if grant.get("enabled"):
                    self.ctx.update(permissions=True, releaseToken=grant["token"])
                    self.blocked(self.ctx)
                self.assertFalse(self.traces)

    def test_unknown_seat_cannot_route_any_requests(self):
        self.ctx["seatModels"] = {"absent": SECONDARY}
        self.authorize()
        self.blocked(self.ctx)

    @staticmethod
    def reading(sid):
        table = {
            "president": ("value", 14, "每月最多释放 64 小时", "工时省下来但不减编，首年值得做吗？"),
            "cfo": ("scope", 4, "受影响的预算负责人重新确认", "两厂还要分别确认，哪段工作值得先收进中心？"),
            "cto": ("system", 11, "若源系统不给回执", "既有费控能改，另建作业台的理由是什么？"),
            "service": ("mandate", 7, "员工端总等待持续计时", "中心初审快了，工程师真能早拿到钱吗？"),
        }
        topic, num, excerpt, question = table[sid]
        return dict(thesis="内读_" + sid, topic=topic, concern="核实" + question,
                    importance="blocking" if sid == "cfo" else "watch",
                    criterion="席位标准_" + sid, question=question, links=[
                        {"p": num, "quote": excerpt},
                        {"p": 16, "quote": "专业签认、独立备岗、授权和必要集成齐备"},
                    ])

    def test_local_never_routes_a_seat_remotely(self):
        local = dict(self.ctx, engine=dict(provider="demo"), seatModels={})
        body = self.request(ctx=local)
        self.assertFalse(body["engine"]["live"])
        self.blocked(dict(local, seatModels={"cfo": SECONDARY}))
        self.assertFalse(self.traces)

    def test_no_legacy_downgrade(self):
        self.authorize()
        self.blocked(dict(self.ctx, purpose=""))
        self.blocked(dict(self.ctx, purpose="unsupported"))
        self.blocked(dict(self.ctx, purpose="design", seatModels={}))

    def test_read_each_seat_literally_once(self):
        for stage in ("planning", "design"):
            with self.subTest(stage=stage):
                self.ctx.update(purpose=stage, prompt=None, memory={}, sessionId=secrets.token_hex(12))
                self.authorize()
                self.traces.clear()
                out = self.speak()
                self.assertEqual(set(out["memory"]), set(SEATS))
                reads = [c for c in out["calls"] if c["kind"] == "read"]
                self.assertCountEqual([c["seat"] for c in reads], SEATS)
                self.assertCountEqual([c["seat"] for c in self.traces], SEATS)
                for sent in self.traces:
                    sid = sent["seat"]
                    m = self.ctx["seatModels"].get(sid, self.ctx["engine"])
                    actual = out["memory"][sid]["origin"]
                    self.assertEqual(sent["provider"], m["provider"])
                    self.assertEqual(sent["model"], m["model"])
                    self.assertEqual((actual["provider"], actual["actual"]), (m["provider"], m["model"]))
                    payload = sent["data"]
                    text = wire(payload)
                    self.assertIn(self.ctx["goal"], text)
                    self.assertIn(stage, text)
                    for page in self.ctx["pages"]:
                        self.assertIn(wire(page["text"])[1:-1], text)
                    self.assertFalse(any("内读_" + other in text for other in SEATS))
                for c in reads:
                    self.assertEqual(c["pages"], list(range(1, 17)))
                    self.assertEqual(c["engine"]["tokens"]["input"], 50)
                self.assertEqual([s["support"] for s in out["positions"]], list(ORIGINAL))
                q = out["next"]
                self.assertIn(q["speaker"], SEATS)
                self.assertTrue(q["basis"])
                for link in q["basis"]:
                    self.assertIn(link["quote"], self.ctx["pages"][link["p"] - 1]["text"])

    def test_failed_seat_rejects_opening_as_a_whole(self):
        for case in ("fail", "mismatch", "bad_page"):
            with self.subTest(case=case):
                self.traces.clear()
                self.opts = {case: "cto"}
                self.authorize()
                out = self.request(expected=(409, 502, 503))
                self.assertFalse({"positions", "next", "memory"}.intersection(out))
                self.assertEqual(sum(row.get("seat") == "cto" for row in self.traces), 1)
                self.assertFalse(any(row.get("seat") == "cto" and row.get("provider") == "openai"
                                     for row in self.traces))

    def test_memories_are_not_interchangeable(self):
        self.authorize()
        self.speak()
        swapped = deepcopy(self.ctx)
        left, right = swapped["memory"]["cfo"], swapped["memory"]["cto"]
        swapped["memory"].update(cfo=right, cto=left)
        self.blocked(dict(swapped, answer=SAY))
        self.blocked(dict(self.ctx, purpose="", answer=SAY))

    def test_historical_notes_cannot_hide_explicit_page(self):
        from v6.agents import evidence_for
        ctx = dict(self.ctx, prompt={"refs": [4, 5, 6], "topic": "scope", "text": "限制哪些范围？"},
                   manual="", notes=[{"p": n} for n in (8, 9, 11)],
                   answer="请核对第 16 页试点决议，正式试运行另审。")
        brief = dict(topic="scope", links=[{"p": n} for n in (7, 10, 14)])
        selected = {p["p"] for p in evidence_for(ctx, brief)}
        self.assertTrue({4, 5, 6, 16} <= selected)
        self.assertLess(len(selected), len(ctx["pages"]))

    def test_each_judges_own_evidence_and_hears_shared_dialogue(self):
        self.authorize()
        opening = self.speak()
        first_q = opening["next"]["text"]
        self.traces.clear()
        after = self.speak(SAY)
        active = {c["seat"] for c in after["calls"]}
        self.assertIn(opening["next"]["speaker"], active)
        self.assertIn("president", active)
        self.assertIn("cfo", active)
        self.assertLess(len(active), len(SEATS))
        self.assertEqual(len(active), len(self.traces))
        for sent in self.traces:
            sid = sent["seat"]
            self.assertEqual(sent["data"]["prompt"]["text"], first_q)
            self.assertEqual(sent["data"]["answer"], SAY)
            self.assertLess(len(sent["data"]["pages"]), len(self.ctx["pages"]))
            self.assertEqual(sent["data"]["memory"]["brief"]["thesis"], "内读_" + sid)
            for other in set(SEATS) - {sid}:
                self.assertNotIn("内读_" + other, wire(sent))
                self.assertNotIn("席位标准_" + other, wire(sent))
                self.assertNotIn("本席专业经历" + other, wire(sent))
        previous = {p["id"]: p for p in opening["positions"]}
        for pos in after["positions"]:
            if pos["id"] not in active:
                for key in ("trust", "support"):
                    self.assertEqual(pos[key], previous[pos["id"]][key])
            if pos["id"] == "president":
                self.assertEqual(pos["support"], 1)
                self.assertIn(pos["answerQuote"], SAY)
        self.traces.clear()
        self.speak(FOLLOW)
        self.assertTrue(self.traces)
        for trace in self.traces:
            other_ids = set(SEATS) - {trace["seat"]}
            history = trace["data"]["history"]
            self.assertEqual((history[0]["text"], history[0]["answer"]), (first_q, SAY))
            if trace["seat"] in active:
                self.assertEqual(trace["data"]["memory"]["thought"], "私有判断_" + trace["seat"])
            for other in other_ids:
                self.assertNotIn("私有判断_" + other, wire(trace))
                self.assertNotIn("席位标准_" + other, wire(trace))

    def test_design_follows_a_named_example_to_its_origin(self):
        from v6.agents import case_origins
        pages = {n: dict(p=n, text="AB-10 汇报材料") for n in range(1, 20)}
        pages[4]["text"] += " 交易编号 QV-8319，原交易及两种处理情景"
        pages[16]["text"] += " QV-8319 在例外分支中的审核"
        self.assertEqual(case_origins(pages, "AB-10 里的 qv-8319"), [4])
        self.assertFalse(case_origins(pages, "所有页面都有的 AB-10"))

    def test_unchanged_wording_does_not_buy_vote(self):
        self.authorize()
        self.speak()
        self.opts["no_basis"] = "president"
        result = self.request(ctx=dict(self.ctx, answer="同意。"), expected=(200, 502))
        if "positions" in result:
            president = next(x for x in result["positions"] if x["id"] == "president")
            self.assertEqual((president["support"], president["trust"]), (0, 0))

    def test_handoff_is_scoped_atomic_and_same_id_across_services(self):
        self.authorize()
        self.speak()
        self.traces.clear()
        self.ctx["seatModels"]["president"] = dict(SECONDARY)
        self.blocked(dict(self.ctx, answer=SAY))
        self.authorize()
        self.opts = {"fail": "president"}
        before = deepcopy(self.ctx)
        failed = self.request(ctx=dict(self.ctx, answer=SAY), expected=(502, 503))
        self.assertNotIn("memory", failed)
        self.assertNotIn("next", failed)
        president_calls = [t for t in self.traces if t["seat"] == "president"]
        self.assertEqual([c["provider"] for c in president_calls], ["compatible"])
        self.assertEqual(self.ctx, before)
        self.traces.clear()
        self.opts.clear()
        result = self.speak(SAY)
        self.assertTrue(all(c["kind"] == "reply" for c in result["calls"]))
        self.assertEqual(result["memory"]["president"]["origin"]["provider"], "openai")
        self.assertEqual(result["memory"]["president"]["last"]["provider"], "compatible")
        self.assertEqual(sum(c["seat"] == "president" for c in self.traces), 1)

    def test_rights_comparison_changes_only_decision(self):
        self.authorize()
        self.speak()
        self.opts["reserve"] = "cfo"
        result = self.speak(SAY)
        self.assertEqual(result["decision"]["code"], "verify")
        self.assertNotEqual(result["next"]["track"]["mode"], "limited")
        self.traces.clear()
        alt = deepcopy(self.ctx["board"])
        topic = self.ctx["turns"][0]["prompt"]["topic"]
        alt["people"][1]["powers"][topic] = "advise"
        for mode, expected in (("approve", "local"), ("advise", "escalate")):
            alt["people"][0]["powers"][topic] = mode
            comparison = self.request("compare", dict(ctx=self.ctx, board=alt))[topic]
            self.assertEqual(comparison["before"], result["decision"])
            self.assertEqual(comparison["after"]["code"], expected)
        self.assertFalse(self.traces)

    def test_invalid_cache_identity_cannot_reuse_readout(self):
        self.authorize()
        self.speak()
        self.traces.clear()
        for key, item in [("purpose", "design"), ("goal", "只审投资")]:
            with self.subTest(field=key):
                self.request(ctx=dict(self.ctx, **{key: item}, answer=SAY), expected=(409, 422, 502))
                self.assertFalse(self.traces)
        changed = deepcopy(self.ctx)
        changed["board"]["people"][1]["concerns"] = "改为只关注采购"
        self.request(ctx=dict(changed, answer=SAY), expected=(409, 422, 502))
        self.assertFalse(self.traces)
        self.ctx["pages"][0]["text"] += "输入已更换"
        self.authorize()
        self.request(ctx=dict(self.ctx, answer=SAY), expected=(409, 422, 502))
        self.assertFalse(self.traces)

    def test_hidden_source_not_readable(self):
        self.ctx["pages"][0].update(text="", title="未展示的标题", kind="hidden")
        self.authorize()
        out = self.speak()
        self.assertEqual(len(self.traces), 4)
        for e in self.traces:
            self.assertEqual([q["p"] for q in e["data"]["pages"]], list(range(2, 17)))
            self.assertNotIn("未展示的标题", wire(e))
        for c in out["calls"]:
            self.assertNotIn(1, c["pages"])

    def test_no_double_credit_for_the_same_moving_argument(self):
        self.authorize()
        self.speak()
        initial = self.speak(SAY)
        self.opts["old_quote"] = True
        again = self.speak(SAY + "以上是我刚才讲过的。")
        for result in (initial, again):
            sponsor = next(x for x in result["positions"] if x["id"] == "president")
            self.assertEqual(sponsor["support"], 1)
            self.assertEqual(len(result["memory"]["president"]["moves"]), 1)

    def test_false_advisor_quote_rejected(self):
        self.authorize()
        self.speak()
        self.opts["old_quote"] = True
        failed = self.request(ctx=dict(self.ctx, answer=FOLLOW), expected=502)
        self.assertNotIn("memory", failed)
        self.assertNotIn("next", failed)

    def test_early_exit_preserves_silent_seat_and_private_thoughts(self):
        self.authorize()
        self.speak()
        out = self.speak(SAY)
        called = {c["seat"] for c in out["calls"]}
        self.assertTrue(set(SEATS) - called)
        self.traces.clear()
        minutes = self.request("minutes")["analysis"]
        self.assertEqual(len(self.traces), 1)
        payload = self.traces[0]["data"]
        self.assertEqual(payload["purpose"], "planning")
        self.assertEqual(payload["turns"][0]["answer"], SAY)
        self.assertNotIn("pages", payload)
        for label in ("席位标准_", "私有判断_", "内读_", "本席专业经历"):
            self.assertNotIn(label, wire(payload))
        self.assertEqual({c["id"] for c in minutes["viewpoints"]}, set(SEATS))
        for v in minutes["viewpoints"]:
            if v["id"] not in called:
                self.assertFalse(v["turns"], "Do not invent statements for silent participants.")
            else:
                self.assertEqual(v["turns"], [1])
                self.assertIn("私有判断_" + v["id"], v["opinion"])

    def test_only_the_responsible_approver_can_close(self):
        for approval in ("approve", "advise"):
            with self.subTest(president=approval):
                self.ctx.update(memory={}, prompt=None, turns=[], board=board())
                if approval == "advise":
                    self.ctx["board"]["people"][0]["powers"]["scope"] = "advise"
                    self.ctx["board"]["people"][2]["powers"]["scope"] = "approve"
                self.opts["close"] = True
                self.authorize()
                self.speak()
                out = self.speak(SAY)
                self.assertEqual(out["decision"]["code"], "local")
                if approval == "approve":
                    self.assertEqual(out["next"]["track"]["mode"], "limited")
                    self.assertEqual(out["next"]["speaker"], "president")
                elif out["next"]["phase"] == "wrap":
                    self.assertEqual(out["next"]["speaker"], "cto")

    def test_verbatim_quotation_can_be_corrected_but_not_erased_without_grounding(self):
        self.authorize()
        self.speak()
        self.opts["correction"] = "wrong"
        first = self.speak("两厂费用归属有变化也不再找预算负责人。")
        self.assertEqual(first["judgment"]["kind"], "conflict")
        self.assertEqual(first["decision"]["code"], "hold")
        self.assertNotEqual(first["next"]["phase"], "wrap")
        correction = "我撤回刚才的话。费用归属或金额改变，受影响的预算负责人重新确认。"
        self.opts["correction"] = "wrong_number"
        self.request(ctx=dict(self.ctx, answer=correction), expected=502)
        self.opts["correction"] = "fixed"
        fixed = self.speak(correction)
        self.assertEqual(fixed["judgment"]["resolves"], [1])
        self.assertNotEqual(fixed["decision"]["code"], "hold")
        self.assertFalse(any("事实冲突未撤回" in row for row in fixed["next"]["track"]["blockers"]))
        before = {p["id"]: p for p in first["positions"]}
        after = {p["id"]: p for p in fixed["positions"]}
        self.assertLess(before["cfo"]["trust"], after["cfo"]["trust"])
        self.assertEqual(after["cfo"]["support"], 2)
        self.assertEqual(len(self.ctx["turns"]), 2)
        self.assertEqual(self.ctx["turns"][0]["result"]["judgment"]["kind"], "conflict")
        for role in set(SEATS) - {c["seat"] for c in fixed["calls"]}:
            self.assertEqual(after[role]["issue"], "outside")
            self.assertEqual(before[role]["support"], after[role]["support"])

    def test_approval_and_consent_need_their_own_quote(self):
        for owner in ("president", "cfo"):
            with self.subTest(owner=owner):
                self.ctx.update(memory={}, prompt=None, turns=[])
                self.opts = {"close": True, "no_basis": owner}
                self.authorize()
                self.speak()
                out = self.speak(SAY)
                pos = next(x for x in out["positions"] if x["id"] == owner)
                self.assertEqual(pos["issue"], "open")
                self.assertEqual(out["decision"]["code"], "verify")
                self.assertNotEqual(out["next"]["track"]["mode"], "limited")

    def test_joint_approval_cannot_overrule_another_approver(self):
        self.ctx["board"]["people"][2]["powers"]["scope"] = "approve"
        self.opts.update(close=True, reserve="cto")
        self.authorize()
        self.speak()
        out = self.speak(SAY)
        self.assertIn("cto", {x["seat"] for x in out["calls"]})
        self.assertEqual(out["decision"]["code"], "verify")
        self.assertNotEqual(out["next"]["track"]["mode"], "limited")

    def test_editor_rejects_stale_or_missing_readouts_before_sending(self):
        self.authorize()
        self.speak()
        self.speak(SAY)
        self.traces.clear()
        altered = deepcopy(self.ctx["board"])
        altered["people"][0]["powers"]["scope"] = "advise"
        for field, new_value in (("purpose", "design"), ("memory", {}), ("board", altered)):
            with self.subTest(field=field):
                changed = dict(self.ctx, **{field: new_value})
                self.request("minutes", changed, expected=(409, 422, 502))
                self.assertFalse(self.traces)

    def test_withdrawal_recalls_affected_seats_without_double_credit(self):
        self.authorize()
        self.speak()
        self.opts["correction"] = "wrong"
        old = self.speak("两厂费用归属变了也不用找预算负责人。")
        affected = {r["id"] for r in old["positions"] if r["trust"] < 0}
        self.assertTrue(affected - {"president", "cfo"})
        self.opts["correction"] = "duplicate"
        fixed = self.speak("撤回之前关于免确认的说法，费用归属改变时仍要由相关预算负责人确认。")
        self.assertEqual(fixed["judgment"]["resolves"], [1])
        consulted = {c["seat"] for c in fixed["calls"]}
        self.assertTrue(affected <= consulted)
        self.assertEqual([t["result"]["judgment"]["kind"] for t in self.ctx["turns"]],
                         ["conflict", "correction"])
        latest = {v["id"]: v for v in self.request("minutes")["analysis"]["viewpoints"]}
        for row in fixed["positions"]:
            sid = row["id"]
            self.assertEqual(row["trust"], 0)
            if sid in affected:
                self.assertEqual(latest[sid]["turns"], [2])
                self.assertIn("已听取更正_" + sid, latest[sid]["opinion"])
            if sid not in consulted:
                self.assertEqual(row["issue"], "outside")
                self.assertEqual(row["signal"], "unchanged")
                self.assertEqual(row["support"], ORIGINAL[SEATS.index(sid)])

    def test_more_trust_need_not_mean_more_project_support(self):
        self.authorize()
        self.speak()
        self.opts["cost_risk"] = True
        out = self.speak("两厂工程师留工成本未计入，原来的节约预计偏高。")
        sponsor = next(x for x in out["positions"] if x["id"] == "president")
        self.assertEqual((sponsor["trust"], sponsor["support"]), (1, -1))
        self.assertEqual(sponsor["issue"], "reserved")
        self.assertNotEqual(out["next"]["track"]["mode"], "limited")


    def test_snapshot_drift_rejected_without_reselection(self):
        self.authorize()
        self.opts.update(snapshot="2026-01-01")
        self.speak()
        self.opts.update(snapshot="2026-01-02")
        self.traces.clear()
        self.request(ctx=dict(self.ctx, answer=SAY), expected=409)
        self.assertTrue(self.traces)
        self.assertEqual(len(self.traces), len({x["seat"] for x in self.traces}))
        self.opts.update(snapshot="2026-01-01")
        out = self.speak(SAY)
        self.assertTrue(all(c["engine"]["actual"].endswith("-2026-01-01") for c in out["calls"]))

    def test_same_as_before_is_not_new_evidence(self):
        self.authorize()
        self.speak()
        self.opts["arbitrary"] = True
        result = self.speak("同意项目")
        self.assertEqual([p["support"] for p in result["positions"]], list(ORIGINAL))

    @staticmethod
    def minutes(data):
        reviews = [dict(topic=k, turns=turns, edit="补充不采购的边界",
                        recommendation="先验证集团总工时", nextStep="核对留工",
                        evidence=data["reviewSources"][k][0])
                   for k, turns in data["reviewTurnIds"].items()]
        return dict(headline="先核实", memo="尚未批准", risk="投入未定", reviews=reviews)

    def generate(self, trace):
        data = trace["data"]
        if "reviewTurnIds" in data:
            trace["seat"] = "editor"
            return self.minutes(data)
        sid = data["self"]["id"]
        trace.update(seat=sid)
        reading = self.reading(sid)
        if "memory" not in data:
            if self.opts.get("bad_page") == sid:
                reading["links"][0]["p"] = 1
            return reading
        prompt = data["prompt"]
        sentence = data["answer"]
        cited = sentence if self.opts.get("no_basis") != sid else ""
        lead = sid == prompt["speaker"]
        response = dict(
            issue="reserved" if self.opts.get("reserve") == sid else "ready",
            signal="limited" if cited else "unchanged",
            reason="愿意先验证两厂确认耗时", answerQuote=cited,
            direction="raise" if sid == "president" else "keep",
            changeReason="原担心扩大采购，现在只做对照" if cited else "",
            thought="私有判断_" + sid, condition="open",
            intervention="pursue" if lead else "yield", topic=prompt["topic"],
            links=prompt["basis"], question="那退补时间也能缩短吗？" if not data["history"]
            else "两厂各自确认，集团净投入符合预期吗？", aside="")
        if self.opts.get("old_quote"):
            response["answerQuote"] = SAY
        if self.opts.get("close"):
            response.update(condition="bounded", intervention="yield")
        if lead:
            response["judgment"] = dict(kind="proposal", reading="仅建议验证",
                                        action="先看两厂对照", boundary="暂不采购",
                                        level="pilot", evidence=prompt["basis"], resolves=[])
        if data["self"]["powers"][prompt["topic"]] == "approve":
            response["conclusion"] = dict(choice="continue", rationale="未核实净收益", statement="")
            if self.opts.get("close"):
                response["conclusion"].update(choice="limited", statement="方向可行，再论证投入。")
        if self.opts.get("cost_risk") and sid == "president":
            response.update(direction="lower", changeReason="两厂留工成本使净收益下降",
                            reason="认可坦诚纠偏，但首年投资价值待复核。", issue="reserved")
        if self.opts.get("arbitrary"):
            response.update(direction="raise", signal="unchanged", changeReason="赞同")
        correction = self.opts.get("correction")
        if correction:
            if correction == "wrong":
                response.update(signal="overreach", direction="lower", issue="reserved",
                                changeReason="把归属变更误作免确认条件", condition="stalled",
                                thought="免确认的说法有误_" + sid)
                if lead:
                    response["judgment"].update(kind="conflict", level="hold", action="", boundary="")
            else:
                response.update(signal="grounded", direction="raise",
                                changeReason="重新确认未被取消，愿意再讨论。",
                                thought="已听取更正_" + sid)
                if lead:
                    ids = {"fixed": [1], "duplicate": [1, 1], "wrong_number": [2]}
                    response["judgment"].update(kind="correction", resolves=ids[correction])
        state=response.pop('condition')
        open_items=data['memory']['pending']
        response['findings']=[dict(key=i['key'],state=state,quote=cited,why=response['reason'])
                              for i in open_items if cited and state!='open']
        response['revisit']=open_items[0]['key'] if open_items else ''
        response['decisive']=True
        return response


if __name__ == "__main__":
    unittest.main(verbosity=2)
