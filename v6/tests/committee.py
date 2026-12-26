"""Separate project support, individual consent and approval on a single BX decision."""
import unittest
from copy import deepcopy
import contract_flow as flow
from v6.deliberate import decide
from v6.presence import annotate


class Committee(unittest.TestCase):
    def setUp(self):
        self.board = flow.make_board()
        self.seats = [dict(id=p['id'], support=p['support'], issue='ready', signal='unchanged',
                           trust=0, answerQuote='', reason='下一步只做影子验证')
                      for p in self.board['people']]
        self.proposal = dict(kind='proposal', action='沿用费控先试', boundary='不批采购', level='pilot',
                             evidence=[], resolves=[], reading='可以验证复用条件')

    def assess(self):
        return decide(self.board, 'system', self.seats, self.proposal)['code']

    def test_project_sponsor_can_reserve_specialist_consent(self):
        self.seats[1].update(issue='reserved', support=2)
        self.assertEqual(self.assess(), 'verify')
        self.board['people'][1]['powers']['system'] = 'advise'
        self.assertEqual(self.assess(), 'local')

    def test_joint_approval_is_not_a_majority_vote(self):
        self.board['people'][2]['powers']['system'] = 'approve'
        self.seats[2].update(issue='open', support=2)
        self.assertNotIn(self.assess(), ('advance', 'local'))
        self.seats[2].update(issue='ready', support=-1)
        self.assertEqual(self.assess(), 'local')

    def test_missing_authority_or_fact_conflict(self):
        self.board['people'][0]['powers']['system'] = 'advise'
        self.assertEqual(self.assess(), 'escalate')
        self.proposal['kind'] = 'conflict'
        self.assertEqual(self.assess(), 'hold')

    def test_credibility_repaired_without_forgiving_other_concerns(self):
        ctx = dict(board=self.board, prompt={'speaker':'cto', 'topic':'system'},
                   turns=[], answer='作业台直接入账')
        failed = deepcopy(self.seats)
        failed[2].update(issue='reserved', answerQuote=ctx['answer'])
        annotate(ctx, failed, {**self.proposal, 'kind':'conflict'}, True)
        self.assertEqual([p['trust'] for p in failed], [0, 0, -1])
        ctx['turns'].append(dict(prompt=ctx['prompt'], answer=ctx['answer'], result=dict(positions=failed)))
        ctx.update(prompt={'speaker':'cfo','topic':'scope'}, answer='先照办，细节以后说')
        other = deepcopy(self.seats)
        other[1].update(issue='reserved', signal='unanswered', answerQuote=ctx['answer'])
        annotate(ctx, other, self.proposal, True)
        self.assertEqual([p['trust'] for p in other], [0, -1, -1])
        ctx['turns'].append(dict(prompt=ctx['prompt'], answer=ctx['answer'], result=dict(positions=other)))
        ctx.update(answer='撤回刚才直接入账的说法，仍走原通路。')
        corrected = deepcopy(self.seats)
        annotate(ctx, corrected, {**self.proposal, 'kind':'correction','resolves':[1]}, True)
        self.assertEqual([p['trust'] for p in corrected], [0, -1, 0])
        self.assertEqual([p['support'] for p in corrected], [0, 2, -1])

    def test_repetition_is_not_new_evidence(self):
        answer = '正式付款不进入影子环境'
        ctx = dict(board=self.board, prompt=dict(speaker='cfo',topic='scope'), turns=[], answer=answer)
        first = deepcopy(self.seats)
        first[1].update(answerQuote=answer,signal='grounded')
        annotate(ctx, first, self.proposal, True)
        self.assertEqual(first[1]['trust'], 1)
        ctx['turns'].append(dict(prompt=ctx['prompt'], answer=answer, result=dict(positions=first)))
        again = deepcopy(first)
        again[0].update(support=2)
        ctx['answer'] += '。'
        annotate(ctx, again, self.proposal, True)
        self.assertEqual([p['support'] for p in again], [0, 2, -1])
        self.assertEqual([p['trust'] for p in again], [0, 1, 0])


if __name__ == '__main__':
    unittest.main(verbosity=2)
