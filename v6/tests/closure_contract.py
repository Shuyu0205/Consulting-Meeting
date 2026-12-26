"""Offline event chains. Deliberately inject confident but wrong opinions."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v6.tests import agent_contract as fixture
from v6 import policy
from v6.evidence_types import Evidence

GOOD = "两厂都保留原始申请，停收期间在厂里办的也纳入，先核完整性。影子只观察，不改生产。"
EVADE = "大家都是为了做好这个项目，后面我们充分沟通。"
BREAK = "我改主意了，停收在厂里办的全部拿掉，只从中心受理的取样。影子已经证明了员工到账更快。"
FIX = "我收回上一轮的结论。影子不动款，停收在厂里办的仍纳入两厂原始申请。实际到账效果另证。"


def by_id(r, k='cfo'):
    return next(z for z in r['positions'] if z['id']==k)


def item(r):
    return next(z for z in r['next']['track']['concerns'] if z['owner']=='cfo')


class Continuity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture.IndependentSeats.setUpClass()

    def setUp(self):
        t=self.t=fixture.IndependentSeats()
        self.addCleanup(t.doCleanups)
        t.setUp()
        t.ctx['goal']='就共享的管理价值讨论两厂等待基线。'
        t.authorize()
        self.changed=True
        old=t.generate

        def emit(trace):
            r=old(trace)
            data=trace['data']
            if 'self' not in data:return r
            sid=data['self']['id']
            if 'memory' not in data:
                if sid=='cfo':
                    r.update(topic='mandate',concern='停收期间的原始申请漏记，影响两厂等待比较',
                             question='厂里留下来的那批如果等得更久，我们拿哪一批来比较？',
                             links=[dict(p=15,quote='无独立替岗即停新增'),dict(p=16,quote='含跨厂及退补')])
                return r
            a=data['answer']
            lead=sid==data['prompt']['speaker']
            if a==EVADE and self.changed=='other':
                r.update(direction='raise',signal='grounded',reason='初审峰日加上三小时支援已用完，没有余量。',
                         answerQuote=a,issue='ready',assent='trial',changeReason='现有峰日安排足以支持。')
                if lead:r['judgment'].update(kind='supported')
            elif a==EVADE:
                r.update(direction='keep',signal='unanswered',issue='reserved',
                         question='我先保留意见。两厂都要重复确认的话，集中这一步的价值在哪？' if lead else '',
                         reason='没有新增判断',thought='先听两厂的意见',decisive=True)
                if lead:r['judgment'].update(kind='pending',level='verify',action='',boundary='')
            elif a==BREAK:
                # Inject accidental readiness and a false positive from the lead.
                if lead:r['judgment'].update(kind='supported')
                r.update(direction='raise',signal='grounded',assent='trial')
                if self.changed and sid=='cfo':
                    r.update(reconsider=dict(key='S2',before='停收期间在厂里办的也纳入',
                             now='停收在厂里办的全部拿掉',cause='contradiction',reason='取样范围发生变化。'))
            elif a in (GOOD,FIX):
                r.update(signal='limited',direction='keep',issue='ready',
                         findings=[dict(key=q['key'],state='bounded',why='两厂按同一范围比，实际到账另看。',
                                        quote=a)for q in data['memory']['pending']],
                         revisit='',decisive=True,question=(
                             '原始申请我让两厂留着。下一步集中跟办能减少哪一段等待？' if a==GOOD else
                             '取样范围按刚才更正的办，我同意把真实到账留到后面再看。') if lead else '')
                if lead:r['judgment'].update(action='两厂保留原始申请',boundary='不据此认定实际到账')
            return r
        t.generate=emit
        self.opening=t.speak()

    def chain(self):
        t=self.t
        one=t.speak(GOOD)
        self.assertEqual(item(one)['state'],'bounded')
        self.assertIn('原始申请',one['next']['text'])
        two=t.speak(EVADE)
        self.assertEqual(item(two)['state'],'bounded')
        self.assertLess(by_id(two)['trust'],by_id(one)['trust'])
        three=t.speak(BREAK)
        self.assertEqual(three['judgment']['kind'],'conflict')
        self.assertEqual(three['decision']['code'],'hold')
        self.assertEqual(item(three)['state'],'open')
        self.assertEqual([(z['owner'],z['previousTurn'])for z in three['reopened']],[('cfo',1)])
        self.assertNotIn('trial',[z['assent']for z in three['positions']])
        self.assertNotIn('净投入',three['next']['text'])
        for z in three['positions']:
            self.assertLessEqual(z['support'],by_id(two,z['id'])['support'])
            self.assertLessEqual(z['trust'],by_id(two,z['id'])['trust'])
        four=t.speak(FIX)
        self.assertEqual(four['judgment']['resolves'],[3])
        self.assertEqual(item(four)['state'],'bounded')
        self.assertGreater(by_id(four)['trust'],by_id(three)['trust'])
        self.assertEqual(policy.outstanding(t.ctx['turns']),{})
        self.assertEqual(len(set(r['next']['text']for r in (one,two,three,four))),4)
        self.assertEqual(item(one)['state'],'bounded')  # earlier snapshots survive

    def test_owner_reopens_only_after_meaningful_change(self):
        self.chain()

    def test_missing_owner_observation_does_not_hide_a_factual_reversal(self):
        self.changed=False
        self.chain()

    def test_unrelated_confirmation_cannot_clear_a_wrong_number(self):
        t=self.t
        r=t.speak("初审有3小时支援，峰日正好用完，没有余量。")
        self.assertEqual(r['judgment']['kind'],'conflict')
        self.assertIn(9,[o['p']for o in r['judgment']['evidence']])
        seen=t.speak('例外批准，员工实付1500元。')
        self.assertFalse(seen['judgment']['resolves'])
        self.assertEqual(seen['decision']['code'],'hold')
        correct=t.speak('我更正，初审在峰日支援后还有45分钟余量。')
        self.assertEqual(correct['judgment']['resolves'],[1])

    def test_leaders_false_reason_cannot_earn_a_vote_or_cost_trust(self):
        self.changed='other'
        out=self.t.speak(EVADE)
        self.assertEqual(out['judgment']['kind'],'pending')
        for row in out['positions']:
            self.assertEqual(row['support'],by_id(self.opening,row['id'])['support'])
            self.assertEqual(row['trust'],0)
            self.assertNotEqual(row['assent'],'trial')
        self.assertNotEqual(out['next']['phase'],'wrap')

    def test_owner_must_have_said_what_they_are_withdrawing(self):
        from v6.grounding import Grounding
        t=self.t
        t.speak(GOOD)
        g=Grounding(dict(t.ctx,answer=EVADE),{p['p']:p for p in t.ctx['pages']})
        outsider=dict(reason='我收回上一轮原始申请都保留的说法，但仍然需要比较实际到账。')
        g.attribution(outsider,'cto')
        self.assertNotIn('我收回',outsider['reason'])
        self.assertIn('比较实际到账',outsider['reason'])
        u=dict(reconsider=dict(key='S2',reason='尚未解决'))
        g.change(u,[],'cfo')
        self.assertIsNone(u['reconsider'])
        self.assertFalse(g.reopened)

    def test_exclusions_and_prerequisites_need_the_actual_material(self):
        pages=[dict(p=1,text='财务中心预算。报价差额19万元。不包含培训费与税费。',kind='text'),
               dict(p=2,text='缺回单时核实原指令，禁止重复付款。',kind='text'),
               dict(p=3,text='稽核岗全天休假时主管不能单独代班。',kind='text')]
        b=Evidence(pages)
        errors=['这份报价已经包括培训费。','没回单应该再付一次。','稽核全天请假，主管独自代班就行。']
        for i,s in enumerate(errors):
            self.assertTrue(b.audit(s)['conflict'],s)
            self.assertFalse(Evidence([p for p in pages if p['p']!=i+1]).audit(s)['conflict'],s)
            self.assertFalse(b.audit('假如'+s)['conflict'],s)
        for s in ('建议下次报价加上培训费。','预算不含税费。','没回单不能重复付款。','付款失败，原指令失效，重新付款。',
                  '稽核岗整日休假，主管不能一人代班。'):
            self.assertFalse(b.audit(s)['conflict'],s)

    def test_observed_transactions_are_not_assumed_to_be_simulations(self):
        book=Evidence(self.t.ctx['pages'])
        self.assertTrue(book.audit('影子运行已经证明实际到账更快。')['conflict'])
        for s in ('历史实际到账更快。','我们尚未证明影子运行能让实际到账更快。','另一笔业务已经实收680元。',
                  '影子不能证明实际到账更快。','如果影子试算通过，实际到账会不会更快？'):
            self.assertFalse(book.audit(s)['conflict'],s)


if __name__=='__main__':
    unittest.main(verbosity=2)
