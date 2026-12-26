"""Offline contract probes. No materials, task-specific language, or model I/O."""
import asyncio
import unittest

from experiments.test_floor_pair import seat
from v6.hybrid import Hybrid, select
from v6.hybrid_api import public
from v6.schema import Context, IDS


def session():
    s = Context.model_validate(dict(
        goal="feedback only", purpose="planning", engine=dict(provider="demo"),
        board=dict(highest="a", people=[seat(k) for k in "abc"], relations=[]),
        topics=[dict(id=t, title=t, refs=[1]) for t in IDS],
        pages=[dict(p=1, text="abcdefgh")], turns=[]))
    lab = Hybrid(s)
    lab.initialize({k: dict(concern="note-" + k, criterion=k, links=[dict(p=1, quote="abcd")])
                    for k in "abc"})
    return lab


def proposal(k):
    return dict(topic="value", subject="s", condition="q", prior="", issue="open",
                direction="keep", trust="same", answerQuote="abcd", changeReason="why",
                links=[dict(p=1, quote="abcd")], act="ask", loss="impact", question="bid-" + k)


def check(k):
    return dict(seat=k, units=[dict(text="bid-" + k, basis="page", source=1, quote="abcd",
                                    entailed=True)], scope="faithful", source=True, current=True, authority=True, stateBasis=True,
                kind="new", matches="", omission="impact", why="basis")


class Contract(unittest.TestCase):
    def test_two_keys_and_veto(self):
        for reason in ("source", "authority", "current", "repeat", "unknown-reference",
                       "unsupported-answer", "unlocated", "silent", "no-increment"):
            s = session()
            v, c = proposal("a"), check("a")
            if reason in c:
                c[reason] = False
            elif reason == "repeat":
                c["kind"] = "repeat"
            elif reason == "unknown-reference":
                c["matches"] = "unknown"
            elif reason == "unlocated":
                v["links"][0]["p"] = 3
            elif reason == "silent":
                v["question"] = ""
            elif reason == "no-increment":
                c["omission"] = ""
            else:
                v["answerQuote"] = "xxxx"
            self.assertEqual(select(v, c, {}, "abcd", s.ctx["pages"]), reason)

    def test_changed_or_essential_requires_a_prior(self):
        v = proposal("a")
        for kind in ("changed", "essential"):
            c = dict(check("a"), kind=kind, matches="C1")
            for status in ("resolved", "open"):
                log = {"C1": dict(public=True, status=status)}
                result = select(v, c, log, "abcd", session().ctx["pages"])
                self.assertEqual(bool(result), status == "resolved")
                self.assertFalse(select(v, c, log, "abcd", session().ctx["pages"], {"C1"}))

    def test_state_and_separate_reassessment(self):
        s = session()
        def run(i):
            async def infer(phase, k, packet):
                if phase == "plan":
                    return dict(subject="s", claim="t", limits="u", choice="v", why="w",
                                lead="a" if i == 1 else "b", event="proposal" if i == 1 else "correction",
                                updates=[] if i == 1 else [
                                    dict(key="C1", impact="withdrawn", status="resolved", quote="efgh", why="w")])
                if phase == "seat":
                    self.assertNotIn("note-" + ("b" if k == "a" else "a"), str(packet))
                    return dict(proposal(k), trust="loss" if i == 1 else "gain",
                                answerQuote="abcd" if i == 1 else "efgh")
                return dict(checks=[check("a")] if i == 1 else [check("b"), check("a")],
                            validUpdates=[] if i == 1 else ["C1"],
                            ranking=["a"] if i == 1 else ["b", "a"], selection="impact")
            return asyncio.run(s.advance(dict(page=1, answer="abcd" if i == 1 else "efgh"), infer))
        first, last = run(1), run(2)
        self.assertEqual(first["positions"][0]["trust"], -1)
        self.assertEqual(last["speaker"], "b")
        self.assertEqual(last["positions"][0]["trust"], 0)
        self.assertFalse(last["votes"]["c"]["assessed"])
        self.assertNotIn("bid-a", str(public(last)))
        self.assertNotIn("final", s.public)

    def test_full_claim_coverage_and_scope(self):
        v, s = proposal("b"), session()
        for unit, expected in ((dict(text="bid"), "coverage"), (dict(entailed=False), "unsupported-premise"),
                               (dict(basis="history", source=1), "provenance"),
                               (dict(quote="xxxx"), "unit-quote")):
            c = check("b")
            c["units"][0].update(unit)
            self.assertEqual(select(v, c, {}, "abcd", s.ctx["pages"]), expected)
        self.assertEqual(select(v, dict(check("b"), scope="expanded"), {}, "abcd", s.ctx["pages"]), "scope")

    def test_new_dependency_keeps_its_own_status(self):
        lab = session()
        lab.start_move(dict(page=1, answer="abcdefgh"))
        lab.ledger["C1"] = dict(key="C1", owner="b", owners=["b"], public=True,
                                subject="old", condition="first", status="open", events=[], latest="q")
        update = dict(key="C1", impact="material", status="resolved", quote="abcd", why="revised")
        move = dict(lead="b", why="accountable", updates=[update], limits="only")
        review = dict(checks=[dict(check("b"), kind="essential", matches="C1")],
                      ranking=["b"], validUpdates=["C1"], selection="new")
        result = lab.commit(move, lab.assign(move), {"b": proposal("b")}, review)
        self.assertEqual(result["speaker"], "b")
        self.assertEqual(result["ledger"]["C1"]["status"], "resolved")
        self.assertEqual(result["ledger"]["C2"]["predecessor"], "C1")
        self.assertEqual(result["ledger"]["C2"]["status"], "open")

    def test_silence_cannot_create_attribution_or_support(self):
        lab = session()
        lab.start_move(dict(page=1, answer="abcdefgh"))
        move = dict(lead="a", why="reason", limits="only", updates=[])
        v = dict(proposal("a"), trust="gain", direction="raise")
        r = dict(checks=[dict(check("a"), scope="expanded")], ranking=["a"],
                 validUpdates=[], selection="first")
        row = lab.commit(move, lab.assign(move), {"a":v}, r)
        self.assertIsNone(row["speaker"])
        self.assertEqual(public(row)["text"], "")
        self.assertEqual(row["positions"][0]["support"], 0)
        self.assertEqual(row["positions"][0]["trust"], 0)

    def test_annotated_identifier_must_be_exact(self):
        s = session()
        self.assertEqual(s.identity("a(a)"), "a")
        with self.assertRaises(ValueError):
            s.identity("b(a)")

    def test_incomplete_turn_atomic(self):
        s = session()
        async def fail(*_):
            raise ValueError("offline")
        with self.assertRaises(ValueError):
            asyncio.run(s.advance(dict(page=1, answer="abcd"), fail))
        self.assertFalse(s.history or s.ctx["answer"] or s.ledger)

    def test_restricted_entry_and_no_replay_charges(self):
        import httpx
        from v6.hybrid_api import Script, make_candidate

        phases = []

        async def fixed(case, seq, phase, k, packet):
            phases.append(phase)
            if phase == "plan":
                return dict(subject="s", claim="t", limits="u", choice="v", why="w",
                            lead="a", event="proposal", updates=[])
            if phase == "seat":
                return proposal(k)
            return dict(checks=[check("a")], validUpdates=[], ranking=["a"], selection="impact")

        script = Script("demo", session().setup, [dict(page=1, answer="abcd")],
                        {k: dict(concern=k, criterion=k, links=[dict(p=1, quote="abcd")])
                         for k in "abc"})
        app = make_candidate({"x": script}, fixed, model="offline", replay=True)
        with self.assertRaises(ValueError):
            make_candidate({"x": script}, fixed, model="offline", replay=True, free=True)

        async def exercise():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                         base_url="http://test") as client:
                self.assertEqual((await client.get("/v69/")).status_code, 200)
                self.assertEqual((await client.get("/v6/hybrid.js")).status_code, 200)
                self.assertEqual((await client.get("/v6/index.html")).status_code, 404)
                self.assertEqual((await client.get("/v6-api/status")).status_code, 404)
                start, respond = "/v69-api/begin", "/v69-api/respond"
                self.assertEqual((await client.post(start, json={"case": "x"})).status_code, 403)
                client.headers["X-Contra"] = "69"
                room = (await client.post(start, json={"case": "x"})).json()
                line = dict(session=room["session"], seq=1, **script.turns[0])
                invalid = await client.post(respond, json=dict(line, answer="other"))
                self.assertEqual(invalid.status_code, 403)
                self.assertFalse(phases)
                result = (await client.post(respond, json=line)).json()
                self.assertEqual(result["speaker"], "a")
                self.assertEqual(result["permission"], "feedback_only")
                self.assertNotIn("views", result)
                self.assertEqual((await client.post(respond, json=line)).status_code, 409)
                self.assertEqual(phases, ["plan", "seat", "check"])

        asyncio.run(exercise())
