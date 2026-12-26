"""Use an explicitly synthetic Chinese WAV and Chromium's fake capture device.
Exercise the bundled dictation client, PCM transport, local ASR and 6.0 meeting.
No user audio, API, environment values or browser sessions are used.
"""
import sys,wave,json,os,time
from pathlib import Path
from playwright.sync_api import sync_playwright

if len(sys.argv)<4:
    raise SystemExit('Provide a synthetic WAV outside the repository as argument 3.')
clip=Path(sys.argv[3]).resolve(strict=True)
url='http://127.0.0.1:'+str(int(sys.argv[1])if len(sys.argv)>1 else 3610)
out=Path(sys.argv[2] if len(sys.argv)>2 else 'scratch/six/voice')
out.mkdir(parents=True,exist_ok=True)
record={"type":"合成普通话 WAV → Chromium 虚拟麦克风 → 本机 SenseVoice → 草稿 → 人工编辑与提交",
        "original":"这笔投资还需要核实，不能当成确定收益。","browserDevice":"synthetic","liveHeadset":False}
def log():
    (out/'results.json').write_text(json.dumps(record,ensure_ascii=False,indent=2))
def run(pw,allow):
    # Chromium always uses a simulated audio capture device. Empty permissions = deny.
    b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=[
        '--no-sandbox','--use-fake-device-for-media-stream','--disable-background-networking',
        '--use-file-for-fake-audio-capture='+str(clip)+'%noloop'])
    ctx=b.new_context(permissions=['microphone'] if allow else [],viewport={'width':1366,'height':820})
    p=ctx.new_page()
    p.set_default_timeout(14000)
    blocked=[];errs=[];calls=[]
    def route(r):
        if r.request.url.startswith(url+'/'):r.continue_()
        else:blocked.append('blocked');r.abort()
    p.route('**/*',route)
    p.on('pageerror',lambda e:errs.append(str(e)))
    p.on('response',lambda r:calls.append((r.request.method,r.url.removeprefix(url),r.status))if '-api/' in r.url else None)
    l=p.locator
    def snap(name):p.screenshot(path=out/(name+'.png'))
    p.goto(url);l('#toSandbox').click();l('#enterMeeting').click();l('#mic').wait_for()
    p.bring_to_front()
    assert l('#voicepane').is_hidden() and not any('speech'in x[1]for x in calls)
    p.evaluate('''window.usedTracks=[];
       const old=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
       navigator.mediaDevices.getUserMedia=async c=>{
         let s=await old(c);window.usedTracks.push(...s.getTracks());return s
       };true''')
    l('#mic').click()
    try:
        if allow:
            l('#mic[aria-pressed="true"]').wait_for()
            assert l('#speak').is_disabled()
            snap('01-recording')
            with wave.open(str(clip)) as wav:sec=wav.getnframes()/wav.getframerate()
            p.wait_for_timeout(round(sec*1000))
            l('#mic').click()
            l('#cancelMic').wait_for(state='hidden')
            text=l('#draft').input_value()
            record['transcribed']=text
            assert text and l('#draft').is_editable()
            assert len([v for v in calls if v[1].endswith('/respond')])==1
            assert any(v[0]=='POST' and 'speech' in v[1] and v[2]==200 for v in calls)
            record['beforeSubmit']=l('#voicepane').inner_text()
            snap('02-draft')
            l('#mic').click();l('#mic[aria-pressed="true"]').wait_for()
            p.wait_for_timeout(370);l('#cancelMic').click();p.wait_for_timeout(440)
            assert l('#draft').input_value()==text
            assert p.evaluate('usedTracks.length>=2 && usedTracks.every(t=>t.readyState==="ended")')
            record['cancel_kept_text']=True
            record['all_tracks_stopped']=True
            edited='这笔投资还需要核实，不能当成确定收益。建议海川先试标准应付，望岚只核对样本，不承诺扩围。'
            l('#draft').fill(edited)
            with p.expect_response('**/v6-api/respond')as ev:l('#speak').click()
            r=ev.value
            assert r.request.post_data_json['answer']==edited and r.ok
            assert not r.json()['engine']['live']
            record['edited_submission']=edited
            record['decision']=r.json()['decision']
            p.wait_for_timeout(300);snap('03-submitted')
        else:
            l('#voicepane').wait_for()
            p.wait_for_function('''()=>!document.querySelector('#draft').readOnly && document.querySelector('#cancelMic').hidden''')
            record['denied']=l('#voicepane').inner_text()
            assert '键盘'in record['denied'] or '权限'in record['denied'] or '拒绝'in record['denied']
            assert not any(v[0]=='POST' and 'speech' in v[1]for v in calls)
            l('#draft').fill('先在海川试核标准应付，保留属地原账。')
            assert l('#speak').is_enabled()
            snap('04-denied')
            record['keyboard_available']=True
        assert not errs and not blocked
    finally:
        record['allow' if allow else 'reject']={'calls':calls,'errors':errs,'nonlocal':len(blocked),'status':l('#voicepane').inner_text()}
        snap('end-'+str(allow))
        log();b.close()
with sync_playwright()as pw:
    run(pw,True)
    run(pw,False)
record['passed']=True;log();print(json.dumps(record,ensure_ascii=False))
