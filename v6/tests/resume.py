"""Test a saved brief, then run two independent meetings from the same eight-seat sandbox."""
from playwright.sync_api import sync_playwright
from pathlib import Path
import json,sys
base="http://127.0.0.1:"+str(int(sys.argv[1])if len(sys.argv)>1 else 3610)
out=Path(sys.argv[2] if len(sys.argv)>2 else 'scratch/six/resume')
out.mkdir(exist_ok=True,parents=True)
SCOPE='只讨论平台与投入。若现有记账通路可用，是否值得追加采购？'
PROPOSAL='我建议先用现有系统验证能否跨单位汇总未清项，不采购。'
ROLES=[('运营负责人','如果先用现有的账，月末差异的数量会下降吗？'),('内审总监','正式授权发生变化前，现有的关键控制还由原单位承担吗？'),('共享负责人','中心承担试点是否需要在月结时借调人员？'),('人力负责人','能释放的是岗位，还是月末高峰的人天？')]
log={'blocked':[],'errors':[],'posts':[],'meetings':[],'layouts':[]}
def run(browser):
    p=browser.new_page(viewport={'width':1400,'height':915},accept_downloads=True)
    L=p.locator
    p.set_default_timeout(6000)
    def guard(r):
        req=r.request
        if req.url.startswith(base+'/'):
            if req.method=='GET':return r.continue_()
            if req.url.endswith(('/respond','/minutes'))and req.post_data_json['engine']['provider']=='demo':
                log['posts'].append(req.url.split('/')[-1]);return r.continue_()
        log['blocked'].append('unexpected request');r.abort()
    p.route('**/*',guard)
    p.on('pageerror',lambda error:log['errors'].append(str(error)))
    def act(x): L('[data-act="'+x+'"]:visible').first.click()
    def sd(x): L('[data-sd='+x+']:visible').first.click()
    def stage(i): L('body[data-stage="'+str(i)+'"]').wait_for()
    def snap(name):p.wait_for_timeout(120);p.screenshot(path=out/(name+'.png'))
    def save():
        act('save');L('#toast:visible').filter(has_text='已').first.wait_for()
        p.wait_for_timeout(140)
    def reload_library():
        p.reload();stage(0);act('library');L('#modal .logline').first.wait_for()
    def resume(name,stage_id):
        before=list(log['posts'])
        L('.logline').filter(has_text=name).get_by_role('button',name='继续准备').click()
        L('#modal').wait_for(state='hidden')
        stage(stage_id)
        assert log['posts']==before
    def layout():
        for w in [320,390,820,1280,1440]:
            p.set_viewport_size(dict(width=w,height=875));p.wait_for_timeout(170)
            rec=p.evaluate("""()=>({stage:document.body.dataset.stage,width:innerWidth,overflow:document.documentElement.scrollWidth-innerWidth,
              saveInside:document.querySelector('[data-act=save]').getBoundingClientRect().right<=innerWidth})""")
            log['layouts'].append(rec)
            assert rec['overflow']<=1 and rec['saveInside'],rec
    def finance(power):
        sd('person][data-pid=cfo')
        sd('tab][data-tab=profile')
        L('[data-field=concerns]').fill('我支持先试，但现有的财务记账权会跟着系统变化吗？')
        sd('tab][data-tab=power')
        L('select[data-param=powers][data-topic=system]').select_option(power)
    def meeting(tag):
        with p.expect_response('**/v6-api/respond')as pending:L('#enterMeeting').click()
        res=pending.value
        assert res.ok,res.status
        req=res.request.post_data_json
        assert not req['permissions'] and not req['turns'] and not req['notes'] and req['goal']==SCOPE and req['discussion']==['system']
        assert req['topics'][2]['refs']==[11,12]
        assert len(req['board']['people'])==8
        assert req['board']['people'][1]['powers']['system']==tag
        roles=req['board']['people']
        assert all(roles[i+4]['title']==item[0] for i,item in enumerate(ROLES))
        stage(2)
        assert L('#draft').input_value()==''
        if tag=='advise':layout()
        assert L('#seatScroll').is_visible()
        act('next-seat');p.wait_for_timeout(490)
        assert L('.seats').evaluate('e=>e.scrollLeft')>40
        for _ in range(3):
            if L('[data-act=prev-seat]').is_disabled():break
            act('prev-seat');p.wait_for_timeout(490)
        assert L('.seats').evaluate('e=>e.scrollLeft')<2
        L('#draft').fill(PROPOSAL)
        with p.expect_response('**/v6-api/respond')as pending:L('#speak').click()
        turn=pending.value.json()
        L('#progress').wait_for(state='hidden')
        assert not turn['engine']['live'] and len(turn['positions'])==8
        log['meetings'].append(dict(goal=req['goal'],board=req['board'],prompt=res.json()['next'],answer=PROPOSAL,turn=turn))
        snap(tag+'-reaction')
        L('#finish').click();stage(3)
        with p.expect_download() as ev:L('#download').click()
        dest=out/(tag+'-review.html');ev.value.save_as(dest)
        html=dest.read_text()
        assert PROPOSAL in html and all(x[0]in html for x in ROLES)
        save()
    try:
        p.goto(base);L('#goal').fill(SCOPE)
        act('topics')
        for el in L('input[data-include]').all():el.set_checked(el.get_attribute('data-include')=='system')
        L('.edit-topics>div').nth(2).locator(':scope>input').last.fill('11 12')
        act('topics-save');layout()
        # Choosing an external provider and saving does not start a probe or transmit material.
        act('settings');act('engine:openai');act('apply-engine')
        save();reload_library();resume('会前草稿',0)
        assert L('#goal').input_value()==SCOPE and L('.topics>div').count()==1
        L('#toSandbox').click();stage(1)
        assert not log['posts']
        L('#enterMeeting').click()
        L('#consent-send').wait_for()
        assert not L('#consent-send').is_checked() and not log['posts']
        act('close');act('settings');act('engine:demo');act('apply-engine');stage(1)
        for i,(title,concern) in enumerate(ROLES):
            sd('add')
            for key,value in [('name',title[:2]+'代表'),('title',title),('concerns',concern)]:
                L('[data-field='+key+']').fill(value)
        finance('advise')
        save();reload_library()
        assert L('#modal .logline').count()==1
        snap('saved-board')
        resume('沙盘草稿',1)
        assert not log['posts']
        assert L('.sd-issue [aria-pressed=true]').get_attribute('data-topic')=='system' and SCOPE in L('.sd-heading').inner_text()
        layout();snap('eight-seats')
        meeting('advise')
        reload_library()
        assert L('#modal .logline').count()==2
        resume('沙盘草稿',1)
        finance('consent')
        meeting('consent')
        reload_library()
        assert L('#modal .logline').count()==3
        snap('separate-meetings')
        resume('沙盘草稿',1)
        sd('person][data-pid=cfo');sd('tab][data-tab=power')
        assert L('select[data-param=powers][data-topic=system]').input_value()=='advise'
        original,change=[x['board'] for x in log['meetings']]
        copy=json.loads(json.dumps(original))
        copy['people'][1]['powers']['system']='consent'
        assert copy==change
        decisions=[x['turn']['decision']['code']for x in log['meetings']]
        # Local guidance never approves an unverified upload. A change in
        # authority must survive restore without manufacturing assent.
        assert decisions==['verify','verify'],decisions
        assert not log['errors'] and not log['blocked']
        assert log['posts']==['respond','respond','minutes']*2
        print('saved brief → consent withheld → 8-person saved board → two separate meetings, same proposal',decisions)
        print('no stale votes, entries, permissions or provider requests, original sandbox retained; layouts:',len(log['layouts']))
    except BaseException:
        snap('failure');raise
    finally:
        (out/'trace.json').write_text(json.dumps(log,ensure_ascii=False,indent=2));p.close()
with sync_playwright()as pw:
    br=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-background-networking'])
    run(br);br.close()
