"""In-process provider at the HTTP boundary. Never uses environment keys or sockets."""
from contextvars import ContextVar
from types import SimpleNamespace
from unittest.mock import patch
from contextlib import contextmanager
import json
import httpx
from v6 import provider
from v6.gateway615 import Direct
from .council_receipts import Receipts
from v6.tests.test_context614 import synthetic

class Fake(Direct):
    def __init__(self):
        self.stub=Receipts()
        self.stub.register(synthetic()['board'])
        self.active=ContextVar('packet',default=None)
        self.trace=[]
        self.error=None

    @contextmanager
    def isolated(self):
        profiles={'OPENAI_API_KEY':'fixture-only-one','CONTRA_SECOND_API_KEY':'fixture-only-two',
                  'CONTRA_SECOND_BASE_URL':'https://second.invalid/v1'}
        proxy=SimpleNamespace(AsyncClient=lambda **kw:httpx.AsyncClient(**kw,transport=httpx.MockTransport(self.respond)),
                              Timeout=httpx.Timeout,HTTPError=httpx.HTTPError,TimeoutException=httpx.TimeoutException)
        with patch.object(provider,'env',return_value=profiles),patch.object(provider,'httpx',proxy):
            yield self

    async def infer(self,m,phase,packet,pinned):
        token=self.active.set((phase,packet))
        try:return await super().infer(m,phase,packet,pinned)
        finally:self.active.reset(token)

    async def respond(self,req):
        openai=req.url.host=='api.openai.com'
        assert openai or req.url.host=='second.invalid'
        assert req.headers['Authorization']=='Bearer fixture-only-'+('one' if openai else 'two')
        if req.method=='GET':
            assert req.url.path=='/v1/models' and not req.content
            self.trace.append({'phase':'list'})
            return httpx.Response(200,json={'data':[{'id':'gpt-test'},{'id':'gpt-meeting'}] if openai else [{'id':'partner-test'}]})
        body=json.loads(req.content)
        assert req.url.path==('/v1/responses' if openai else '/v1/chat/completions')
        model=body['model']
        if openai:assert not body['store'] and body['text']['format']['strict']
        val=body['input'] if openai else body['messages'][1]['content']
        if not self.active.get():
            assert json.loads(val)=={'status':'ok'}
            self.trace.append(dict(phase='probe',model=model))
            obj={'status':'ok'}
        else:
            phase,packet=self.active.get()
            assert json.loads(val)==json.loads(json.dumps(packet['data']))
            assert '草稿私注' not in val and 'releaseToken' not in val and 'fixture-only-' not in val
            seat=packet['data'].get('席位') or packet['data'].get('本席',{}).get('本职','')
            self.trace.append(dict(phase=phase,model=model,seat=seat))
            if self.error=='rate':return httpx.Response(429)
            if self.error=='drift':model='other-model'
            obj=(await self.stub.infer('q35',phase,packet))['result']
        raw=json.dumps(obj,ensure_ascii=False)
        data={'model':model,'usage':{'input_tokens':8,'output_tokens':7}}
        if openai:data.update(status='completed',output=[{'type':'message','content':[{'type':'output_text','text':raw}]}])
        else:data.update(choices=[{'finish_reason':'stop','message':{'content':raw}}])
        return httpx.Response(200,json=data)
