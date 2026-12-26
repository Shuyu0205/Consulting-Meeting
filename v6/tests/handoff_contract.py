"""Synthetic BX-0726 handoff, transport and split-reading tests. Runs without sockets."""
import asyncio
import unittest
from unittest.mock import patch

if __package__:
    from . import agent_contract as fixture
else:
    import agent_contract as fixture

from v6 import access, provider

SEATS = fixture.SEATS
SAY = fixture.SAY
FOLLOW = fixture.FOLLOW


class Handoffs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture.IndependentSeats.setUpClass()

    def setUp(self):
        self.t = fixture.IndependentSeats()
        self.addCleanup(self.t.doCleanups)
        self.t.setUp()

    def local_meeting(self, with_answer):
        t = self.t
        local = dict(t.ctx, engine={"provider": "demo"}, seatModels={})
        q = t.request(ctx=local)["next"]
        if with_answer:
            out = t.request(ctx=dict(local, answer=SAY, prompt=q))
            t.ctx["turns"].append(dict(prompt=q, result=out, answer=SAY, manual=False))
            q = out["next"]
        t.ctx.update(prompt=q, handoff=True)
        self.assertFalse(t.traces)
        t.blocked(dict(t.ctx, answer=FOLLOW))
        t.authorize()

    def test_move_from_local_before_first_statement(self):
        t = self.t
        self.local_meeting(False)
        out = t.speak(FOLLOW)
        self.assertCountEqual([c["seat"] for c in out["calls"] if c["kind"] == "read"], SEATS)
        self.assertTrue(any(c["kind"] == "reply" for c in out["calls"]))
        self.assertEqual(len(t.ctx["turns"]), 1)

    def test_immediate_edit_then_first_independent_opinion(self):
        t = self.t
        self.local_meeting(True)
        report = t.request("minutes")["analysis"]
        self.assertTrue(all(not v["turns"] for v in report["viewpoints"]))
        self.assertEqual([r["seat"] for r in t.traces], ["editor"])
        self.assertNotIn("pages", t.traces[0]["data"])
        t.traces.clear()
        out = t.speak(FOLLOW)
        t.ctx["handoff"] = False
        seen = {c["seat"] for c in out["calls"] if c["kind"] == "reply"}
        self.assertTrue(seen and set(SEATS) - seen)
        self.assertCountEqual([c["seat"] for c in out["calls"] if c["kind"] == "read"], SEATS)
        for row in t.traces:
            d = row["data"]
            if "memory" in d:
                self.assertLess(len(d["pages"]), len(t.deck["pages"]))
                self.assertEqual(d["history"][0]["answer"], SAY)
                self.assertEqual(d["answer"], FOLLOW)
                for other in set(SEATS) - {row["seat"]}:
                    for label in ("私有判断_", "内读_", "席位标准_", "本席专业经历"):
                        self.assertNotIn(label + other, fixture.wire(d))
            else:
                self.assertEqual([p["p"] for p in d["pages"]], list(range(1, 17)))
        report = t.request("minutes")["analysis"]
        for v in report["viewpoints"]:
            self.assertEqual(v["turns"], [2] if v["id"] in seen else [])

    def test_distinct_dedicated_models_and_delayed_switch(self):
        t = self.t
        t.ctx["seatModels"] = {
            "president": dict(fixture.SECONDARY, model="investment-model"),
            "cfo": dict(fixture.PRIMARY, model="finance-model"),
            "cto": dict(fixture.SECONDARY, model="systems-model"),
            "service": dict(fixture.PRIMARY, model="field-model")}
        t.authorize()
        t.speak()
        self.assertEqual(len(t.traces), 4)
        for entry in t.traces:
            route = t.ctx["seatModels"][entry["seat"]]
            self.assertEqual((entry["provider"], entry["model"]), (route["provider"], route["model"]))
        t.ctx["seatModels"]["cto"] = dict(fixture.PRIMARY, model="systems-second")
        t.blocked(dict(t.ctx, answer=SAY))
        t.authorize()
        t.traces.clear()
        first = t.speak(SAY)
        self.assertFalse(any(e["seat"] == "cto" for e in t.traces))
        self.assertEqual(first["memory"]["cto"]["last"]["actual"], "systems-model")
        t.traces.clear()
        second = t.speak("系统负责人，建议先沿用既有费控，不增加新平台。")
        self.assertEqual([e["model"] for e in t.traces if e["seat"] == "cto"], ["systems-second"])
        self.assertEqual(second["memory"]["cto"]["origin"]["actual"], "systems-model")
        self.assertEqual(second["memory"]["cto"]["last"]["actual"], "systems-second")
        t.traces.clear()
        t.request("minutes")
        self.assertEqual([e["model"] for e in t.traces], [fixture.PRIMARY["model"]])

    def test_aside_uses_the_speakers_own_page(self):
        t = self.t
        source = t.generate

        def interjection(trace):
            x = source(trace)
            if trace["seat"] == "president" and "memory" in trace["data"]:
                x.update(aside="两厂留下的确认时间也得算进总成本。",
                         links=[t.reading("president")["links"][0]])
            return x

        t.generate = interjection
        t.authorize()
        original = t.speak()["next"]
        self.assertNotIn(14, original["refs"])
        side = t.speak(SAY)["reactions"][0]
        self.assertEqual(side["id"], "president")
        self.assertEqual([q["p"] for q in side["basis"]], [14])
        t.ctx.update(prompt=dict(speaker=side["id"], text=side["text"], topic=original["topic"],
                                 refs=[14], basis=side["basis"], hint="", reason="接续补充"),
                     respondingTo=True)
        t.traces.clear()
        out = t.speak(FOLLOW)
        self.assertNotEqual(out["next"]["phase"], "wrap")
        self.assertIn("president", [e["seat"] for e in t.traces])
        for e in t.traces:
            self.assertEqual(e["data"]["prompt"]["basis"], side["basis"])
            self.assertIn(14, [p["p"] for p in e["data"]["pages"]])

    def test_intentional_topic_change_is_not_a_vote(self):
        t = self.t
        t.authorize()
        t.speak()
        original = t.speak(SAY)
        t.traces.clear()
        source = t.generate

        def redirect(trace):
            d = trace["data"]
            x = source(trace)
            self.assertEqual(d["requestedTopic"], "system")
            page = d["pages"][0]
            x.update(question="现有费控为何还不够用？", topic="system",
                     links=[dict(p=page["p"], quote=page["text"][:20])])
            return x

        t.generate = redirect
        out = t.request(ctx=dict(t.ctx, manual="system"))
        self.assertEqual(len(t.traces), 1)
        self.assertEqual(out["next"]["topic"], "system")
        self.assertIsNone(out["judgment"])
        for key in ("trust", "support"):
            self.assertEqual({p["id"]: p[key] for p in out["positions"]},
                             {p["id"]: p[key] for p in original["positions"]})

    def test_revocation_during_opening_adopts_nothing(self):
        t = self.t
        t.authorize()
        revoke = access.Permission.model_validate(dict(t.ctx, permissions=False))
        source = t.generate

        def stop_on_first_reply(trace):
            if len(t.traces) == 1:
                access.change(revoke)
            return source(trace)

        t.generate = stop_on_first_reply
        out = t.request(expected=403)
        self.assertTrue(t.traces)
        self.assertNotIn("本次未外发", out["detail"])
        self.assertFalse({"memory", "positions", "next"}.intersection(out))

    def test_opening_runs_concurrently(self):
        t = self.t
        t.authorize()
        original = provider.ask
        ready = asyncio.Event()
        reached = []

        async def arrive(*args, **kwargs):
            reached.append(args[3]["self"]["id"])
            if len(reached) == len(SEATS):
                ready.set()
            await asyncio.wait_for(ready.wait(), timeout=2)
            return await original(*args, **kwargs)

        with patch.object(provider, "ask", arrive):
            t.speak()
        self.assertCountEqual(reached, SEATS)

    def split(self, event=None):
        t = self.t
        # Repeat each slide's own content to exercise the oversized input path.
        for p in t.ctx["pages"]:
            text = p["text"] + "\n"
            p["text"] = text * max(1, 8500 // len(text))
        t.authorize()
        source = t.generate
        coverage = {k: [] for k in SEATS}

        def digest(trace):
            d = trace["data"]
            sid = trace["seat"] = d["self"]["id"]
            if "sections" in d:
                self.assertGreater(len(d["sections"]), 1)
                for n, section in enumerate(d["sections"]):
                    self.assertEqual(section["finding"], sid + str(n))
                return source(trace)
            pages = d["pages"]
            for p in pages:
                self.assertEqual(p["text"], t.ctx["pages"][p["p"] - 1]["text"].strip())
            numbers = [p["p"] for p in pages]
            refs = [q for q in t.reading(sid)["links"] if q["p"] in numbers]
            if not refs:
                refs = [dict(p=pages[0]["p"], quote=pages[0]["text"][:20])]
            index = len(coverage[sid])
            if event == "drift":
                t.opts["snapshot"] = "2026-01-%02d" % (index + 1)
            if event == "wrong_page" and sid == "cto" and index == 0:
                self.assertNotIn(16, numbers)
                refs = [dict(p=16, quote="专业签认、独立备岗、授权和必要集成齐备")]
            coverage[sid].append(numbers)
            return dict(finding=sid + str(index), links=refs)

        t.generate = digest
        if event:
            out = t.request(expected=409 if event == "drift" else 502)
            self.assertFalse({"memory", "next", "positions"}.intersection(out))
            return
        out = t.speak()
        for sid in SEATS:
            self.assertEqual([p for part in coverage[sid] for p in part], list(range(1, 17)))
            calls = [c for c in out["calls"] if c["seat"] == sid]
            self.assertEqual([c["kind"] for c in calls], ["digest"] * len(coverage[sid]) + ["read"])
            self.assertEqual([c["pages"] for c in calls[:-1]], coverage[sid])

    def test_long_read_honours_all_pages_in_order(self):
        self.split()

    def test_long_read_rejects_citation_from_other_chunk(self):
        self.split("wrong_page")

    def test_long_read_cannot_mix_model_snapshots(self):
        self.split("drift")


if __name__ == "__main__":
    unittest.main(verbosity=2)
