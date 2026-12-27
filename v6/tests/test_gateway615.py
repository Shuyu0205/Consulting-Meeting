"""Offline checks of the full 6.15 app through simulated provider HTTP responses."""
import asyncio
import unittest
import httpx
from copy import deepcopy
from experiments.fake_provider615 import Fake,synthetic
from experiments.council_receipts import INTRO,THANKS,MAIN,FIRST
from v6.studio615 import app_for

class Gateway(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.fake=self.enterContext(Fake().isolated())
        self.case=synthetic()
        app=app_for({self.case['id']:self.case},gateway=self.fake,official=True)
        self.c=await self.enterAsyncContext(httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                 base_url='http://localhost',headers={'x-contra':'615'}))
        res=await self.c.get('/api/catalog')
        self.assertNotIn('fixture-only-',res.text)
        self.assertEqual(res.json()['models'],[])
        self.assertTrue(res.json()['externalInference'])
        first,second=res.json()['providers']
        for item in [first,second]:item.pop('configured')
        self.default=dict(first,model='gpt-test')
        self.other=dict(second,model='partner-test')
        self.t=dict(engine=self.default,seatModels={'F':self.other})
        self.op=dict(model='remote',case=self.case['id'],board=self.case['board'],purpose='planning',goal='虚构巡展，讨论首站安排。')
        self.sid=(await self.post('open',self.op))['session']
        self.body=dict(session=self.sid,model='remote',answer=INTRO,seq=1,page=3,lane='opening',targets=self.t)
        self.grant=dict(session=self.sid,enabled=True,confirmBilling=True,targets=self.t)
        self.assertFalse(self.fake.trace)

    async def post(self,path,data,code=200):
        r=await self.c.post('/api/'+path,json=data)
        self.assertEqual(r.status_code,code,r.text[:220])
        self.assertNotIn('fixture-only-',r.text)
        return r.json()

    async def run_turn(self,**kwargs):
        resp=await self.post('turn',{**self.body,**kwargs})
        for _ in range(150):
            r=(await self.c.get('/api/job/'+resp['job'])).json()
            if r['state']!='running':return r
            await asyncio.sleep(.02)
        self.fail('job did not finish')

    async def test_consent(self):
        await self.post('turn',self.body,403)
        await self.post('open',dict(self.op,model='q35'),422)
        await self.post('permission',dict(self.grant,confirmBilling=False),403)
        wrong=dict(engine=dict(self.other,credential=self.default['credential']))
        await self.post('permission',dict(self.grant,targets=wrong),403)
        a=await self.post('permission',self.grant)
        self.body.update(releaseToken=a['token'])
        await self.post('turn',dict(self.body,targets=dict(engine=self.other)),403)
        s2=(await self.post('open',self.op))['session']
        await self.post('turn',dict(self.body,session=s2),403)
        await self.post('permission',dict(session=self.sid,enabled=False))
        await self.post('turn',self.body,403)
        self.assertFalse(self.fake.trace)

    async def test_models(self):
        await self.post('probe',dict(engine=self.default),403)
        await self.post('models',dict(self.default,base=self.other['base']),403)
        for m in (self.default,self.other):
            r=await self.post('models',m)
            self.assertIn(m['model'],r['models'])
            r=await self.post('probe',dict(engine=m,confirmBilling=True))
            self.assertEqual(r['actual'],m['model'])
        self.assertEqual([t['phase'] for t in self.fake.trace],['list','probe']*2)

    async def test_switch(self):
        self.body.update(releaseToken=(await self.post('permission',self.grant))['token'])
        resp=await self.run_turn()
        self.assertEqual(resp['state'],'done',resp.get('detail'))
        r=resp['result']
        self.assertEqual(r['text'],FIRST)
        self.assertEqual(len(r['inference']),10)
        self.assertTrue(all(c['actual']==('partner-test' if c['seat']=='F' else 'gpt-test') for c in r['inference']))
        self.assertEqual(len(self.fake.trace),10)
        t2=dict(engine=dict(self.default,model='gpt-meeting'))
        token=(await self.post('permission',dict(self.grant,targets=t2)))['token']
        await self.post('turn',dict(self.body,seq=2,answer=THANKS,lane='aside',asideSeat='T',heardAside=True,replyTo=1),403)
        self.body.update(targets=t2,releaseToken=token,seq=2,answer=THANKS,lane='aside',asideSeat='T',heardAside=True,replyTo=1)
        second=await self.run_turn()
        self.assertEqual(second['state'],'done',second.get('detail'))
        self.assertEqual(len(self.fake.trace),17)
        self.assertTrue(all(c['model']=='gpt-meeting' for c in self.fake.trace[10:]))
        self.assertEqual(len((await self.c.get('/api/state/'+self.sid)).json()['results']),2)

    async def test_no_fallback(self):
        self.body.update(releaseToken=(await self.post('permission',self.grant))['token'])
        self.fake.error='rate'
        err=await self.run_turn()
        self.assertEqual(err['state'],'failed')
        self.assertIn('429',err['detail'])
        self.assertLessEqual(len(self.fake.trace),3)
        await self.post('turn',self.body,403)
        self.body.update(releaseToken=(await self.post('permission',self.grant))['token'])
        self.fake.error='drift'
        err=await self.run_turn()
        self.assertEqual(err['state'],'failed')
        self.assertIn('不一致',err['detail'])
        self.assertEqual((await self.c.get('/api/state/'+self.sid)).json()['results'],[])
