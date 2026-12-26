"""Independent synthetic tests of per-issue attribution and the decision record."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v6.tests import agent_contract as fixture

SAY = fixture.SAY
FOLLOW = "跨厂费用归属改变时，预算确认先留在两厂。"
OTHER = "中心先接单据完整性审核，不接预算确认。"
NEW = "跨厂费用归属改变时，哪些例外还留在两厂？"
FIRST = "那么首年中心究竟先接哪一段？"
CLOSING = "只同意论证首批范围，暂不采购。"
INVENTED = "董事会已一致批准全面实施。"


def change(key, quote, state="answered"):
    return dict(key=key, state=state, quote=quote, why="仅对这一项核对")


def ask(text, key="", decisive=True, **fields):
    return dict(intervention="pursue", question=text, revisit=key, decisive=decisive, **fields)


class Issues(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture.IndependentSeats.setUpClass()

    def setUp(self):
        t = self.t = fixture.IndependentSeats()
        self.addCleanup(t.doCleanups)
        t.setUp()
        self.voice = {}
        self.edit = {}
        self.close = False
        self.traces = t.traces
        self.original = t.generate
        t.generate = self.generate
        t.authorize()
        self.opening = t.speak()["next"]
        self.assertEqual(self.opening["speaker"], "cfo")
        self.first = self.opening["track"]["target"]
        self.assertTrue(self.first)

    def generate(self, trace):
        opinion = self.original(trace)
        sid = trace["seat"]
        if sid == "editor":
            opinion.update(self.edit)
        elif "memory" in trace["data"]:
            opinion.update(question="", intervention="yield", revisit="", findings=[], decisive=False)
            if self.close and "conclusion" in opinion:
                opinion["conclusion"].update(choice="limited", statement=CLOSING)
            opinion.update(self.voice.get(sid, {}))
        return opinion

    def two(self):
        self.voice = {"cfo": ask(NEW)}
        self.t.speak(SAY)
        ledger = self.t.ctx["prompt"]["track"]
        self.assertEqual(len(ledger["concerns"]), 2)
        second = ledger["target"]
        self.assertNotEqual(self.first, second)
        self.assertTrue(second)
        self.assertTrue(all(u["topic"] == "scope" and u["owner"] == "cfo"
                            for u in ledger["concerns"]))
        return second

    def reject(self, answer):
        previous = deepcopy(self.t.ctx)
        failed = self.t.request(ctx=dict(self.t.ctx, answer=answer), expected=502)
        self.assertFalse({"next", "memory", "positions"}.intersection(failed))
        self.assertEqual(previous, self.t.ctx)

    def test_two_concerns_same_person_same_topic_can_resolve_out_of_order(self):
        second = self.two()
        self.voice = {"cfo": ask(FIRST, self.first, findings=[change(second, FOLLOW)])}
        self.close = True
        self.traces.clear()
        out = self.t.speak(FOLLOW)
        trace = out["next"]["track"]
        items = {u["key"]: u for u in trace["concerns"]}
        self.assertEqual(set(items), {self.first, second})
        self.assertEqual(items[second]["state"], "answered")
        self.assertEqual(items[second]["turn"], 2)
        self.assertEqual(items[second]["quote"], FOLLOW)
        self.assertEqual((items[self.first]["state"], items[self.first]["turn"]), ("open", 0))
        self.assertEqual(trace["target"], self.first)
        self.assertEqual(trace["mode"], "continue")
        self.assertEqual(trace["blockers"], [items[self.first]["title"]])
        for r in self.traces:
            asked = [u["key"] for u in r["data"]["memory"]["pending"]]
            self.assertCountEqual(asked, [self.first, second] if r["seat"] == "cfo" else [])
        self.voice = {"cfo": {"findings": [change(self.first, OTHER)]}}
        self.traces.clear()
        closed = self.t.speak(OTHER)
        self.assertEqual(closed["next"]["phase"], "wrap")
        self.assertEqual(closed["next"]["speaker"], "president")
        trace = closed["next"]["track"]
        items = {u["key"]: u for u in trace["concerns"]}
        self.assertEqual((items[self.first]["quote"], items[self.first]["turn"]), (OTHER, 3))
        self.assertEqual((items[second]["quote"], items[second]["turn"]), (FOLLOW, 2))
        self.assertEqual((items[self.first]["asked"], items[second]["asked"]), (2, 1))
        self.assertFalse(trace["blockers"])
        self.assertEqual(closed["next"]["text"], CLOSING)

    def test_approver_cannot_discharge_or_revisit_another_persons_item(self):
        second = self.two()
        for mutation in ({"findings": [change(second, FOLLOW)]}, ask(NEW, second)):
            with self.subTest(output=mutation):
                self.voice = {"president": mutation}
                self.reject(FOLLOW)

    def test_duplicate_unknown_or_historical_quotation_for_a_finding_is_rejected(self):
        second = self.two()
        valid = change(second, FOLLOW)
        for updates in ([valid, valid], [change("unknown", FOLLOW)], [change(second, SAY)],
                        [dict(valid, why="")], [dict(valid, quote="")]):
            with self.subTest(findings=updates):
                self.voice = {"cfo": {"findings": updates}}
                self.reject(FOLLOW)

    def test_settled_item_is_unavailable_for_a_later_update(self):
        second = self.two()
        self.voice = {"cfo": ask(FIRST, self.first, findings=[change(second, FOLLOW)])}
        self.t.speak(FOLLOW)
        for mutation in (ask(NEW, second), {"findings": [change(second, OTHER)]}):
            with self.subTest(change=mutation):
                self.voice = {"cfo": mutation}
                self.reject(OTHER)

    def test_answering_one_concern_does_not_erase_a_stalled_second_one(self):
        second = self.two()
        self.close = True
        self.voice = {"cfo": dict(findings=[change(self.first, OTHER), change(second, FOLLOW, "stalled")])}
        out = self.t.speak(OTHER + FOLLOW)
        trace = out["next"]["track"]
        self.assertEqual(trace["mode"], "continue")
        self.assertEqual(trace["blockers"], [NEW])
        states = {u["key"]: u["state"] for u in trace["concerns"]}
        self.assertEqual(states, {self.first: "answered", second: "stalled"})

    def test_a_later_workshop_question_is_not_a_required_gate(self):
        self.close = True
        self.voice = {"cfo": ask(NEW, decisive=False, findings=[change(self.first, SAY)])}
        out = self.t.speak(SAY)
        self.assertEqual(out["next"]["phase"], "wrap")
        self.assertFalse(out["next"]["track"]["blockers"])

    def test_a_new_decisive_open_issue_is_heard_before_the_chair_closes(self):
        self.close = True
        self.voice = {"cfo": dict(findings=[change(self.first, SAY)]), "service": ask(NEW, issue="open")}
        out = self.t.speak(SAY)
        self.assertIn("service", [c["seat"] for c in out["calls"]])
        self.assertEqual(out["next"]["phase"], "discussion")
        self.assertIn(NEW, out["next"]["track"]["blockers"])

    def test_revisiting_a_key_and_settling_it_cannot_duplicate_it(self):
        self.voice = {"cfo": ask(FIRST, self.first, findings=[change(self.first, SAY)])}
        out = self.t.request(ctx=dict(self.t.ctx, answer=SAY), expected=(200, 502))
        if "next" in out:
            self.assertEqual([u["key"] for u in out["next"]["track"]["concerns"]], [self.first])

    def test_editor_cannot_vote_or_forge_a_decision_and_gets_the_unanswered_floor(self):
        self.two()
        self.edit = dict(headline=INVENTED, memo=INVENTED,
                         viewpoints=[dict(id="president", turns=[1], opinion=INVENTED, talk=INVENTED)])
        self.traces.clear()
        analysis = self.t.request("minutes")["analysis"]
        self.assertEqual(len(self.traces), 1)
        payload = self.traces[0]["data"]
        self.assertEqual(payload["meeting"]["floor"]["text"], NEW)
        self.assertEqual(payload["meeting"]["floor"]["basis"], self.t.ctx["prompt"]["basis"])
        self.assertFalse(payload["meeting"]["statement"])
        self.assertEqual(len(payload["turns"]), 1)
        self.assertEqual(payload["turns"][0]["answer"], SAY)
        self.assertEqual(len(payload["meeting"]["issues"]), 2)
        self.assertEqual(payload["reviewTurnIds"], {"scope": [1]})
        self.assertNotIn(INVENTED, fixture.wire(analysis))
        self.assertNotIn("pages", payload)
        self.assertNotIn("私有判断_", fixture.wire(payload))
        self.assertNotIn("席位标准_", fixture.wire(payload))

    def test_editor_gets_last_adopted_floor_even_when_no_current_prompt_is_included(self):
        self.two()
        self.traces.clear()
        self.t.request("minutes", dict(self.t.ctx, prompt=None))
        floor = self.traces[0]["data"]["meeting"]["floor"]
        self.assertTrue(floor and floor["text"] == NEW)

    def test_selected_but_unanswered_aside_cannot_replace_the_meeting_floor(self):
        self.voice = {"president": dict(aside="两厂留工时间还得算。"), "cfo": ask(NEW)}
        out = self.t.speak(SAY)
        side = out["reactions"][0]
        chosen = dict(speaker=side["id"], text=side["text"], topic="scope", hint="", reason="接话",
                      refs=[e["p"] for e in side["basis"]], basis=side["basis"])
        self.traces.clear()
        self.t.request("minutes", dict(self.t.ctx, prompt=chosen, respondingTo=True))
        data = self.traces[0]["data"]
        self.assertEqual(data["meeting"]["floor"]["text"], NEW)
        self.assertIn(side["text"], fixture.wire(data["turns"][0]["heard"]))
        self.assertEqual(len(data["turns"]), 1)

    def test_editor_risk_cannot_override_pending_decision(self):
        self.two()
        self.edit = dict(risk=INVENTED, headline=INVENTED, memo=INVENTED)
        report = self.t.request("minutes", expected=(200, 502))
        self.assertNotIn(INVENTED, fixture.wire(report))
        self.edit = dict(risk="")
        report = self.t.request("minutes", expected=(200, 502))
        if "analysis" in report:
            self.assertTrue(report["analysis"]["risk"].strip())

    def test_one_statement_may_legitimately_address_multiple_items(self):
        second = self.two()
        self.close = True
        self.voice = {"cfo": dict(findings=[change(self.first, OTHER), change(second, FOLLOW)])}
        out = self.t.speak(OTHER + FOLLOW)
        trace = out["next"]["track"]
        self.assertEqual(trace["mode"], "limited")
        self.assertFalse(trace["blockers"])
        quotes = {v["key"]: (v["quote"], v["turn"]) for v in trace["concerns"]}
        self.assertEqual(quotes, {self.first: (OTHER, 2), second: (FOLLOW, 2)})

    def test_unanswered_main_question_cannot_be_disposed_of_by_the_same_reply(self):
        empty = "我们会全力配合。"
        self.close = True
        self.voice = {"cfo": dict(findings=[change(self.first, empty)], signal="unanswered",
                                  issue="open", direction="keep", changeReason="")}
        out = self.t.speak(empty)
        trace = out["next"]["track"]
        self.assertEqual(trace["mode"], "continue")
        self.assertTrue(trace["blockers"])
        self.assertEqual(trace["concerns"][0]["state"], "open")


    def test_only_the_recorded_closing_words_are_adopted(self):
        self.close = True
        self.voice = {"cfo": {"findings": [change(self.first, SAY)]}}
        result = self.t.speak(SAY)
        self.assertEqual(result["next"]["phase"], "wrap")
        self.edit = dict(headline=INVENTED, memo=INVENTED)
        analysis = self.t.request("minutes")["analysis"]
        self.assertEqual(analysis["memo"], CLOSING)
        self.assertNotIn(INVENTED, fixture.wire(analysis))


if __name__ == "__main__":
    unittest.main(verbosity=2)
