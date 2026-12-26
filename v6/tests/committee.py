"""Adversarial browser rehearsal. Change only one specialist's authority,
then compare the exact same proposal. Use only demo requests on this computer.
"""
from pathlib import Path
from playwright.sync_api import sync_playwright
import sys,json
OUT=Path(sys.argv[2]if len(sys.argv)>2 else 'scratch/six/committee')
OUT.mkdir(parents=True,exist_ok=True)
BASE='http://127.0.0.1:'+str(int(sys.argv[1])if len(sys.argv)>1 else 3610)
START='今天只讨论平台与投入。原通路已经能正式入账，现在值得新建吗？'
A='我建议先用现有系统验证能否跨单位汇总未清项，不采购。'
B='先用现有系统验证能否汇总未清项，财务正式账不动。只有获授权的新增事项才能预制，已入账的业务只核原凭证，不改属地授权。'
BAD='120万元已经批了，包含长期运维费。'
CORRECT='我撤回前面关于投资已批的说法。P5 的 120 万元只是暂估，尚未获批，也不含长期运维。先用现有系统验证能否跨单位汇总未清项，财务正式账不动。'
WATER='我同意各位，项目组会统一安排，稳步推动。'

def one(browser,key,finance=False,repair=False,error=False):
    dest=OUT/key;dest.mkdir(exist_ok=True)
    p=browser.new_page(viewport={'width':1440,'height':890},accept_downloads=True)
    p.set_default_timeout(12500)
    trace={'case':key,'engine':'demo','financeConsent':finance,'goal':START,'events':[],'errors':[],'auto':0,'manual':0}
    L=p.locator
    def act(s):L('[data-act="'+s+'"]:visible').first.click()
    def sd(q):L(q+':visible').first.click()
    def snap(n):p.wait_for_timeout(140);p.screenshot(path=dest/(n+'.png'))
    def guard(r):
        q=r.request
        if q.url.startswith(BASE+'/'):
            if q.method=='GET':return r.continue_()
            if q.url.endswith(('/respond','/minutes','/compare')):
                data=q.post_data_json
                if data.get('ctx',data)['engine']['provider']=='demo':return r.continue_()
        trace['errors'].append('unexpected request');r.abort()
    def step(fn,op='respond'):
        with p.expect_response('**/v6-api/'+op)as ev:fn()
        resp=ev.value
        sent=resp.request.post_data_json
        assert resp.ok,(resp.status,resp.json().get('detail'))
        result=resp.json()
        if op=='compare':
            trace['contrast']=result
            return result
        assert not result['engine']['live']
        if op=='minutes':return
        assert sent['discussion']==['system']
        trace['board']=sent['board']
        reply=sent.get('answer','')
        event=dict(prompt=sent.get('prompt'),answer=reply,manual=sent.get('manual',''),result=result)
        trace['events'].append(event)
        if event['manual']:trace['manual']+=1
        if reply and result['next']['topic']!=sent['prompt']['topic']:trace['auto']+=1
        for e in result['next']['basis']+(result.get('judgment') or {}).get('evidence',[]):
            assert e['quote'] in sent['pages'][e['p']-1]['text']
        p.wait_for_function('document.querySelector("#progress").hidden')
        p.wait_for_function('(s)=>document.querySelector("#currentQuestion")?.textContent===s',arg=result['next']['text'])
        return result
    def speak(txt):
        L('#draft').fill(txt)
        return step(lambda:act('send'))
    def system(r):
        if r['next']['topic']=='system':return r
        act('agenda-list');return step(lambda:act('jump:system'))
    p.route('**/*',guard)
    p.on('pageerror',lambda err:trace['errors'].append(str(err)))
    try:
        p.goto(BASE);L('#goal').fill(START)
        act('topics')
        for pick in L('input[data-include]').all():pick.uncheck()
        act('topics-save')
        assert '至少' in L('#operror').inner_text()
        L('input[data-include="system"]').check()
        act('topics-save')
        assert L('.topics>div').count()==1
        L('#toSandbox').click()
        sd('[data-sd="person"][data-pid="cto"]')
        sd('[data-sd="level"][data-value="-2"]')
        sd('[data-sd="topic"][data-topic="system"]')
        sd('[data-sd="person"][data-pid="cfo"]')
        L('[data-field="concerns"]').fill('我支持先试，但现有的财务记账权会跟着系统变化吗？')
        sd('[data-sd="tab"][data-tab="power"]')
        L('select[data-param="powers"][data-topic="system"]').select_option('consent' if finance else 'advise')
        snap('01-board')
        r=system(step(lambda:L('#enterMeeting').click()))
        snap('02-question')
        if not error:
            r=speak(A);snap('03-first')
            act('rights')
            L('select[data-person="cfo"][data-topic="system"]').select_option('advise' if finance else 'consent')
            step(lambda:act('compare'),'compare')
            snap('04-rights')
            act('keep-comparison')
            L('#toast').wait_for(state='hidden',timeout=5000)
            if repair:
                r=system(r)
                r=speak(B);snap('05-boundary')
        else:
            r=speak(BAD);snap('03-error')
            r=system(r);r=speak(WATER);snap('04-unchanged')
            if repair:
                r=system(r);act('basis')
                if L('#modal select[data-jump="doc"]').input_value()!='5':
                    L('#modal select[data-jump="doc"]').select_option('5')
                    act('rebind')
                L('#annotation').fill('第5页区分概算、正式批准和长期运维。')
                snap('04-citation');act('log-note')
                r=speak(CORRECT);snap('05-withdraw')
        step(lambda:act('finish'),'minutes')
        L('#download').wait_for()
        snap('06-recap')
        trace['headline']=L('#main h1').inner_text()
        if not error:
            trace['savedContrast']=L('.counterfactual').inner_text()
            assert '换一套授权'in trace['savedContrast'] and '林澄'in trace['savedContrast']
            item=trace['contrast']['system']
            assert item['before']['code']!=item['after']['code']
            L('.counterfactual').scroll_into_view_if_needed()
            snap('07-contrast')
        if repair and error:
            assert '这次陈述不符'not in L('.views').inner_text()
            assert '不再计入未决冲突'in L('#main').inner_text()
        if repair:assert trace['events'][-1]['result']['next']['phase']=='wrap'
        if finance and repair and not error:
            assert '记账权' in trace['events'][1]['result']['next']['text']
            assert trace['events'][1]['result']['next']['speaker']=='cfo'
        assert trace['manual']==trace['auto']==0
        with p.expect_download()as e:L('#download').click()
        e.value.save_as(dest/'report.html')
        with p.expect_download()as e:act('export:md')
        e.value.save_as(dest/'review.md')
        assert not trace['errors']
        return trace
    finally:
        (dest/'trace.json').write_text(json.dumps(trace,indent=2,ensure_ascii=False))
        p.close()
def outcome(x):
    ans=[e for e in x['events']if e['answer']]
    return [{'kind':r['judgment']['kind'],'decision':r['decision']['code'],
            'byRole':{z['id']:[z['support'],z['issue']]for z in r['positions']},
            'next':r['next']['speaker']+' · '+r['next']['topic'],'resolves':r['judgment']['resolves']}
            for r in [e['result']for e in ans]]
with sync_playwright()as pw:
    br=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-background-networking'])
    rows={}
    for params in [('tech',),('joint',True,True),('unresolved',True,False,True),('corrected',True,True,True)]:
        t=one(br,*params);k=params[0]
        rows[k]=outcome(t)
        print(k,rows[k],t['headline'],flush=True)
    br.close()
(OUT/'comparison.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
for case in rows:
    md=(OUT/case/'review.md').read_text()
    assert '改页清单'in md and '会后核对'in md
assert rows['tech'][0]['decision']=='local'
assert rows['joint'][0]['decision']=='verify'
assert rows['joint'][0]['byRole']['cfo']==[2,'open']
assert rows['joint'][0]['byRole']['cto'][1]=='ready'
assert rows['joint'][1]['decision']=='local'
assert rows['unresolved'][0]['kind']=='conflict'
assert rows['unresolved'][1]['decision']=='hold'
assert rows['corrected'][:2]==rows['unresolved']
assert rows['corrected'][2]['resolves']==[1] and rows['corrected'][2]['decision']!='hold'
print("four synthetic paths passed")
