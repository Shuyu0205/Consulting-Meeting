"""Network-isolated full dispatch contract for both providers.
No LLM or real credential. The response doubles are intended to exercise the wire
format, schema, model pin, evidence and powers. They cannot assess GPT quality.
"""
import secrets
import json,sys,os,socket,unittest,contextlib,copy,hashlib
from pathlib import Path
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from v6 import app,policy,schema,provider

ORIGIN="http://contra.invalid"
TITLE="in-memory-fixture"
SNAP=TITLE+"-2026-01-01"
COMPAT="https://example.invalid/test/v1"
ENV={"OPENAI_API_KEY":secrets.token_hex(20),"CONTRA_TEST_BASE_URL":COMPAT,
     "CONTRA_TEST_API_KEY":secrets.token_hex(20)}
MODEL=dict(provider="openai",credential="OPENAI_API_KEY",model=TITLE,base=provider.OPENAI)
ALT=dict(provider="compatible",credential="CONTRA_TEST_API_KEY",model=TITLE,base=COMPAT)
CHANNELS=["probe","agenda","opening","turn","turn","opening","turn","review"]

def quote(p):
    v={2:"望岚商贸只核对账样本，暂不移交。",5:"120万元尚未获批，不含长期运维费用。"}[p]
    return {'p':p,'quote':v}
def make_board():
    people=[]
    for p,name,n,power in [('president','甲',0,'approve'),('cfo','乙',2,'consent'),('cto','丙',-1,'advise')]:
        people.append(dict(id=p,name=name,title=name,concerns='试点边界',focus=['scope'],
                      powers={k:power for k in schema.IDS},influence={k:2 for k in schema.IDS},support=n))
    return dict(people=people,relations=[],highest='president')

def fixture(kind,data,options):
    if kind=="probe":return {"status":"ok"}
    if kind=="agenda":return {"topics":app.example()["topics"]}
    if kind=="stakeholders":
        seats=[]
        for sample in make_board()['people']:
            powers=sample.pop('powers')
            part=sample.pop('influence')
            seat={**sample,'background':'合成职能经验','interests':'试点期待','concerns':'为什么先做试核？',
                  'boundary':'只讨论验证','rationale':'需专业确认','evidence':quote(2),
                  'mandates':[dict(topic=k,power=powers[k],influence=part[k])for k in schema.IDS]}
            seats.append(seat)
        if options.get("badquote"):seats[0]["evidence"]["p"]=5
        if options.get("duplicate"):seats[2]["id"]=seats[0]["id"]
        return dict(people=seats,highest="president",relations=[dict(source="cfo",target="president",relation="汇报",note="参会关系假设")])
    people=data['board']['people']
    turns=data['turns']
    question=data.get('prompt')or {}
    k=data.get('manual')or question.get('topic')or "scope"
    n=len(turns)
    if kind=="review":
        items={}
        for i,v in enumerate(turns,1):items.setdefault(v['prompt']['topic'],[]).append(i)
        views=[dict(id=p["id"],opinion='合成评议占位',talk='核实责任范围',turns=[1])for p in people]
        return dict(headline='离线合同测试',memo='只供测试',risk='仍需专业意见',viewpoints=views,
            reviews=[dict(topic=t,recommendation='合成观点',nextStep='演练',edit='复核边界',
                evidence=quote(2 if t=='scope'else 5),turns=nums)for t,nums in items.items()])
    pg=2 if k=="scope"else 5
    chosen=people[(n+1)%len(people)]['id']
    next_=dict(speaker=chosen,topic=k,text='测试用发言 '+str(n),refs=[pg],hint='合成提示',
               reason='议题权责',basis=[quote(pg)])
    pos=[dict(id=p['id'],support=2,reason='测试态度',issue='ready'if kind=='turn'else'unassessed')for p in people]
    if 'basis' in options:pos[1].update(signal='grounded',answerQuote=options['basis'])
    if options.get('reserve'):pos[1]['issue']='reserved'
    j=None
    if kind=='turn':
        j=dict(kind="proposal",reading="合成意见",evidence=[quote(pg)],action="建议验证",
               boundary="暂缓交账",level="pilot",resolves=[])
        if options.get('conflict'):j.update(kind="conflict",level="hold")
        if options.get('withdraw'):j.update(kind="correction",resolves=[1])
    if options.get("badquote"):next_["basis"][0]["quote"]="明确相反的虚构句子"
    if options.get("missing"):pos.pop()
    if options.get("badpage"):next_['refs']=[200]
    if options.get("unrelated"):j['evidence'][0]['p']=10
    return dict(next=next_,positions=pos,summary='内存合同验证',reactions=[],judgment=j)

class DispatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.demo=app.example()
    def setUp(self):
        stack=contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.calls=[]
        self.opts={}
        self.traces=[]
        stack.enter_context(patch.object(provider,'env',return_value=ENV.copy()))
        stack.enter_context(patch.object(app,'allow_source',return_value=False))
        client=httpx.AsyncClient
        # All calls made by provider.ask terminate here.
        def transport(req):
            is_openai=req.url.host=="api.openai.com"
            envelope=json.loads(req.content)
            if is_openai:
                self.assertEqual(str(req.url),provider.OPENAI+'/responses')
                self.assertFalse(envelope['store'])
                fmt=envelope['text']['format']
                self.assertTrue(fmt['strict'])
                data=json.loads(envelope['input'])
                kind=fmt['name'].removeprefix('contra_')
            else:
                self.assertEqual(str(req.url),COMPAT+'/chat/completions')
                data=json.loads(envelope["messages"][-1]["content"])
                kind=('probe' if 'check' in data else 'stakeholders' if 'discussion'in data and 'board'not in data else 'agenda' if 'board' not in data else
                      'review' if '会谈已结束。根据记录' in envelope['messages'][0]['content']else
                      'turn' if data['answer']else 'opening')
            self.assertEqual(req.headers["Authorization"],"Bearer "+ENV[MODEL['credential']if is_openai else ALT['credential']])
            self.assertNotRegex(json.dumps(data),'deckSeal|sha256|base64,|draft')
            self.assertNotIn(ENV[MODEL['credential']if is_openai else ALT['credential']],json.dumps(data))
            self.calls.append(kind)
            self.traces.append(data)
            if self.opts.get("error"):return httpx.Response(429,json={'error':{'detail':'masked'}})
            made=fixture(kind,data,self.opts)
            if self.opts.get('reviewFalse') and kind=='review':made['reviews'][0]['evidence']=quote(5)
            raw=json.dumps(made,ensure_ascii=False)
            if self.opts.get("invalid"):raw="no using this"
            actual=self.opts.get("actual",SNAP)
            return httpx.Response(200,json=(
                dict(model=actual,status='completed',output=[{'type':'message','content':[{'type':'output_text','text':raw}]}])
                if is_openai else dict(model=actual,choices=[{'finish_reason':'stop','message':{'content':raw}}])))
        def mock(**kwargs):return client(transport=httpx.MockTransport(transport),trust_env=False,**kwargs)
        stack.enter_context(patch.object(provider.httpx,'AsyncClient',mock))
        stack.enter_context(patch.object(socket.socket,"connect",side_effect=AssertionError("No sockets!")))
        self.client=stack.enter_context(TestClient(app.app,base_url=ORIGIN))
        self.ctx=dict(board=make_board(),topics=self.demo['topics'],goal='虚构议事',
                      pages=self.demo['pages'],turns=[],engine=MODEL,permissions=True,deckSeal=self.demo['deckSeal'])
    def post(self,operation,values,code=200):
        r=self.client.post('/v6-api/'+operation,headers={'X-Contra':'6'},json=values)
        self.assertEqual(r.status_code,code,(r.status_code,r.text[:260]))
        self.assertNotIn(ENV['OPENAI_API_KEY'],r.text)
        return r.json()
    def move(self,answer='',manual='',code=200):
        ctx=self.ctx
        data=dict(ctx,answer=answer,manual=manual)
        r=self.post('respond',data,code)
        if code!=200:return r
        if answer:ctx['turns'].append(dict(prompt=ctx['prompt'],answer=answer,result=r,manual=bool(self.manual)))
        ctx['prompt']=r['next']
        self.manual=manual
        self.assertEqual(r['engine']['actual'],SNAP)
        self.assertTrue(r['engine']['live']) # in-process transport always returns a delimited model id
        return r
    def exercize(self,m):
        self.ctx["engine"]=m
        probe=self.post('probe',m)
        self.assertEqual(probe['actual'],SNAP)
        r=self.post('agenda',self.ctx)
        self.ctx.update(topics=r['topics'],pinned=r['engine']['actual'])
        self.assertEqual([p['support'] for p in self.move()['positions']],[0,2,-1])
        self.opts['reserve']=True
        self.assertEqual(self.move('建议试核，暂不交账')['decision']['code'],'verify')
        self.opts.clear()
        self.assertEqual(self.move('先验证再决定')['decision']['code'],'local')
        self.move(manual='system')
        self.move('预算未审议，只讨论验证')
        result=self.post('minutes',self.ctx)
        self.assertEqual(len(result['analysis']['reviews']),2)
        self.assertEqual(self.calls,CHANNELS)
        self.assertEqual(self.traces[-1]['turns'][2]['number'],3)
    def test_responses(self):self.exercize(MODEL)
    def test_compatible(self):self.exercize(ALT)
    def test_409_429_abstention(self):
        self.ctx['pinned']=SNAP
        self.move()
        for i,(opt,code) in enumerate([('error',502),('invalid',502),('missing',502),('badquote',502),('badpage',502),('unrelated',502),('actual',409)]):
            self.opts={opt:True if opt!='actual'else TITLE+'-2026-01-02'}
            self.move('这次不应写入',code=code)
            self.assertEqual(len(self.calls),i+2)
            self.assertFalse(self.ctx['turns'])
    def test_upload_seal_and_unapproved(self):
        for doc in [dict(deckSeal=''),dict(permissions=False),dict(pages=[{**p,'text':'篡改'if p['p']==1 else p['text']}for p in self.ctx['pages']])]:
            self.post('respond',{**self.ctx,**doc},403)
        self.assertFalse(self.calls)
    def test_conflict_not_erased_by_agreement(self):
        self.move()
        self.opts={"conflict":True}
        self.assertEqual(self.move('望岚已经交账')['decision']['code'],'hold')
        self.opts={}
        self.assertEqual(self.move('我同意')['decision']['code'],'hold')
        self.opts={"withdraw":True}
        self.assertEqual(self.move('撤回第一轮，望岚仅提供样本')['decision']['code'],'local')
        self.assertEqual(policy.outstanding(self.ctx['turns']),{})
        self.move('我再撤一次',code=502)
    def test_speaker_cannot_supply_an_unspoken_concession(self):
        self.move()
        self.opts={'basis':'已经授权交账'}
        self.move('建议不采购',code=502)
        self.opts={'basis':''}
        r=self.move('建议不采购')
        self.assertEqual((r['positions'][1]['trust'],r['positions'][1]['issue'],r['decision']['code']),(0,'open','verify'))
        self.opts={'basis':'验证核算范围'}
        r=self.move('先验证核算范围，账务留属地')
        self.assertEqual(r['positions'][1]['trust'],1)
        r=self.move('还是验证核算范围，原账不动')
        self.assertEqual(r['positions'][1]['trust'],1)

    def test_stakeholder_proposal(self):
        for vendor in [MODEL,ALT]:
            self.opts={}
            self.ctx['engine']=vendor
            proposal=self.post('stakeholders',self.ctx)
            self.assertEqual(set(self.traces[-1]),{'pages','goal','topics','discussion'})
            self.assertEqual(proposal['board']['relations'][0]['from'],'cfo')
            self.assertEqual(proposal['board']['people'][0]['powers']['scope'],'approve')
            self.assertEqual(proposal['grounds'][0]['evidence'],quote(2))
            for option in ['badquote','duplicate']:
                self.opts={option:True}
                self.post('stakeholders',self.ctx,502)
    def test_review_must_match_topic(self):
        self.move()
        self.move('合成验证')
        self.opts['reviewFalse']=True
        self.post('minutes',self.ctx,502)

if __name__=='__main__':unittest.main(verbosity=2)
