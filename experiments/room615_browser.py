from contextlib import contextmanager
import json
from pathlib import Path
import shutil
import socket
from threading import Thread
import time

from playwright.sync_api import sync_playwright
import uvicorn

import os

from v6.studio615 import app_for, REGISTRY
from v6.tests.test_context614 import synthetic
from experiments.council_receipts import (Receipts, INTRO, MAIN, FIRST, INTERRUPT,
                                            THANKS, CHANGE, CAUTION, WRAP, SUPPORT)

# Run the real UI and backend on an ephemeral loopback port.
# Only infer() is replaced, with artificial replies, never model performance.
output = Path(os.environ['PROOF615']) if os.environ.get('PROOF615') else None
if output:
    output.mkdir(exist_ok=True, parents=True)


@contextmanager
def fixture():
    original = dict(REGISTRY)
    case = synthetic()
    try:
        for key, (port, _) in original.items():
            REGISTRY[key] = port, '人工回执 · '+key
        runtime = Receipts(delay=.125)
        runtime.audit=[]
        app=app_for({case["id"]:case},runtime=runtime,observe=lambda *args:runtime.audit.append(args))
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
            config = uvicorn.Config(app, log_level='warning', access_log=False, proxy_headers=False)
            server = uvicorn.Server(config)
            thread = Thread(target=server.run, kwargs={'sockets': [sock]}, daemon=True)
            thread.start()
            try:
                for _ in range(120):
                    if server.started:
                        break
                    time.sleep(.05)
                assert server.started
                yield 'http://127.0.0.1:'+str(port), runtime
            finally:
                server.should_exit = True
                thread.join(5)
    finally:
        REGISTRY.update(original)



def run(browser, base, runtime, n, demo=False, mobile=False, standalone=None):
    width,height=(390,844) if mobile else (1440,900)
    key=('offline' if standalone else 'demo' if demo else 'receipt')+f'-{n}-{width}'
    client=browser.new_page(viewport=dict(width=width,height=height),locale='zh-CN',
                            device_scale_factor=1,reduced_motion='reduce',offline=bool(standalone))
    client.set_default_timeout(9500)
    if n==3:client.clock.install()
    runtime.audit.clear()
    errors, sent=[],[]
    def restrict(route):
        request=route.request
        if standalone or not request.url.startswith(base+'/'):
            errors.append('unexpected origin')
            return route.abort()
        if request.url.endswith('/api/open'):
            if demo:errors.append('demo called /api/open')
            runtime.register(request.post_data_json['board'])
        if request.url.endswith('/api/turn'):
            args=request.post_data_json
            args.pop('session',None)
            sent.append(args)
        return route.continue_()
    client.route('**/*',restrict)
    client.on('pageerror',lambda e:errors.append(str(e)))
    c,fill,wait,text,val=client.click,client.fill,client.wait_for_selector,client.inner_text,client.input_value
    def current(label):
        step=client.locator('#stage [aria-current="step"]')
        step.filter(has_text=label).wait_for()
        assert step.count()==1 and not client.locator('#pause,#spent,#remaining,#left').count()
    def snap(phase):
        assert client.evaluate('document.documentElement.scrollWidth<=innerWidth'),phase
        if output:
            client.screenshot(path=output/(key+'-'+phase+'.png'),full_page=True)
    def add(index):
        c('#add-person')
        c('[data-preset="'+str(index)+'"]')
        c('#save-seat')
    def assert_count(tag,m):
        assert client.locator(tag+' .t14-seat').count()==m
        boxes=client.locator(tag+' .t14-seat').evaluate_all('a=>a.map(e=>e.getBoundingClientRect().toJSON())')
        assert all(z['x']>=-1 and z['right']<=width+1 for z in boxes)
        assert all(abs(z['x']-w['x'])>18 or abs(z['y']-w['y'])>18 for i,z in enumerate(boxes) for w in boxes[i+1:])
    try:
        if standalone:
            client.set_content(Path(standalone).read_text(encoding='utf-8'))
        else:
            client.goto(base+'/v615/'+('?mode=demo' if demo else '?mode=local'),wait_until='networkidle')
        wait('#start')
        assert_count('#portraits',3)
        if n==3 and not demo:
            add(1)
            client.select_option('#highest','S1')
            c('#portraits [data-id="S1"]')
            c('#remove-person')
            client.select_option('#successor','M')
            c('#confirm-remove')
            assert val('#highest')=='M'
            assert_count('#portraits',3)
        for i in range(n-3):
            add(i)
            assert_count('#portraits',i+4)
        if n==8:assert client.is_disabled('#add-person')
        if n>3 and not demo:
            c('#portraits [data-id="S2"]')
            fill('#boundary','负责巡展协调，不代替合作馆表态。')
            client.select_option('#influence-scope','3')
            client.select_option('#support','1')
            c('.edit-links summary')
            client.select_option('#rel-M','汇报')
            fill('#detail-M','提交首站与续约的取舍。')
            client.select_option('#rel-T','协同')
            fill('#detail-T','与运营联排档期。')
            c('#save-seat')
            client.select_option('#highest','F')
            client.select_option('#highest','M')
        fill('#total','50')
        fill('#opening','3')
        snap('prep')
        c('#start')
        wait('#answer')
        assert_count('#room',n)
        assert '630' in text('#wordcount')
        current('自由陈述')
        assert client.locator('#stage small').all_text_contents()==['0–3 分钟','3–45 分钟','45–50 分钟']
        if n==3:
            fill('#answer','这段自由陈述仍在准备中。')
            stamp=text('#stage')
            client.clock.fast_forward(7_200_000)
            current('自由陈述')
            assert text('#stage')==stamp and val('#answer')=='这段自由陈述仍在准备中。'
            assert not sent
            fill('#answer','')
        client.select_option('#jump','3')
        c('#spread')
        assert client.locator('#sheets .page-art').count()==3
        c('.page-art[data-page="3"]')
        client.keyboard.press('ArrowRight')
        assert 'P4' in text('#modal-title')
        c('.quote-line:has-text("合作馆尚未答复") [data-pin]')
        c('.quote-line:has-text("合作馆尚未答复") [data-take]')
        assert val('#answer').startswith('（P4）')
        fill('#answer','')
        if demo:c('#example-line')
        else:fill('#answer',INTRO)
        c('#send')
        wait('#pickup')
        current('议题讨论')
        if not demo:
            assert FIRST in text('#record') and SUPPORT in text('#record')
            assert INTERRUPT not in text('body')
        assert client.locator('#room .talking').count()==1
        c('#hint')
        wait('#direction')
        c('#hint')
        c('#pickup')
        wait('#main-pickup')
        before=text('#main-pickup')
        snap('floor')
        if demo:c('#example-line')
        else:fill('#answer','  '+MAIN+'\n草稿私注不能进入会议。  ')
        draft=val('#answer')
        wait('#aside-answer')
        current('议题讨论')
        assert not val('#aside-answer')
        if not demo:
            assert INTERRUPT in text('#interjection')
            assert client.locator('#room .talking').get_attribute('data-id')=='T'
        c('#pickup')
        wait('#aside-pickup')
        if demo:c('#aside-example')
        else:fill('#aside-answer',THANKS)
        side=val('#aside-answer')
        snap('aside')
        if not standalone:
            client.reload(wait_until='networkidle')
            wait('#aside-answer')
            assert val('#answer')==draft and val('#aside-answer')==side
            assert text('#aside-pickup')==before
        c('#defer')
        assert text('#main-pickup')==before
        client.select_option('#jump','1')
        c('#return-aside')
        assert val('#aside-answer')==side
        if not demo and n==5:
            c('#aside-send')
            wait('#cancel')
            c('#cancel')
            wait('#cancel',state='hidden')
            assert val('#answer')==draft and val('#aside-answer')==side
            c('#model-settings')
            client.select_option('#model','q3')
            c('#save-model')
        c('#aside-send')
        wait('#before-aside')
        assert val('#answer')==draft and val('#jump')=='1'
        current('议题讨论')
        assert text('#main-pickup')==before
        c('#before-aside')
        assert side in text('#modal') and '草稿私注' not in text('#modal')
        client.keyboard.press('Escape')
        if not demo:
            assert CHANGE in text('#record') and CAUTION in text('#record')
            assert client.locator('#room [data-id=T]').get_attribute('data-trust')=='1'
            assert client.locator('#room [data-id=M]').get_attribute('data-trust')=='0'
            assert client.locator('#room [data-id=T]').get_attribute('data-echo')=='反对'
            assert client.locator('#room [data-id='+runtime.helper+']').get_attribute('data-addressed')=='true'
            if n>3:
                c('#room [data-id="S1"]')
                assert SUPPORT in text('#modal')
                snap('heard')
                client.keyboard.press('Escape')
        c('#see-links')
        wait('#modal')
        assert '总裁' in text('#modal')
        client.keyboard.press('Escape')
        c('#pickup')
        assert text('#main-pickup')!=before
        snap('resume')
        if demo:c('#example-line')
        else:fill('#answer',MAIN)
        c('#send')
        current('意见回顾')
        c('#end')
        snap('minutes')
        with client.expect_download() as handle:c('#save-record')
        minutes=handle.value.path().read_text()
        assert minutes.count(side)==1 and '个人标注' in minutes and '草稿私注' not in minutes
        assert '承接' in minutes
        assert '计划会期 50 分钟' in minutes and '已用' not in minutes
        if demo:assert not sent and '情景演示' in minutes
        else:
            assert WRAP in minutes and CHANGE in minutes and SUPPORT in minutes
            assert '草稿私注' not in json.dumps(sent,ensure_ascii=False)
            assert [q['pickup'] for q in sent]==([0,1,1,2] if n==5 else [0,1,2])
            assert [q['model'] for q in sent]==(['q35','q35','q3','q3'] if n==5 else ['q35']*3)
            assert len(runtime.audit)==3
            if output:
                log=[dict(sent=x[3],requests=len(x[2]),blocked=x[1]['exclusions']) for x in runtime.audit]
                (output/(key+'.json')).write_text(json.dumps(log,ensure_ascii=False,indent=2))
        assert not errors,errors
        if output:(output/(key+'.txt')).write_text(minutes)
        print('OK',key,'dual drafts, citations, focus, pickup, minutes. model calls = 0',flush=True)
    except Exception:
        print(key,errors,text('body')[-500:],flush=True)
        if output:client.screenshot(path=output/(key+'-failure.png'),full_page=True)
        raise
    finally:client.close()


if __name__=='__main__':
    with sync_playwright() as p, fixture() as (origin,engine):
        browser=p.chromium.launch(executable_path=shutil.which('chromium') or shutil.which('google-chrome'),
                                    args=['--disable-background-networking','--disable-dev-shm-usage'])
        try:
            for seats in (3,5,8):
                run(browser,origin,engine,seats)
            run(browser,origin,engine,8,demo=True,mobile=True)
            portable=os.environ.get('PORTABLE615')
            if portable:
                for seats in range(3,9):
                    run(browser,origin,engine,seats,demo=True,mobile=(seats==7),standalone=portable)
        finally:browser.close()
