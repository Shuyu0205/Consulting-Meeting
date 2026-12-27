"""Exercise production endpoints through an in-process transport with recorded inputs."""
import asyncio
import json
import unittest
from copy import deepcopy
import httpx
from v6.studio615 import app_for
from v6.studio614 import app_for as prior_app
from v6.tests.test_context614 import synthetic, Frozen, OPEN, MAIN as LEGACY_MAIN, ASIDE
from experiments.council_receipts import (Receipts, INTRO, THANKS, MAIN, SUPPORT, OPPOSE,
                                           FIRST, INTERRUPT, CHANGE, CAUTION, HOLD)


class Session:
    def __init__(self,n=5,*,mode='support',legacy=False,receipts=None,append=()):
        sample=synthetic()
        sample["pages"].extend(append)
        board=sample['board']
        for i in range(1,n-2):
            authority='consent' if i==2 else 'advise'
            p=deepcopy(board['people'][2])
            p.update(id='S'+str(i),name='专业岗位'+str(i),title='专业岗位'+str(i),
                     support=1 if i==2 else 0,interests=f'独立经营视角{i}',boundary=f'专业责任{i}')
            p['powers']['staffing']=authority
            board['people'].append(p)
            board['relations'].append({'from':p['id'],'to':'M','type':'汇报','note':'提供排期意见'})
        self.input=dict(case=sample['id'],purpose='alignment',model='q35',board=board,totalMinutes=54,openingMinutes=4,
                        **{x:sample[x] for x in ('goal','constraint','outcome')})
        self.fixture=receipts or Receipts(mode)
        if hasattr(self.fixture,'register'):self.fixture.register(board)
        self.audit=[]
        app=(prior_app if legacy else app_for)({sample['id']:sample},runtime=self.fixture,
                observe=lambda *args:self.audit.append(deepcopy(args)))
        self.c=httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://localhost',
                                 headers={'X-Contra':'614' if legacy else '615'})
        self.seq=1

    async def __aenter__(self):
        res=await self.c.post('/api/open',json=self.input)
        assert res.status_code==200,res.text
        self.sid=res.json()['session']
        return self

    async def __aexit__(self,*args):
        await self.c.aclose()

    async def play(self,answer,lane='opening',**opts):
        body=dict(answer=answer,model='q35',page=3,session=self.sid,seq=self.seq,lane=lane,**opts)
        res=await self.c.post('/api/turn',json=body)
        assert res.status_code==200, res.text
        for _ in range(250):
            msg=(await self.c.get('/api/job/'+res.json()['job'])).json()
            if msg['state']!='running':break
            await asyncio.sleep(.008)
        assert msg['state']=='done',msg
        assert msg['completed']==msg['total']==len(self.audit[-1][2])
        self.seq+=1
        return msg['result']


def comparison(row):
    return {k:row[k] for k in ('speaker','text','permission','positions','basis','decision','phase','refs')}


class Check(unittest.IsolatedAsyncioTestCase):
    async def test_three_handling(self):
        async with Session(3,legacy=True,receipts=Frozen()) as a,Session(3,receipts=Frozen()) as b:
            for answer,lane,step,opts in [(OPEN,'opening','offer',{}),(ASIDE,'aside','reframe',dict(asideSeat='T',replyTo=1)),(LEGACY_MAIN,'main','close',dict(replyTo=1))]:
                a.fixture.step=b.fixture.step=step
                left,right=await a.play(answer,lane,**opts),await b.play(answer,lane,**opts)
                right['decision'].pop('alignments')
                self.assertEqual(comparison(left),comparison(right))
                self.assertEqual(left.get('resume'),right.get('resume'))
                for q in right['reactions']:q.pop('link',None)
                self.assertEqual(left['reactions'],right['reactions'])
                for field in ('exclusions','eligible','choice','ledger','votes'):
                    self.assertEqual(a.audit[-1][1][field],b.audit[-1][1][field])
                for old,new in zip(a.audit[-1][2],b.audit[-1][2],strict=True):
                    self.assertEqual(old['request']['instructions'],new['request']['instructions'])
                    for k,v in old['request']['data'].items():
                        self.assertEqual(v,new['request']['data'][k])
                    for k,v in old['request']['schema']['properties'].items():
                        self.assertEqual(v,new['request']['schema']['properties'][k])

    async def test_3_to_8(self):
        for n in range(3,9):
            with self.subTest(n=n):
                async with Session(n) as s:
                    a=await s.play(INTRO)
                    self.assertEqual(a['text'],FIRST)
                    self.assertEqual([i['text'] for i in a['reactions']],[SUPPORT,INTERRUPT])
                    self.assertEqual(len(a['positions']),n)
                    self.assertLessEqual(s.fixture.peak,3)
                    self.assertEqual(len(s.fixture.calls),3*n+1)
                    for phase in ('read','seat','check'):
                        seats=[seat for _,ph,seat,_ in s.fixture.calls if ph==phase]
                        self.assertEqual(set(seats),set(s.fixture.names.values()))
                        self.assertEqual(len(seats),n)
                    for _,phase,seat,q in s.fixture.calls:
                        data=q['data']
                        self.assertEqual(data['会议约定']['审议目标'],s.input['goal'])
                        if phase=='read':
                            self.assertEqual(data['顾问开场原话'],INTRO)
                            self.assertIn('P4.5',data['材料原文'])
                            if seat.startswith('S'):
                                self.assertTrue(data['本席']['关联'])
                                self.assertEqual(data['本席']['边界'],'专业责任'+seat[1:])
                        if phase=='seat':
                            self.assertNotIn(SUPPORT,str(q))
                            self.assertNotIn(INTERRUPT,str(q))
                    result=await s.play(THANKS,'aside',replyTo=1,asideSeat='T',pickup=1)
                    self.assertEqual(result['resume']['kind'],'reframe')
                    self.assertEqual(result['text'],CHANGE)
                    self.assertEqual(result['reactions'][0]['text'],CAUTION)
                    self.assertEqual(result['reactions'][0]['link']['target'],'M')
                    self.assertEqual(result['link']['target'],s.fixture.helper)
                    positions={a['id']:a for a in result['positions']}
                    self.assertEqual(positions['M']['issue'],'ready')
                    self.assertEqual(positions['M']['trust'],0)
                    self.assertEqual(positions['M']['influencedBy']['text'],SUPPORT)
                    self.assertEqual(positions['T']['issue'],'reserved')
                    self.assertEqual(positions['T']['trust'],1)
                    if n>=4:
                        self.assertEqual(positions['S1']['influencedBy']['text'],SUPPORT)
                        self.assertEqual(positions['S1']['trust'],0)
                    for call in s.audit[-1][2]:
                        self.assertEqual(call['request']['data']['发言关系']['顾问明确承接的公开意见']['原话'],SUPPORT)
                    end=await s.play(MAIN,'main',replyTo=1,pickup=2)
                    self.assertEqual(end['phase'],'wrap')
                    self.assertEqual(end['permission'],'feedback_only')
                    self.assertTrue(all(z['assent']=='not_requested' for z in end['positions']))
                    self.assertFalse(end['reactions'])

    async def test_changed_peer_and_silence(self):
        for mode in ('opposite','invalid','misquote','silent','over'):
            with self.subTest(mode=mode):
                async with Session(5,mode=mode) as s:
                    a=await s.play(INTRO)
                    if mode=='opposite':
                        self.assertEqual(a['reactions'][0]['text'],OPPOSE)
                        self.assertEqual(a['reactions'][0]['link']['kind'],'反对')
                    else:
                        self.assertEqual([x['kind'] for x in a['reactions']],['interrupt'])
                        invalid=await s.c.post('/api/turn',json=dict(session=s.sid,seq=2,model='q35',
                            lane='aside',answer=THANKS,replyTo=1,asideSeat='T',pickup=1,page=4))
                        self.assertEqual(invalid.status_code,409)
                        self.assertFalse(next(p['assessed']for p in a['positions'] if p['id']=='S2'))
                    b=await s.play(THANKS,'aside',replyTo=1,asideSeat='T')
                    self.assertEqual(b['text'],HOLD)
                    self.assertEqual(next(x for x in b['positions'] if x['id']=='M')['issue'],'reserved')
                    self.assertNotIn(SUPPORT, str(s.audit[-1][2]))

    async def test_undelivered_and_old_reference(self):
        async with Session(8) as s:
            await s.play(INTRO)
            await s.play(MAIN,'main',replyTo=1)
            self.assertNotIn(INTERRUPT,str(s.audit[-1][2]))
            res=await s.c.post('/api/turn',json=dict(model='q35',page=4,lane='main',answer=THANKS,
                  session=s.sid,seq=3,pickup=1))
            self.assertEqual(res.status_code,409)

    async def test_roles_and_influence_not_a_vote(self):
        async with Session(8) as s:
            b=s.input['board']
            b['highest']='S5'
            for p in b['people']:
                p['influence']['staffing']=3 if p['id']=='S5' else 1
                p['powers']['staffing']='approve' if p['id']=='S5' else 'advise'
            s.sid=(await s.c.post('/api/open',json=s.input)).json()['session']
            a=await s.play(INTRO)
            self.assertEqual(a['speaker'],'M')
            self.assertEqual(a['decision']['alignments']['chair'],'S5')
            q=next(q for _,ph,k,q in s.fixture.calls if ph=='seat'and k=='S5')
            self.assertTrue(q['data']['本席']['公司内最高决策席'])
            self.assertEqual(q['data']['本席']['组织权限']['资源排期'],'公司审批')
            self.assertEqual(q['data']['本席']['各议题影响力']['资源排期'],3)
            self.assertFalse(next(p['assessed'] for p in a['positions'] if p['id']=='S5'))

    async def test_bounds(self):
        async with Session(3) as s:
            for n in (2,9):
                params=deepcopy(s.input)
                ps=params['board']['people']
                params['board']['relations']=[]
                params['board']['people']=[{**ps[0],'id':str(i),'title':str(i)}for i in range(n)]
                params['board']['highest']='0'
                self.assertEqual((await s.c.post('/api/open',json=params)).status_code,422)


    async def test_added_seats_win_all_three_slots(self):
        # Do not let a 3-seat implementation pass by appending passive portraits.
        async with Session(8) as s:
            s.fixture.lead='S5'
            s.fixture.questioner='S3'
            s.fixture.helper='S4'
            a=await s.play(INTRO)
            self.assertEqual(a['speaker'],'S5')
            self.assertEqual([z['id'] for z in a['reactions']],['S4','S3'])
            b=await s.play(THANKS,'aside',replyTo=1,asideSeat='S3',pickup=1)
            self.assertEqual(b['speaker'],'S5')
            self.assertEqual(b['link']['target'],'S4')
            self.assertEqual(b['reactions'][0]['link']['target'],'S5')
            self.assertEqual(b['decision']['alignments']['chair'],'M')
            self.assertEqual(b['permission'],'feedback_only')
            self.assertFalse(next(z['assessed'] for z in b['positions'] if z['id']=='M'))

    async def test_peer_is_independent_of_repeated_adviser(self):
        async with Session() as s:
            await s.play(INTRO)
            result=await s.play(INTRO,'aside',replyTo=1,asideSeat='T')
            pos={z['id']:z for z in result['positions']}
            for k in ['M','S1']:
                self.assertEqual(pos[k]['influencedBy']['text'],SUPPORT)
                self.assertFalse(pos[k]['answerQuote'])
                self.assertEqual(pos[k]['trust'],0)
            self.assertEqual(pos['T']['trust'],0)

    async def test_all_sections_to_each_seat(self):
        more=[]
        for i in range(5,22):
            text='\n'.join(f'备选场馆 {i} 的排期方案 {j} 尚待核实。' for j in range(1,8))
            more.append(dict(synthetic()['pages'][-1],p=i,title='虚构排期附表',text=text))
        async with Session(8,append=more) as s:
            await s.play(INTRO)
            reads=s.audit[-1][1]['readScope']
            self.assertEqual(len(reads),8)
            for seat,scope in reads.items():
                segments=[q['data'] for _,ph,k,q in s.fixture.calls if ph=='read' and k==seat]
                self.assertGreater(len(segments),1)
                actual={i for q in segments for i in q['材料原文']}
                self.assertEqual(set(scope),actual)
                self.assertTrue(all('本席此前研读' in q for q in segments[1:]))
                self.assertTrue({'P1.1','P4.5','P12.3','P21.7'}<=actual)
                self.assertTrue(all(z['本席']['本职']==segments[0]['本席']['本职'] for z in segments))

    async def test_official_home_and_private_archive(self):
        sample=synthetic()
        app=app_for({sample['id']:sample},runtime=Receipts(),official=True,
                    archive=True,preview_host='owner.example.invalid')
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url='https://owner.example.invalid') as client:
            landing=await client.get('/',headers={'sec-fetch-site':'cross-site','sec-fetch-mode':'navigate'})
            self.assertEqual(landing.status_code,200)
            self.assertIn('6.15 正式版',landing.text)
            self.assertIn('href="/v66/"',landing.text)
            self.assertIn('src="/v615/',landing.text)
            self.assertEqual(landing.headers['cache-control'],'no-store')
            info=(await client.get('/v6-api/status')).json()
            self.assertTrue(info['official'])
            self.assertEqual(info['defaultMode'],'local')
            self.assertEqual(info['archive'],'/v66/')
            self.assertNotIn('cases',info)
            self.assertFalse(info['automaticFallback'] or info['externalInference'])
            self.assertEqual((await client.get('/',headers={'host':'untrusted.invalid'})).status_code,403)
            self.assertEqual((await client.get('/api/catalog',headers={'sec-fetch-site':'cross-site'})).status_code,403)
            denied=await client.post('/api/open',json={},headers={'sec-fetch-site':'cross-site','x-contra':'615'})
            self.assertEqual(denied.status_code,403)
