"""Structural regression only. No external requests or meeting fixtures."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v6 import continuity
from v6.agents import Forum


def prompt(text, refs):
    return dict(speaker='a', text=text, refs=refs, topic='scope',
                basisMethod='local', reason='not-for-another-seat')


class Continuity(unittest.TestCase):
    def setUp(self):
        self.ctx = dict(
            purpose='planning', activePage=2, goal='session', manual=None,
            turns=[dict(prompt=prompt('q0',[1]),answer='a0'),
                   dict(prompt=prompt('q1',[3]),answer='a1')],
            prompt=prompt('q2',[1]),answer='a2. except A! not B',
        )

    def test_preserve_corrected_wording_and_separate_links(self):
        c = deepcopy(self.ctx)
        thread = continuity.Thread.read(c)
        c['prompt']['refs'].clear()
        self.assertEqual(thread.now.cited, (1,))
        self.assertEqual(thread.now.consultant, self.ctx['answer'])
        self.assertEqual(thread.visible, 2)
        self.assertEqual(thread.prior[-1].consultant, 'a1')
        self.assertEqual(thread.now.intervention, 'q2')
        self.assertEqual(thread.pointers()['lastAnswerTurn'], 2)
        self.assertNotIn('not-for-another-seat', str(thread))

    def test_record_is_not_a_speaker(self):
        self.ctx['turns'][0]['prompt']['basisMethod'] = 'record'
        self.ctx['prompt']['basisMethod'] = 'record'
        thread = continuity.Thread.read(self.ctx)
        self.assertIsNone(thread.prior[0].office)
        self.assertEqual(thread.prior[0].consultant, 'a0')
        self.assertFalse(thread.now.intervention)
        self.assertFalse(thread.now.cited)

    def test_same_heading_does_not_admit_other_row(self):
        pages = [dict(p=2,kind='text',text='alpha-beta · gamma-delta'),
                 dict(p=1,kind='hidden',text='alpha-beta-gamma')]
        t = continuity.Thread.read(dict(self.ctx,answer='alpha'))
        self.assertEqual(continuity.passages(pages,t,'alpha'),
                         [dict(p=2,quote='alpha-beta')])

    def test_shift_is_possible_but_novelty_does_not_buy_the_floor(self):
        f = object.__new__(Forum)
        f.ctx = self.ctx
        f.public, f.floor, f.prior = [], self.ctx['prompt'], {}
        f.speaker, f.topic = 'a', 'scope'
        f.proof = type('Proof', (), {'blocked':False})()
        f.people = {k:dict(focus=['scope','value'],influence={'scope':2,'value':2})
                    for k in ('a','b')}
        bids = {k:dict(question=k, intervention=mode, revisit='', decisive=False,
                       topic=topic) for k,mode,topic in
                [('b','shift','value'), ('a','pursue','scope')]}
        self.assertEqual(f.floor_order(bids),'a')
        bids['b']['decisive'] = True
        self.assertEqual(f.floor_order(bids),'b')

    def test_reader_uses_public_transcript_and_one_office(self):
        t = continuity.Thread.read(self.ctx)
        pages = [dict(p=2,kind='text',text='a2. except A! not B')]
        board = [dict(id=k,title=k,interests=k,boundary='boundary-'+k,
                      powers={'scope':'advise'}) for k in ['a','b']]
        calls = []
        def infer(k, instruction, data, fields):
            calls.append(k)
            self.assertIn(t.now.consultant, data)
            self.assertNotIn('not-for-another-seat', data)
            if k is None:
                self.assertIn('q2',data)
                return {'当前业务对象':'A','最新提议':'a2','限定或排除':'not B',
                        '需要权衡的事':'x','接话':'a','议题':'topic'}
            self.assertNotIn('boundary-b', data)
            self.assertNotIn('q2', data)
            self.assertIn('a1', data)
            self.assertIsNone(fields)
            return 'utterance'
        result = continuity.respond(t,board,[dict(id='a',support=0)],
                                    [dict(id='scope',title='topic')],pages,infer)
        self.assertEqual(calls, [None,'a'])
        self.assertEqual(result['speaker'],'a')
        self.assertEqual(result['refs'],[2])
        self.assertFalse({'decision','trust','support'} & result.keys())


if __name__ == '__main__':
    unittest.main()
