"""Offline protocol checks. No case material or inference requests."""
from copy import deepcopy
import json
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v6 import planning

def extension():
    ctx = dict(engine={'provider':'demo'}, deckSeal='test', purpose='planning',
               pages=[dict(p=1, kind='text', text='visible-fragment'),
                      dict(p=2, kind='hidden', text='hidden-fragment')],
               discussion=['value'], board=dict(people=[dict(id='a',powers=dict(value='advise'))]))
    ref = dict(p=1, quote='visible-fragment')
    shape = dict(speaker='a', topic='value', phase='discussion', text='intervention',
                 refs=[1], basis=[ref], hint='', reason='')
    calls = []
    def render(data, positions, *_):
        calls.append(1)
        assert 'engine' not in data and 'pinned' not in data
        data['board']['people'].clear()
        positions.clear()
        return {**shape, 'trust':99}
    atom = ['node',1,'visible-fragment','subject','predicate','term']
    relations = [('value','object','context=node')]
    planning.register(ctx,[atom],relations,render)
    pos = [dict(id='a')]
    def plan(**kw):
        return planning.plan({**ctx, **kw}, pos, 'value', 'first')
    assert plan() == {**shape, 'recordOnly':False}
    assert ctx['board']['people'] and pos
    assert plan(purpose='design') is None
    assert plan(deckSeal='changed') is None
    assert plan(engine=dict(provider='compatible')) is None
    pages = deepcopy(ctx['pages'])
    pages[0]['text'] += ' context'
    assert plan(pages=pages) is None
    assert calls == [1]
    shape['basis']=[dict(p=2,quote='hidden-fragment')]
    shape['refs']=[2]
    assert plan() is None
    shape.update(refs=[1],basis=[ref],speaker='missing')
    assert plan() is None
    try:
        planning.Index.compile(ctx['pages'],[['node',2,'hidden-fragment',*atom[3:]]],relations)
    except ValueError:
        pass
    else:
        raise AssertionError("hidden evidence accepted")


def launch(url):
    assert url.startswith("http://127.0.0.1:")
    pages=[dict(p=n,kind="text",text="文档定位检查，页序编号 "+str(n)) for n in range(1,10)]
    deck=json.dumps(dict(format='contra.text/1',pages=pages))
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path='/usr/bin/chromium',
            args=['--disable-background-networking','--no-sandbox'])
        p=browser.new_page(service_workers='block')
        p.set_default_timeout(12000)
        errors=[]
        p.on("pageerror",lambda x:errors.append(str(x)))
        def guard(route):
            req=route.request
            if req.url.startswith(url+'/') and (req.method=='GET' or req.url.endswith('/upload')
               or (req.url.endswith(('/respond','/minutes')) and req.post_data_json['engine']['provider']=='demo')):
                return route.continue_()
            errors.append('unexpected traffic')
            return route.abort()
        p.route("**/*",guard)
        p.goto(url+'/')
        p.locator('.dropzone').wait_for()
        assert not p.locator('#toSandbox').count()
        with p.expect_file_chooser():
            p.locator('.dropzone').press('Enter')
        data=p.evaluate_handle("""text=>{
            const dt=new DataTransfer();
            dt.items.add(new File([text],"check.contra",{type:"application/json"}));
            return dt
        }""",deck)
        with p.expect_response('**/upload') as event:
            p.locator('.dropzone').dispatch_event('drop',dict(dataTransfer=data))
        assert event.value.ok
        p.locator('#toSandbox').click()
        p.locator('#enterMeeting').click()
        p.locator('#currentQuestion').wait_for()
        p.locator('[data-jump]').select_option("7")
        p.wait_for_timeout(380)
        p.locator('#draft').fill("请保留本页作为核注。")
        with p.expect_response('**/respond') as event:
            p.locator('#speak').click()
        assert event.value.ok and event.value.request.post_data_json['activePage']==7
        p.locator('#finish').click()
        if p.locator('[data-act="confirm"]').count():
            p.locator('[data-act="confirm"]').click()
        p.locator('body[data-stage="3"]').wait_for()
        assert not errors,errors
        browser.close()

if __name__=='__main__':
    extension()
    launch(sys.argv[1])
