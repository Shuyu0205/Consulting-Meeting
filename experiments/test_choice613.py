"""Mechanical invariants only. No language model or actual management score."""
import json
import unittest
from copy import deepcopy
from pathlib import Path
import httpx
from v6.choice613 import (ChoiceRoom, Evidence, go_public, report_eligible,
                         publish, clauses, token)
from v6.schema import Context
from v6.local_room import signature
from v6.studio613 import app_for

lib=json.loads((Path(__file__).resolve().parents[1]/'cases612.json').read_bytes())
def setup():
    c=Context.model_validate(json.loads((Path(__file__).resolve().parents[1]/'ab613'/'context.json').read_bytes()))
    for n,p in enumerate(c.pages,1):
        p.title='页'+str(n)
        p.text=f'这是第{n}页的假设。第{n}页另有适用条件。'
    return c

class Controlled:
    """Human labels to exercise the mechanism. Never use to grade the product."""
    def __init__(self):
        self.events=[]
        self.move={}
        self.views={}
        self.assess={}
        self.fail=None
    async def ready(self,key):
        return True
    async def infer(self,key,phase,q):
        data=q['data']
        names={p['title']:p['id'] for p in lib['X']['board']['people']}
        title=data.get('席位')or data.get('本席',{}).get('本职')
        value=await self.ask(phase,names.get(title,''),q)
        return dict(model=key+'-612',hash=signature(q),result=value)
    async def ask(self,phase,k,q):
        self.events.append((phase,k,deepcopy(q)))
        if phase==self.fail:raise RuntimeError('cut')
        props=q['schema']['properties']
        value={field:v['enum'][0] if 'enum' in v else '工程占位。' for field,v in props.items()}
        if phase=='plan':
            value.update(现行条件='无',承接='另议',变化='新提')
            value.update(self.move)
        if phase=='read':
            value['主张']='预读席位'+k
        if phase=='seat':
            value.update(本职判断='独立判断'+k,行为='主张',发言='模拟发言'+k+'。',单项='接受')
            value.update(self.views.get(k,{}))
        if phase=='check':
            value.update(理由='有限反馈',必要前提='无需另引',变化依据='仅局部',角色='主责' if k=='F' else '关联')
            value.update(self.assess.get(k,{}))
        for key,v in props.items():
            if 'enum'in v:assert value[key] in v['enum'],(key,value[key])
        return value

class Structure(unittest.TestCase):
    def test_retrieve_across_long_material_in_document_order(self):
        index=Evidence([dict(p=n,text=f'第{n}页概述。'+('若将维护放在本季，交付将延期。下一季可以错开。'if n==53 else '此前已有其他安排。'))for n in range(1,61)])
        window=index.window(['维护放在本季，交付将延期'],count=5)
        self.assertIn('P53.2',window)
        self.assertIn('P53.3',window)
        self.assertLess(list(window).index('P53.2'),list(window).index('P53.3'))
    def test_cutoff_and_natural_end(self):
        self.assertTrue(go_public('第一句结束。第二句只到'))
        self.assertTrue(go_public('先按原来的安排，'))
        self.assertFalse(go_public('这一点我保留意见'))
        self.assertFalse(go_public('这些我同意。'))
        self.assertTrue(go_public('这些我同意。',['这些我同意。']))
    def test_check_targets_each_visible_statement(self):
        bid=dict(发言='我同意。原定期限没有变化。',行为='主张')
        self.assertEqual(list(clauses(bid['发言'])[0]),['1','2'])
        check=dict(权限='只反馈',句1='本席取舍')
        self.assertEqual(report_eligible(bid,check,[]),'未核领导原句')
        check.update(句2='条件不成立')
        self.assertEqual(report_eligible(bid,check,[]),'条件不成立')

class Cycle(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.f=Controlled()
        self.room=ChoiceRoom(setup())
        await self.room.read_all(self.f.ask)
    async def turn(self,msg='建议先做第一项。'):
        return await self.room.advance(dict(answer=msg,page=1),self.f.ask)
    async def test_shared_choice_is_not_a_shared_opinion(self):
        a=await self.turn()
        frames=[q['data']['当轮'] for phase,k,q in self.f.events if phase in ('seat','check')]
        self.assertEqual(len(frames),6)
        self.assertEqual(len(set(map(token,frames))),1)
        self.assertEqual(frames[0]['选择号'],publish(a)['decision']['id'])
        self.assertEqual(frames[0]['顾问现在说'],publish(a)['decision']['current'])
        for stage,k,q in self.f.events:
            if stage=='seat':
                self.assertFalse(any(x in str(q) for x in ('模拟发言','独立判断')))
                self.assertIn('预读席位'+k,str(q))
            if stage=='check':
                self.assertEqual(q['data']['待核原话'],a['rawBids'][k]['发言'])
                self.assertFalse(any('模拟发言'+other in str(q)for other in self.room.offices if other!=k))
                self.assertEqual(list(q['data']['领导原句'].values()),[a['rawBids'][k]['发言']])
    async def test_transport_and_original_locator_never_rewritten(self):
        store={}
        def originals(k):
            return {'依据':'P1.1','关联':'P1.1'}
        async def transport(phase,k,q):
            v=await self.f.ask(phase,k,q)
            if phase=='seat':store[k]=v
            return v
        self.f.assess['F']=dict(事实依据='P3.1',必要前提='P2.2')
        row=await self.room.advance(dict(answer='本轮建议。',page=1),transport)
        for k in self.room.offices:
            self.assertEqual(store[k],row['rawBids'][k])
            for key,val in originals(k).items():
                self.assertEqual(store[k][key],val)
        self.assertEqual(row['views']['F']['依据'],'P3.1')
        self.assertEqual(row['views']['F']['关联'],'P2.2')
        self.assertEqual(row['verification']['F']['cited'],['P1.1'])
        self.assertEqual(publish(row)['refs'],[3,2])
        self.assertEqual(store,self.room.sealed)

    async def test_exact_repetition_isnt_a_fresh_choice(self):
        await self.turn('请先讨论第一项。')
        self.f.views['M']=dict(行为='听取',发言='')
        self.f.views['T']=dict(行为='听取',发言='')
        a=await self.turn('我说的仍然是第一项。')
        self.assertFalse(a['speaker'])
        self.assertFalse(publish(a)['advisorClosing'])
        self.assertFalse(a['votes']['F']['assessed'])
        self.assertIn('已公开',a['exclusions']['F'])

    async def test_resolved_scope_no_old_question_and_new_condition(self):
        self.f.views['F']=dict(发言='同意保留第一项。',行为='收束')
        self.f.assess['F']=dict(推进='确认边界')
        a=await self.turn()
        self.assertEqual(a['floor']['phase'],'wrap')
        self.f.move=dict(会谈意图='结束反馈',承接='D1')
        self.f.views['F']=dict(发言='第一项也要讨论吗？',行为='质疑')
        self.f.assess['F']=dict(推进='重复旧议')
        self.f.assess['M']=dict(命题='未证实')
        self.f.assess['T']=dict(权限='越权')
        b=await self.turn('反馈到这里。')
        self.assertFalse(b['speaker'])
        self.assertTrue(b['advisorClosing'])
        self.f.move=dict(变化='新增条件',承接='D1')
        self.f.views['F']=dict(发言='有新情况，原取舍还适用吗？',行为='质疑')
        self.f.assess['F']=dict(推进='新事实改变取舍')
        c=await self.turn('我再补充一项前提。')
        self.assertEqual(c['speaker'],'F')
        self.assertEqual(c['floor']['phase'],'discussion')
        self.assertFalse(publish(c)['advisorClosing'])
    async def test_fresh_source_is_explicitly_attested(self):
        self.f.assess['F']=dict(事实依据='P3.1',必要前提='P1.1')
        a=await self.turn()
        self.assertEqual(a['speaker'],'F')
        self.assertEqual(a['evidenceMerge']['F']['added'],['P3.1'])
        self.assertEqual(publish(a)['refs'],[3,1])
        self.assertEqual(a['rawBids']['F']['依据'],'P1.1')
    async def test_retrieval_alone_never_confirms(self):
        self.f.assess={k:dict(事实依据='缺证')for k in self.room.offices}
        a=await self.turn()
        result=publish(a)
        self.assertFalse(result['refs'])
        self.assertFalse(result['basis'])
        self.assertTrue(result['decision']['anchors'])
        self.assertFalse(any(z['assessed']for z in a['positions']))
    async def test_wrong_page_inside_spoken_words_and_overreach(self):
        self.f.views['F']=dict(发言='依照 P3.1 我同意。')
        self.f.assess['M']=dict(权限='越权')
        a=await self.turn()
        self.assertEqual(a['speaker'],'T')
        self.assertIn('引文',a['exclusions']['F'])
        self.assertIn('授权',a['exclusions']['M'])
        self.assertFalse(a['votes']['M']['assessed'])
    async def test_no_inheritance_from_retired_target(self):
        self.f.move=dict(现行条件='1')
        await self.turn('保留甲条件，增加乙安排。')
        self.f.move=dict(承接='D1',变化='撤回',现行句='2',变动句='1',失效片段='1.1.2',仍有效片段='1.1.1')
        self.f.views={k:dict(发言='更新的意见'+k+'。')for k in self.room.offices}
        a=await self.turn('我撤回乙。甲继续。')
        self.assertTrue(a['event']['linked'])
        self.assertEqual(a['choice']['retired'],'增加乙安排')
        self.assertEqual(a['choice']['surviving'],{'1.1.1':'保留甲条件'})
        self.assertNotIn('1.1.2',self.room.old_refs())
        self.assertEqual(a['decisionInput']['待核的旧句变动']['旧句'],'保留甲条件，增加乙安排。')
        self.assertNotIn('模拟发言',str(self.f.events[-1][2]['data']))
        self.f.move=dict(承接='D1',变化='延续')
        z=await self.turn('仍按甲。')
        self.assertNotIn('增加乙安排',str(z['decisionInput']))
    async def test_same_sentence_keeps_live_condition_and_feedback_close(self):
        self.f.move=dict(现行条件='1')
        await self.turn('保留约束甲，另加选项乙。')
        self.f.move=dict(承接='D1',现行句='1',变动句='2.1.1',变化='撤回',失效片段='1.1.2',
                        仍有效片段='1.1.1',现行条件='1',会谈意图='结束反馈')
        self.f.views={k:dict(行为='听取',发言='')for k in self.room.offices}
        a=await self.turn('我撤回乙，甲不变。今天到这里。')
        self.assertTrue(a['event']['linked'])
        self.assertTrue(publish(a)['advisorClosing'])
        self.assertEqual(a['event']['delta'],'我撤回乙')
        self.assertNotIn('2.1.1',self.room.old_refs())
        self.assertNotIn('1.1.2',self.room.old_refs())
        self.assertIn('甲不变',a['choice']['surviving'].values())
        self.assertNotIn('我撤回乙',a['choice']['surviving'].values())
        self.assertFalse(a['floor']['speaker'])

    async def test_disputed_withdrawal_cannot_mutate_or_reopen(self):
        await self.turn()
        self.f.move=dict(承接='D1',变化='撤回',现行句='仅撤回',变动句='1',失效片段='1.1.1')
        self.f.assess['T']=dict(变动核对='不确定')
        self.f.views={k:dict(发言='修正建议'+k+'。')for k in self.room.offices}
        a=await self.turn('撤回前一项。')
        self.assertFalse(a['speaker'])
        self.assertEqual(a['event']['status'],'更新对象待核')
        self.assertIn('1.1.1',self.room.old_refs())
        self.assertFalse(a['choice']['retired'])
    async def test_closing_and_listening_are_distinct(self):
        self.f.move=dict(会谈意图='结束反馈')
        self.f.views['F']=dict(行为='收束',发言='同意这样修订。')
        self.f.assess['F']=dict(推进='确认边界')
        a=await self.turn('只收意见，今天到这里。')
        self.assertEqual(a['floor']['phase'],'wrap')
        self.f.views={k:dict(行为='听取',发言='')for k in self.room.offices}
        b=await self.turn('我记下了。')
        self.assertIsNone(b['speaker'])
        self.assertEqual(b['kind'],'listen')
        self.assertTrue(publish(b)['advisorClosing'])
        self.assertEqual(b['permission'],'feedback_only')
    async def test_failure_never_commits_and_no_stale_memory(self):
        await self.turn()
        old=deepcopy(self.room.log)
        self.f.fail='check'
        with self.assertRaises(Exception):
            await self.turn('尚未处理。')
        self.assertEqual(self.room.log,old)
        self.assertFalse(self.room.ctx['answer'])

class Surface(unittest.IsolatedAsyncioTestCase):
    async def test_application_origin_and_model_isolation(self):
        app=app_for(lib,runtime=Controlled(),preview_host='owner.invalid')
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://localhost')as c:
            self.assertEqual((await c.get('/api/catalog',headers={'host':'owner.invalid'})).status_code,200)
            self.assertEqual((await c.get('/api/catalog',headers={'host':'other.invalid'})).status_code,403)
            self.assertEqual((await c.get('/api/catalog',headers={'sec-fetch-site':'cross-site'})).status_code,403)
            self.assertEqual((await c.post('/api/import',content=b'bad')).status_code,403)
            self.assertEqual((await c.post('/api/open',headers={'x-contra':'613'},json={'model':'remote'})).status_code,422)
            self.assertEqual((await c.get('/v612/')).status_code,404)
            self.assertEqual((await c.get('/.env')).status_code,404)
