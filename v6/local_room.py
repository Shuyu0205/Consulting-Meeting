"""No provider settings, environment secrets or outside requests. Fixed loopback only."""
import asyncio
from time import monotonic
from hashlib import sha256
import json
from http.client import HTTPConnection

def canon(x):
    return json.dumps(x, ensure_ascii=False, separators=(',',':'))

def signature(q):
    return sha256(canon(q).encode()).hexdigest()

def local_call(q, limit):
    t = monotonic()
    body = dict(model="q35local", temperature=0.18, seed=611, max_tokens=limit,
                cache_prompt=True, messages=[
                    dict(role='system', content=q["instructions"]),
                    dict(role='user', content=canon(q["data"]))],
                response_format=dict(type='json_schema',json_schema=dict(name='record',
                    strict=True,schema=q["schema"])))
    conn = HTTPConnection('127.0.0.1',13612,timeout=320)
    try:
        conn.request('POST','/v1/chat/completions',canon(body).encode(),{'Content-Type':'application/json'})
        response=conn.getresponse()
        raw=json.loads(response.read())
        if response.status!=200 or raw.get('model')!='q35local':
            raise RuntimeError('unexpected local runtime response')
        msg=raw['choices'][0]
        if msg['finish_reason']!='stop':
            raise ValueError("local generation incomplete")
        out=json.loads(msg['message']['content'])
        return dict(model=raw['model'], hash=signature(q),seconds=round(monotonic()-t,3),
                    usage=raw['usage'], result=out)
    finally:
        conn.close()

class Loopback:
    def __init__(self, sink=None):
        self.sink = sink
        self.lock = asyncio.Semaphore(3)

    async def __call__(self, case, seq, phase, seat, q):
        async with self.lock:
            receipt=await asyncio.to_thread(local_call,q,
                {"plan":260,"read":480,"seat":560,"check":560}[phase])
        if self.sink:
            self.sink(case,seq,phase,seat,receipt)
        return receipt['result']
