"""Offline contracts, never semantic acceptance or estimated user accuracy."""
from copy import deepcopy
import asyncio
from dataclasses import replace
from pathlib import Path
import json
import unittest
from unittest.mock import patch

import httpx
from v6.desk_host import app_for
from v6.workroom import Workroom, slices, line_bank
from v6.floor612 import Offer,allocate
from v6.local_room import signature

def bid(k,**kw):
    base=Offer(k,'工程样句'+k,'open','comment','direct','choice','取舍'+k,
               ownership='responsible',evidence=('1',),ref='1')
    return replace(base,**kw)

class FloorTests(unittest.TestCase):
    def test_direct_precedes_related_and_authority_unavailable(self):
        m=bid('M',fit='related')
        f=bid('F',ownership='contributor')
        self.assertEqual(allocate([f,m])['selected'],'F')
        self.assertEqual(allocate([m,f])['selected'],'F')
        self.assertFalse({'power','title','support','influence'} & set(Offer.__annotations__))
    def test_tie_no_claim_of_superiority(self):
        pool=[bid(k) for k in 'MFT']
        a=allocate(pool,ticket='one')
        b=allocate([replace(c,speech=c.speech+'文字变化') for c in pool[::-1]],ticket='one')
        self.assertEqual(a['selected'],b['selected'])
        self.assertEqual(set(a['tied']),set('MFT'))
    def test_distinct_optional_secondary_contribution(self):
        a=bid('a')
        b=bid('b',fit='related',addition=True,effect='condition',evidence=('2',))
        self.assertIsNone(allocate([a,b],supplement=True)['extra'])
        pair=allocate([a,replace(b,ref='2')],supplement=True)
        self.assertEqual((pair['selected'],pair['extra']),('a','b'))
        self.assertIsNone(allocate([replace(a,act='close'),replace(b,ref='2')],supplement=True)['extra'])
    def test_blocked_has_no_outcome(self):
        bad=allocate([bid('a',issue='outside'),bid('b',gate='越权')])
        self.assertIsNone(bad['selected'])
        self.assertEqual(bad['eligible'],[])
    def test_exact_echo_needs_a_new_referent_and_attestation(self):
        a=bid('a')
        self.assertIsNone(allocate([a],[a.speech])['selected'])
        self.assertEqual('a',allocate([replace(a,new_basis=True)],[a.speech])['selected'])
    def test_condition_inside_the_bound_sentence(self):
        s='保留方案甲，条件满足时才考虑乙。'
        vals=dict(slices(2,line_bank(s)))
        ref=vals['2.1.2']
        self.assertEqual(s,ref['enclosing'])
        self.assertEqual(s[slice(*ref['at'])],ref['quote'])

class Fake:
    """Different, deterministic opinions exercise the transport, not the model."""
    def __init__(self):
        self.events=[]
        self.bad=None
        self.pause=asyncio.Event()
        self.pause.set()
    async def ready(self,key):
        return self.bad!='offline'
    async def infer(self,key,phase,q):
        self.events.append((key,phase,deepcopy(q['data'])))
        await self.pause.wait()
        if self.bad==phase:
            raise RuntimeError('cut')
        schema=q['schema']['properties']
        value={k:v['enum'][0] if 'enum' in v else '工程占位。' for k,v in schema.items()}
        if phase=="read":
            value['关联']='2'
            value['主张']='预读'+q['data']['本席']['本职']
        if phase=="seat":
            i=q["data"]["我的目标"]["本职"]
            value.update(本职判断='席位记忆'+i,发言='已提交的发言'+i+q['data']['顾问本轮原句']['1'])
            if i=="甲":value.update(单项="保留",顾问信任="受损",全案立场="更质疑")
            if i=="丙":value.update(单项="接受",顾问信任="增加",全案立场="更支持")
        if phase=="check":
            i=q['data']['岗位']['本职']
            if i=="甲":value.update(变化依据="无据承诺",全案变化有据="否",贡献="独立补充")
            if i=="丙":value.update(变化依据="新增依据",全案变化有据="是")
            if i=="乙":value.update(权限="越权")
        return dict(model=key+'-612' if self.bad!='identity' else 'different',
                    hash=signature(q),result=value)

class Service(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.runtime=Fake()
        self.out=[]
        contents=json.loads((Path(__file__).resolve().parents[1]/'cases612.json').read_text())
        app=app_for(contents,runtime=self.runtime,observe=lambda *a:self.out.append(a))
        self.c=httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://localhost',
                    headers={'x-contra':'612'})
        item=(await self.c.get('/api/catalog')).json()['cases'][0]
        b=item['board']
        for person,name in zip(b['people'],'甲乙丙'):
            person.update(title=name,support=0)
            person['powers']['value']='approve'
        request=dict(case=item['id'],goal='只讨论方案取舍',board=b,purpose='alignment',model='q35')
        self.start=request
        self.sid=(await self.c.post('/api/open',json=request)).json()['session']
    async def asyncTearDown(self):
        await self.c.aclose()
    async def begin(self,seq=1,model='q35',msg='顾问说明。'):
        return await self.c.post('/api/turn',json=dict(session=self.sid,page=2,seq=seq,model=model,answer=msg))
    async def finish(self,response):
        j=response.json()['job']
        for i in range(90):
            d=(await self.c.get('/api/job/'+j)).json()
            if d['state']!='running':return d
            await asyncio.sleep(.01)
        self.fail('hung job')
    async def state(self):
        return (await self.c.get('/api/state/'+self.sid)).json()
    async def test_switch_atomicity_and_isolation(self):
        one=await self.finish(await self.begin())
        self.assertEqual(one['state'],'done')
        self.assertEqual(one['completed'],10)
        first=one['result']
        self.assertEqual(first['speaker'],'T')
        self.assertEqual(first['permission'],'feedback_only')
        self.assertNotIn('已提交的发言乙',str(first))
        a,b,c=first['positions']
        self.assertEqual([a['trust'],a['support'],a['issue']],[-1,0,'reserved'])
        self.assertEqual([c['trust'],c['support'],c['issue']],[1,1,'ready'])
        self.assertFalse(b['assessed'])
        self.assertEqual(a['id'],'M')
        self.assertFalse(self.out[0][1]['votes']['M']['spoken'])
        self.runtime.events.clear()
        two=await self.finish(await self.begin(2,'q3','补充依据。'))
        self.assertEqual(two['completed'],7)
        events=self.runtime.events
        self.assertEqual([p for k,p,d in events],['plan']+['seat']*3+['check']*3)
        self.assertTrue(all(k=='q3' for k,p,d in events))
        for _,phase,data in events:
            if phase=='seat':
                name=data['我的目标']['本职']
                self.assertIn('预读'+name,str(data))
                self.assertNotIn('已提交的发言',str(data))
                self.assertTrue(all('席位记忆'+k not in str(data) for k in set('甲乙丙')-{name}))
            if phase=='check':
                self.assertIn(first['text'],str(data))
        records=(await self.state())['results']
        self.assertEqual(records[0],first)
        self.assertEqual([r['model'] for r in records],['q35','q3'])
    async def test_abort_conflict_retry(self):
        self.runtime.pause.clear()
        token=(await self.begin()).json()['job']
        self.assertEqual((await self.begin()).status_code,409)
        self.assertEqual((await self.state())['job'],token)
        d=(await self.c.post('/api/cancel',json={'job':token})).json()
        self.assertEqual(d['state'],'cancelled')
        self.runtime.pause.set()
        self.assertEqual((await self.state())['results'],[])
        r=await self.finish(await self.begin())
        self.assertEqual(r['completed'],10)
        self.assertEqual((await self.begin()).status_code,409)
        self.assertEqual(len(self.out),1)
    async def test_late_failure_and_wrong_model_never_commit(self):
        first=await self.finish(await self.begin())
        for fault in ('check','identity','offline'):
            self.runtime.bad=fault
            r=await self.finish(await self.begin(2,'q3','保留草稿。'))
            self.assertEqual(r['state'],'failed')
            self.assertEqual((await self.state())['results'],[first['result']])
        self.runtime.bad=None
        self.assertEqual((await self.finish(await self.begin(2,'q3','保留草稿。')))['state'],'done')
    async def test_unsupported_modes_no_access(self):
        self.assertEqual((await self.begin(model='paid')).status_code,422)
        self.assertEqual((await self.begin(msg=' ')).status_code,422)
        self.assertEqual((await self.c.post('/api/open',json=dict(self.start,url="untrusted"))).status_code,422)
        self.assertEqual((await self.c.get('/api/catalog',headers={'host':'notlocalhost'})).status_code,403)
        self.assertEqual((await self.c.get('/v612/app.js')).status_code,404)
        self.assertEqual(self.runtime.events,[])

if __name__=='__main__':
    unittest.main()
