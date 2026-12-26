"""Isolated Chromium → intercepted same-origin → FastAPI → MockTransport.
No customer screen, server, credential or external inference involved.
"""
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
from agent_contract import IndependentSeats, PRIMARY, SECONDARY, SAY, FOLLOW
import sys
import os
assert not os.getenv('OPENAI_API_KEY')
X="https://meeting.invalid"
def run(pw,mode):
    b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-background-networking',
        '--disable-component-update','--host-resolver-rules=MAP * ~NOTFOUND'])
    p=b.new_page(viewport=dict(width=1366,height=768),service_workers='block',accept_downloads=True)
    p.set_default_timeout(5400)
    f=p.locator
    IndependentSeats.setUpClass()
    server=IndependentSeats();server.setUp()
    calls,errs=[],[]
    def log(label, **fields):
        print(mode,label,fields,flush=True)
    def guard(rt):
        rq=rt.request
        if not rq.url.startswith(X+'/'):errs.append('blocked');return rt.abort()
        path=urlsplit(rq.url).path
        kwargs={}
        if rq.method=='POST':
            data=rq.post_data_json
            assert path in ('/v6-api/respond','/v6-api/permission','/v6-api/minutes','/v6-api/compare'),path
            calls.append((path.split('/')[-1],data))
            kwargs.update(json=data,headers={'X-Contra':rq.headers.get('x-contra','')})
        r=server.client.request(rq.method,path,**kwargs)
        assert not any(x.encode() in r.content for x in server.keys.values())
        headers={k:v for k,v in r.headers.items()if k not in ('content-encoding','content-length')}
        rt.fulfill(status=r.status_code,headers=headers,body=r.content)
    p.route("**/*",guard)
    p.on('pageerror',lambda e:errs.append(e.name))
    def choose(sid,model):
        n=len(calls)
        f('#model').click()
        f('#ms-scope').wait_for()
        if sid:
            f('#ms-scope').select_option(sid)
            assert f('#ms-scope').input_value()==sid
        f('[data-provider='+model['provider']+']').click()
        assert f('#api-base').input_value()==model['base']
        assert f('#api-alias').input_value()==model['credential']
        f('#api-model').fill(model['model'])
        f('#apply-engine').click()
        f('#settings-dialog').wait_for(state='detached')
        assert f('#release').get_attribute('aria-checked')=='false'
        assert [x[0]for x in calls[n:]] in ([],['permission'])
    def consent(ok=True):
        n=len(calls);f('#release').click()
        f('#consent-send').wait_for()
        assert not f('#consent-send').is_checked()
        assert ('详细设计汇报' if mode=='design' else '规划方案汇报') in f('#modal').inner_text()
        assert f('.release-route').count()==2
        if not ok:
            f('#modal [data-act=close]').last.click()
            assert len(calls)==n
            return
        f('#consent-send').check()
        f('#modal [data-act=confirm]').click()
        f('#modal').wait_for(state='hidden')
        assert len(calls)==n+1 and calls[-1][0]=='permission'
        assert f('#release').get_attribute('aria-checked')=='true'
    def snap():
        return p.evaluate("""()=>[document.querySelector("#currentQuestion").textContent, document.querySelector("[data-jump=page]").value, document.querySelector("#draft").value, document.querySelector(".decision-log").textContent,Array.from(document.querySelectorAll(".seat")).map(s=>[s.getAttribute("aria-label"),s.dataset.trust,s.dataset.support,s.dataset.issue])]""")
    def request(button,op,code=200):
        n=len(calls)
        with p.expect_response('**/v6-api/'+op)as event:f(button).first.click()
        res=event.value
        assert len(calls)==n+1 and calls[-1][0]==op
        f('#progress').wait_for(state='hidden')
        p.wait_for_timeout(300)
        assert res.status==code,(res.status,res.json().get('detail',''))
        assert calls[-1][1].get('purpose')==mode
        return res.json()
    def check_state(z):
        q=z['next'];assert f('#currentQuestion').inner_text()==q['text']
        assert int(f('[data-jump=page]').first.input_value())==q['refs'][0]
        for x in z['positions']:
            s=f('.seat[data-id='+x['id']+']')
            assert s.get_attribute('data-support')==str(x['support'])
            assert s.get_attribute('data-trust')==str(x['trust'])
    try:
        p.goto(X+'/');f('#toSandbox').wait_for()
        f('#brief-level').select_option(mode)
        assert f('#brief-level').input_value()==mode
        assert not calls and not server.traces
        choose('',PRIMARY);choose('cto',SECONDARY)
        assert not calls and not server.traces
        f('#toSandbox').click()
        f('#enterMeeting').wait_for()
        consent(False);consent()
        assert not server.traces and calls[-1][1]['seatModels']=={'cto':SECONDARY}
        log('no permission reuse or auto-send')
        z=request('#enterMeeting','respond');check_state(z)
        assert len(server.traces)==4
        assert all(c['kind']=='read' and c['pages']==list(range(1,17)) for c in z['calls'])
        f('#seat-records').click()
        assert '研读' in f('#modal').inner_text()
        p.keyboard.press('Escape')
        log('read',seats=[x['seat']for x in z['calls']],page_count=[len(x['pages'])for x in z['calls']])
        previous=server.generate
        def adapt(trace):
            d=trace['data']
            if "memory" not in d:return previous(trace)
            sid=d['self']['id']
            if d.get('requestedTopic'):
                trace['seat']=sid
                first=d['pages'][0]
                chosen=[dict(p=first['p'],quote=first['text'][:16])]
                return dict(issue='outside',signal='unchanged',reason='希望弄清净投入',answerQuote='',
                       direction='keep',changeReason='',thought='希望弄清净投入',revisit='',decisive=True,findings=[],
                       intervention='pursue',topic=d['requestedTopic'],links=chosen,question='现有费控为何还不够用？',aside='')
            x=previous(trace)
            if sid=='president':
                x.update(aside='两厂留下的确认时间也得算进总成本。',
                         links=[server.reading(sid)['links'][0]])
            if sid=='service':
                x.update(aside='中心初审快了，员工等待可能没变。',
                         links=[server.reading(sid)['links'][0]])
            return x
        server.generate=adapt
        f('#draft').fill(SAY)
        a=request('#speak','respond')
        check_state(a)
        log('heard',speaker=a['next']['speaker'],previousQuestion=z['next']['refs'],asides=a['reactions'])
        f('[data-act="pick:0"]').first.click()
        ret=a['reactions'][0]['id']
        page=int(f('[data-jump=page]').first.input_value())
        assert f('#currentQuestion').inner_text()==a['reactions'][0]['text']
        assert page==a['reactions'][0]['basis'][0]['p']
        log('picked-up',participant=ret,reference_in_reply=server.reading(ret)['links'][0]['p'],via_ui=page)
        f('#draft').fill(FOLLOW)
        after=request('#speak','respond')
        check_state(after)
        turn=calls[-1][1]
        assert turn['respondingTo'] and turn['prompt']['speaker']==ret
        assert turn['prompt']['refs']==[e['p'] for e in a['reactions'][0]['basis']]
        assert ret in {c['seat']for c in after['calls']}
        log('answered aside to its owner',speaker=ret,ui_refs=turn['prompt']['refs'],mode=after['next']['track']['mode'])
        f('#draft').fill('这个问题先保留，下一步单独看系统投入。')
        before=f('#draft').input_value()
        f('#agenda').click();f('[data-act="jump:system"]').first.click()
        moved=request('#modal [data-act=confirm]','respond')
        check_state(moved)
        assert calls[-1][1]['manual']=='system'
        assert f('#draft').input_value()==before
        assert moved['next']['topic']=='system'
        assert [(k['support'],k['trust']) for k in moved['positions']]==[(k['support'],k['trust']) for k in after['positions']]
        log('manual handoff, draft and unchanged views',seats=[a['seat']for a in moved['calls']])
        f('#draft').fill('先沿用既有费控，只论证最少必要改造。')
        out=request('#speak','respond')
        check_state(out)
        log('after manual handoff',calls=[c['seat']for c in out['calls']],topic=out['next']['topic'])
        x=request('#finish','minutes');f('#download').wait_for()
        assert not errs,errs
        assert set(t['topic'] for t in x['analysis']['reviews'])=={'scope','system'}
        log('manual handoff history in recap',seen=[r['topic']for r in x['analysis']['reviews']])

    except Exception as e:
        print('errors',errs,'posts',[x[0]for x in calls],len(server.traces),flush=True)
        raise
    finally:
        server.doCleanups()
        b.close()
if __name__=='__main__':
    with sync_playwright()as pw:
        for mode in (sys.argv[1:] or ('planning','design')):
            run(pw,mode)
