"""Pure engineering invariants. Placeholder spans, no cases or network."""
import asyncio
import json
import unittest

from experiments.floor_pair import Replay
from v6.schema import Context, IDS


def seat(k):
    return dict(id=k, title=k, name=k, interests=k, concerns=k, support=0, focus=["value"],
                powers=dict.fromkeys(IDS, "advise"), influence=dict.fromkeys(IDS, 1))


def start():
    spec = Context.model_validate(dict(
        goal="feedback only", purpose="planning", engine=dict(provider="demo"),
        board=dict(highest="a", people=[seat(k) for k in "abc"], relations=[]),
        topics=[dict(id=t, title=t, refs=[1]) for t in IDS],
        pages=[dict(p=1, text="abcdefgh")], turns=[]))
    lab = Replay(spec)
    lab.initialize({k: dict(concern="memo-" + k, criterion=k,
                            links=[dict(p=1, quote="abcd")]) for k in "abc"})
    lab.begin(dict(page=1, answer="abcdefgh"), False)
    return lab


def bid(k):
    return dict(topic="value", thought="view-" + k, reason=k, issue="ready", direction="keep",
                signal="grounded", answerQuote="abcd", changeReason=k,
                decisive=k == "c", intervention="pursue", question="public-" + k,
                links=[dict(p=1, quote="abcd")])


class FloorTest(unittest.TestCase):
    def test_matched_prompts_no_private_or_route_leak(self):
        single, group = start(), start()
        route = dict(seat="a", reason="routing-only")
        self.assertEqual(asyncio.run(single.requests("a"))["a"],
                         asyncio.run(group.requests("abc"))["a"])
        one = single.finish({"a": bid("a")}, route)
        many = group.finish({k: bid(k) for k in "abc"})
        self.assertEqual((one["speaker"], many["speaker"]), ("a", "c"))
        for lab, public in [(single, "public-a"), (group, "public-c")]:
            lab.begin(dict(page=1, answer="efgh"), True)
            visible = json.dumps(lab.opinion("a"))
            self.assertIn(public, visible)
            self.assertIn("view-a", visible)
            for secret in ("routing-only", "memo-b", "view-c", "memo-c", "view-b"):
                self.assertNotIn(secret, visible)

    def test_grounding_no_credit_and_no_replacement(self):
        lab = start()
        v = bid("a")
        v.update(direction="raise", links=[dict(p=1, quote="invalid")])
        row = lab.finish({"a": v}, dict(seat="a"))
        self.assertFalse(row["checks"]["a"]["source"])
        self.assertEqual(row["text"], "public-a")
        self.assertTrue(all(p["trust"] == p["support"] == 0 for p in row["positions"]))

    def test_no_manufactured_reply_or_partial_forum(self):
        lab = start()
        with self.assertRaises(ValueError):
            lab.finish({"a": bid("a")})
        v = dict(bid("b"), intervention="yield", question="")
        row = lab.finish({"b": v}, dict(seat="b"))
        self.assertEqual(row["text"], "")
        self.assertEqual(row["authorization"], "feedback_only")


if __name__ == "__main__":
    unittest.main()
