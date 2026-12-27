"""Synthetic browser acceptance. OpenAI & compatible HTTPS transports are both mocked."""
import os, time, json, socket
from threading import Thread
from pathlib import Path
import uvicorn
from playwright.sync_api import sync_playwright
from .fake_provider615 import Fake,synthetic
from .council_receipts import INTRO,THANKS,MAIN,CHANGE,FIRST
from v6.studio615 import app_for

def check(b,url,g):
    p=b.new_page(viewport={'width':1440,'height':940},locale='zh-CN',reduced_motion='reduce')
    p.set_default_timeout(9000)
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.route('**/*',lambda r:r.continue_() if r.request.url.startswith(url+'/') else r.abort())
    dest=Path(os.environ['PROOF615']) if os.environ.get('PROOF615') else None
    def snap(k):
        if dest:
            dest.mkdir(exist_ok=True,parents=True)
            p.screenshot(path=dest/(k+'.png'),full_page=True)
    def click(k):p.click('#'+k)
    def wait(k):p.wait_for_selector('#'+k)
    def permit():
        wait('approve-send')
        assert not p.is_checked('#approve-send') and p.is_disabled('#confirm-release')
        snap('consent')
        p.check('#approve-send');click('confirm-release')
    try:
        p.goto(url+'/',wait_until='networkidle')
        wait('import-file');assert not g.trace
        click('model-settings');click('fetch-models')
        p.select_option('#model-list','gpt-test')
        p.once('dialog',lambda d:d.dismiss());click('probe')
        assert len(g.trace)==1
        snap('models')
        click('apply-engine')
        with p.expect_file_chooser() as up:click('import-file')
        up.value.set_files(str(Path('examples613/demo.pptx').resolve()))
        p.wait_for_selector('#remove-file',timeout=80000)
        click('model-settings')
        p.select_option('#ms-scope','F')
        p.wait_for_selector('#ms-inherit')
        p.click('[data-provider="compatible"]');click('fetch-models')
        p.select_option('#model-list','partner-test');click('apply-engine')
        assert len(g.trace)==2
        click('start');wait('answer')
        p.select_option('#jump','3');click('spread')
        p.click('.page-art[data-page="3"]');p.keyboard.press('ArrowRight')
        p.click('.quote-line:has-text("合作馆尚未答复") [data-pin]');p.keyboard.press('Escape')
        p.fill('#answer',INTRO);click('send');wait('approve-send')
        assert len(g.trace)==2
        click('release-back');assert p.input_value('#answer')==INTRO
        click('send');permit()
        wait('pickup')
        assert FIRST in p.inner_text('#record')
        assert len(g.trace)==12 and sum(x.get('model')=='partner-test' for x in g.trace)==3
        click('pickup')
        draft=MAIN+'草稿私注不能进入会议。'
        p.fill('#answer',draft);wait('aside-answer');p.fill('#aside-answer',THANKS);snap('aside')
        click('model-settings');wait('api-model')
        assert 'gpt-test' in p.inner_text('#ms-actual')
        p.fill('#api-model','gpt-meeting');click('apply-engine')
        p.wait_for_selector('#settings-dialog',state='detached')
        assert p.inner_text('#release')=='外发关闭'
        assert p.input_value('#answer')==draft and p.input_value('#aside-answer')==THANKS
        click('aside-send');permit()
        p.wait_for_selector('#aside-answer',state='hidden')
        assert p.input_value('#answer')==draft
        assert CHANGE in p.inner_text('#record')
        assert sum(x.get('model')=='gpt-meeting' for x in g.trace)==5
        snap('resumed')
        p.reload(wait_until='networkidle');wait('answer')
        assert p.input_value('#answer')==draft and p.inner_text('#release')=='外发关闭'
        p.fill('#answer',MAIN)
        g.error='rate';click('send');permit()
        p.wait_for_selector('#status.error')
        assert '429' in p.inner_text('#status') and p.input_value('#answer')==MAIN
        assert 'releaseToken' not in p.evaluate('()=>JSON.stringify(sessionStorage)')
        snap('failed')
        g.error=None;click('send');permit()
        p.wait_for_selector('#stage [aria-current]:has-text("意见回顾")')
        click('end')
        with p.expect_download() as down:click('save-record')
        text=down.value.path().read_text()
        assert THANKS in text and MAIN in text and '个人标注' in text
        assert '草稿私注' not in text and 'gpt-meeting' in text and 'partner-test' in text
        assert not errors,errors
        click('new-session');wait('start')
        print('PASS mock HTTP · import / per-seat routing / permission / aside / model change / reload / 429 / minutes',flush=True)
    except Exception:
        print('page errors',errors,'events',len(g.trace),flush=True)
        print(p.locator('body').inner_text()[-485:],flush=True)
        snap('failure');raise
    finally:p.close()

def main():
    sample=synthetic()
    with Fake().isolated() as g, socket.socket() as sock, sync_playwright() as pw:
        app=app_for({sample['id']:sample},gateway=g,official=True)
        sock.bind(('127.0.0.1',0))
        server=uvicorn.Server(uvicorn.Config(app,access_log=False,log_level='warning',proxy_headers=False))
        task=Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True);task.start()
        while not server.started:time.sleep(.03)
        b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-background-networking','--disable-dev-shm-usage'])
        try:check(b,'http://127.0.0.1:'+str(sock.getsockname()[1]),g)
        finally:
            b.close();server.should_exit=True;task.join(timeout=5)

if __name__=='__main__':main()
