"""Meeting goals and authority. No provider call, no live credential or data."""
from copy import deepcopy
from types import SimpleNamespace
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v6 import expense, mandate
from v6.tests import agent_contract as fixture

CONTEXT = "比较两厂各自审核与中心跟办，讨论员工等待和集团净工时。"
A = CONTEXT + "本次专项汇报只收反馈，形成修改意见并准备正式评审，不做决策，不批准启动。"
B = CONTEXT + "本次会议有权决定是否启动两周无采购影子验证，不批准扩编、切换、正式试运行和永久移交。"
D = CONTEXT + "本次专题讨论只达成局部设计共识，试点另报。"
SAY = "我建议先做两周影子验证，按同批单比较员工等待和总工时。两厂保留确认权，不采购、不写账、不付款。"
STATEMENT = "我同意两周影子验证。不采购，不写正式账，期满再议。"
BAD = "正式批准全额采购和永久移交。"


class Goals(unittest.TestCase):
    def test_only_declared_goal_can_grant_authority(self):
        for goal, expected in [
            (A, 'feedback'), (B, 'trial'), (D, 'design'), (expense.GOAL, 'review'),
            ("已授权本次会议当场决定是否启动为期十四天的影子运行，无采购。", 'trial'),
            ("本次无权决定是否启动两周无采购影子验证。", 'feedback'),
            ("为下次正式评审准备意见，本次不拍板。", 'feedback'),
            ("专题讨论，确认设计口径，暂不决策试点。", 'design'),
        ]:
            with self.subTest(goal=goal):
                self.assertEqual(mandate.mode(dict(goal=goal, purpose='planning')), expected)
                self.assertEqual(mandate.mode(dict(goal=goal, purpose='design')), expected)
        for goal in ["本次没有权决定两周影子验证", "是否有权决定两周影子验证？",
                     "如果有权决定两周影子验证，先听取建议", "董事会下周有权决定两周影子验证",
                     "希望能批准两周无采购影子验证", "材料提出可启动两周影子验证"]:
            with self.subTest(goal=goal):
                self.assertNotEqual(mandate.mode(dict(goal=goal)), 'trial')

    def test_the_decision_holder_may_follow_the_object(self):
        for goal in (
            "有权决定十四天影子运行的是下一次风控会。本场讨论修改方向。",
            "有权决定两周影子验证的，只有投委会。",
            "有权决定两周影子验证的并非本次会议。",
            "今天有权决定两周影子验证的审批人不在场。",
            "两周影子运行，本次只转述董事会有权决定。",
            "今天由总裁代理转达上级决定两周影子验证。",
            "“本次有权决定两周影子验证”是会前的设想。",
            "授权本次会议听取两周影子验证的具体安排。",
        ):
            with self.subTest(goal=goal):
                self.assertNotEqual(mandate.mode(dict(goal=goal)), 'trial')
        for goal in (
            "有权决定两周影子验证的是本次会议。",
            "本次会议有权决定的是两周影子验证。",
            "董事会已授权今天的项目会决定是否启动两周影子验证。",
            "本次会议有权决定是否下周启动两周影子验证。",
            "本次会议有权决定两周影子验证，正式切换留待下次会议批准。",
        ):
            with self.subTest(goal=goal):
                self.assertEqual(mandate.mode(dict(goal=goal)), 'trial')

    def test_calendar_days_do_not_replace_working_days(self):
        self.assertEqual(mandate._term("为期十四天的影子验证")[0], mandate._term(B)[0])
        self.assertNotEqual(mandate._term("14个工作日的影子验证")[0], mandate._term(B)[0])


class Governance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture.IndependentSeats.setUpClass()

    def meeting(self, goal=B, answer=SAY, statement=STATEMENT, people=None, votes=None, tweak=None):
        t = fixture.IndependentSeats()
        self.addCleanup(t.doCleanups)
        t.setUp()
        t.ctx.update(goal=goal)
        t.ctx["board"]["people"][3]["powers"]["mandate"] = "consent"
        if people:
            people(t.ctx["board"]["people"])
        base = t.generate

        def reply(trace):
            v = base(trace)
            sid = trace["seat"]
            if sid == "editor":
                v["reviews"][0].update(edit=BAD, nextStep=BAD, recommendation=BAD)
            elif "memory" in trace["data"]:
                v.update(assent=(votes or {}).get(sid, 'trial'), reason="支持按同批单复核",
                         intervention="yield", question="", aside="")
                if "judgment" in v:
                    v["judgment"].update(action="按同批单比较员工等待和总工时", boundary="两厂保留确认权")
                if sid=="president":
                    v["conclusion"]=dict(choice="limited", rationale="范围已明确", statement=statement)
                if tweak:
                    tweak(sid, v)
            return v

        t.opts["close"] = True
        t.generate = reply
        t.authorize()
        t.speak()
        out = t.speak(answer)
        analysis = t.request("minutes")["analysis"]
        alternative = deepcopy(t.ctx["board"])
        alternative["people"][0]["powers"]["mandate"] = "advise"
        comparison = t.request("compare", dict(ctx=t.ctx, board=alternative))
        t.doCleanups()
        return SimpleNamespace(ctx=t.ctx, analysis=analysis, comparison=comparison), out

    def test_only_goal_changes_the_closing_and_the_minutes(self):
        meetings = [self.meeting(goal) for goal in (A, D, B)]
        for key in ('board', 'pages', 'topics', 'purpose'):
            self.assertEqual(meetings[0][0].ctx[key], meetings[-1][0].ctx[key])
        for (t, out), label, code in zip(meetings, ("修订", "设计共识", "两周影子验证"),
                                          ("verify", "verify", "local")):
            with self.subTest(goal=t.ctx["goal"]):
                self.assertEqual(out["next"]["phase"], 'wrap')
                self.assertIn(label, out["next"]["track"]["label"])
                self.assertEqual(out["decision"]["code"], code)
                report = t.analysis
                self.assertEqual(report["memo"], out["next"]["text"])
                self.assertNotIn(BAD, str(report))
        self.assertIn("正式评审", meetings[0][1]["next"]["text"])
        self.assertNotIn("同意两周", meetings[0][1]["next"]["text"])
        self.assertIn("不采购", meetings[-1][1]["next"]["text"])
        self.assertTrue(any(v["p"] == 16 and "不审批采购" in v["quote"]
                            for v in meetings[-1][1]["next"]["basis"]))

    def test_authority_with_named_consent_is_not_title_based(self):
        goal = "今天由总裁经售后负责人签认后决定是否启动十四天影子验证。"
        self.assertEqual(mandate.mode(dict(goal=goal)), "trial")
        _, valid = self.meeting(goal=goal)
        self.assertEqual(valid['decision']['code'], 'local')
        _, invalid = self.meeting(goal=goal, people=lambda ps: ps[3]["powers"].update(mandate="advise"))
        self.assertEqual(invalid["decision"]["code"], "escalate")
        self.assertNotIn("我们先做", invalid["next"]["text"])
        _, absent = self.meeting(goal=goal.replace("售后负责人", "审计主管"))
        self.assertEqual(absent["decision"]["code"], "escalate")

    def test_a_future_committee_cannot_grant_an_approval_here(self):
        for goal in ("有权决定两周影子验证的是下次办公会。",
                     "本次转述董事会有权决定两周影子验证。",
                     "今天有权决定两周影子验证的是财务负责人。"):
            with self.subTest(goal=goal):
                t, out = self.meeting(goal=goal)
                self.assertNotEqual(out["decision"]["code"], "local")
                self.assertNotIn("我们先做", t.analysis["memo"])
        _, yes = self.meeting(goal="董事会已授权由本次会议决定是否启动两周影子验证。")
        self.assertEqual(yes["decision"]["code"], "local")

    def test_a_named_decider_needs_approval_of_the_mandate(self):
        goal = "今天有权决定两周影子验证的是财务负责人。"
        _, no = self.meeting(goal, people=lambda ps: ps[1]["powers"].update(scope="approve"))
        self.assertEqual(no["decision"]["code"], "escalate")
        _, yes = self.meeting(goal.replace("财务负责人", "总裁"))
        self.assertEqual(yes["decision"]["code"], "local")

    def test_incompatible_personal_boundary_and_negated_grant(self):
        _, no = self.meeting(people=lambda ps: ps[0].update(boundary="听取论证，不能批准本次验证。"))
        self.assertEqual(no["decision"]["code"], "escalate")
        _, yes = self.meeting(people=lambda ps: ps[0].update(boundary="只可决定验证，不得批准永久移交。"))
        self.assertEqual(yes["decision"]["code"], "local")
        _, no = self.meeting(goal="并不是这次会议有权决定两周无采购影子验证。")
        self.assertNotEqual(no["decision"]["code"], "local")

    def test_conditional_or_refused_proposal_cannot_be_approved(self):
        for answer in ["我反对两周影子验证。", "若能取齐材料，再申请两周影子验证。",
                       "方案写了先开展两周影子验证。", "等到所需资源齐备，再提两周影子验证申请。"]:
            with self.subTest(answer=answer):
                _, out = self.meeting(answer=answer)
                self.assertNotEqual(out['decision']['code'], 'local')
        _, out = self.meeting(answer="请先做两周影子验证，若样本不全就停。", statement="两周影子验证可以，正式试运行另议。")
        self.assertEqual(out['decision']['code'], 'local')

    def test_shadow_cannot_move_payment_rights(self):
        _, out = self.meeting(statement="同意两周影子验证，不采购。同时将审批权移交服务中心。")
        self.assertNotEqual(out['decision']['code'], 'local')
        self.assertNotIn("审批权移交", out["next"]["text"])

    def test_conditional_advice_and_refusal_are_not_silence(self):
        def deny(sid, reply):
            if sid == 'service':
                reply.update(issue='reserved', reason='如果以后批了，可以启动试点。', assent='no')
        _, out = self.meeting(tweak=deny)
        row = next(p for p in out['positions'] if p['id']=='service')
        self.assertEqual(row['assent'], 'no')
        self.assertIn("如果以后批了", row["reason"])
        self.assertEqual(out['decision']['code'], 'verify')

    def test_review_evidence_and_tradeoffs_survive_without_editing_verbs(self):
        ask = "下次带来同批单的员工等待分布，把两种安排并排看。"
        condition = "只有总工时也不增加，才把中心跟办列为优先选项。"
        for order in ("今天不批准或启动影子验证。", "明天安排两周影子验证。", BAD):
            with self.subTest(order=order):
                t, out = self.meeting(A, statement=ask + condition + order)
                self.assertEqual(out["decision"]["code"], "verify")
                self.assertEqual(out["next"]["text"], t.analysis["memo"])
                self.assertIn(ask + condition, t.analysis["memo"])
                self.assertNotIn(order, t.analysis["memo"])
                self.assertIn("正式评审", t.analysis["memo"])
        _, out = self.meeting(A, statement="今天就先到这里。")
        self.assertIn("同批单比较员工等待", out["next"]["text"])

    def test_feedback_does_not_mistake_an_exclusion_for_an_open_issue(self):
        t, out = self.meeting(A, answer='建议用相同的申请样本比较两组，暂不采购。')
        self.assertIn("相同的申请样本", out['next']['text'])
        self.assertNotIn("两厂保留确认权", t.analysis["memo"])
        self.assertNotIn("核实两厂还要分别确认", t.analysis["memo"])

    def test_professional_consent_has_to_be_specific_and_current(self):
        for sid in ("president", "cfo", "service"):
            with self.subTest(seat=sid):
                _, out = self.meeting(votes={sid:'not_requested'})
                self.assertEqual(out["decision"]["code"], 'verify')
                self.assertNotEqual(out["next"]["track"]["mode"], 'limited')
                self.assertNotIn(STATEMENT, out["next"]["text"])

    def test_advisory_highest_not_equivalent_to_approval(self):
        for topic in ("scope", "mandate"):
            with self.subTest(topic=topic):
                _, out = self.meeting(people=lambda ps: ps[0]["powers"].update({topic:"advise"}))
                self.assertEqual(out["decision"]["code"], 'escalate')
                self.assertNotEqual(out["next"]["track"]["mode"], 'limited')

    def test_proposal_duration_scope_and_correction(self):
        for message, line in [(SAY.replace('两周', '四周'), STATEMENT),
                              (SAY, STATEMENT.replace('两周', '四周')),
                              (SAY, BAD), ("我同意。", STATEMENT),
                              ("建议两周影子验证，同时购买系统。", STATEMENT),
                              ("我不同意做两周影子验证。", STATEMENT)]:
            with self.subTest(message=message, statement=line):
                _, out = self.meeting(answer=message, statement=line)
                self.assertNotEqual(out["decision"]["code"], "local")
                self.assertNotEqual(out["next"]["track"]["mode"], 'limited')
        _, out = self.meeting(answer=SAY.replace('两周', '十四天'))
        self.assertEqual(out["decision"]["code"], 'local')

    def test_compare_does_not_turn_feedback_into_approval(self):
        for goal in (A, B):
            t, out = self.meeting(goal)
            comparison = t.comparison
            pair = comparison[t.ctx["turns"][0]["prompt"]["topic"]]
            self.assertEqual(pair["before"], out["decision"])
            self.assertEqual(pair["after"]["code"], 'verify' if goal==A else 'escalate')

    def test_invalid_binding_claims_do_not_escape_feedback(self):
        def overreach(sid, reply):
            reply.update(reason=BAD, aside=BAD, thought=BAD)
        t, out = self.meeting(A, statement=BAD, tweak=overreach)
        for v in [out['next'], out['decision'], out['positions'], t.analysis]:
            self.assertNotIn(BAD, str(v))

    def test_answer_to_an_aside_cannot_grant_authority(self):
        t, out = self.meeting(B)
        first = t.ctx["turns"][0]
        ctx = dict(t.ctx, prompt=first['prompt'], answer=SAY, turns=[], respondingTo=True)
        # Council leaves an aside open, even if the raw policy favored approval.
        out["next"].update(phase="discussion", text="这一项补充，我先记下。")
        opinions = {p['id']: p for p in out['positions']}
        mandate.finalize(ctx, out, 'president', opinions=opinions)
        self.assertEqual(out['decision']['code'], 'verify')
        self.assertNotEqual(out['next']['phase'], 'wrap')

    def test_conflicting_advisor_can_never_unlock_the_meeting(self):
        def conflict(sid, reply):
            if "judgment" in reply:
                reply["judgment"].update(kind='conflict', level='hold', reading='当前说法与所引条件相反')
        for goal in (A,B,D):
            _, out = self.meeting(goal, tweak=conflict)
            self.assertEqual(out['decision']['code'],'hold')
            self.assertNotEqual(out['next']['phase'],'wrap')


if __name__ == '__main__':
    unittest.main(verbosity=2)
