"""Local browser test only. Generate a synthetic 67-slide validation deck.
Each page has a distinct text marker, plus a hidden claim, an off-canvas text
box and notes. Exercise only local PPT import, manual anchors and page review.
"""
import sys, json, time,re
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from playwright.sync_api import sync_playwright
out=Path(sys.argv[2] if len(sys.argv)>2 else 'scratch/six/long')
out.mkdir(exist_ok=True,parents=True)
test=out/'synthetic-67.pptx'
url='http://127.0.0.1:'+str(int(sys.argv[1]) if len(sys.argv)>1 else 3610)
log={'case':'67 页本地合成用例','test':'原页、隐藏内容、跨页核注、离场、离线报告重开','source':'synthetic','engine':'demo','nonlocal':0}

def build():
    deck=Presentation()
    deck.slide_width=Inches(13.33);deck.slide_height=Inches(7.5)
    deck.core_properties.author='CONTRA synthetic test'
    anchors={
    3:('首批试点的范围','本期只选付费规则统一的门店试核，配送补差仍留在业务部门。','一次月结结束后，比较试核时长和补差返工量。'),
    17:('原系统投入与后续改造','仓配系统已覆盖常规付款。先核实季末返还的对账缺口，再讨论改造。','新增投入尚未获批。'),
    28:('共享人员职责与属地分工','区域团队继续判断合同例外，共享组只提供差异分析。','总部须保留独立的复核能力。'),
    41:('人效测算与现金收益','每季释放的分析工时不能直接抵减外包费用。','固定包干合约在续期前仍须足额支付。'),
    58:('后续签约和扩围权限','本次审议只覆盖试核，不涉及扩围或采购签约。','扩大范围须另行提报。'),
    64:('试核结论的适用范围','配送补差仍按原权责处理。常规门店试核成功不代表可以扩大范围。','与第3页的试点对象分别列明。')}
    for i in range(1,68):
        slide=deck.slides.add_slide(deck.slide_layouts[6])
        if i==44:slide._element.set("show","0")
        def text(x,y,w,h,s,size=20,color='143D36',bold=False):
            f=slide.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h)).text_frame
            f.word_wrap=True
            r=f.paragraphs[0].add_run()
            r.text=s;r.font.name='Noto Sans CJK SC';r.font.size=Pt(size);r.font.bold=bold
            r.font.color.rgb=RGBColor.from_string(color)
        title,body,note=anchors.get(i,(f'区域快照　·　记录 {i:02d}','区域公司按原结算安排保留既有账务。','本页仅列示地区背景，不改变本期建议。'))
        text(.65,.47,11.8,.75,f'虚构长稿　/　材料定位 {i:02d}　/　共 67 页',15,'58706A')
        text(.65,1.33,11.9,1.2,title,32,bold=True)
        text(.65,3.01,12,1.7,body,23)
        text(.65,5.48,11.6,.95,note,18,'A44022')
        if i==44:text(.65,6.4,11,.82,'隐藏看板已批八百万元',16)
        text(14.5,1.2,8,1.2,'画布外旁证独有九百万元',20)
        slide.notes_slide.notes_text_frame.text='讲者备注专用一千万元'
    deck.save(test)

def run(pw):
    br=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-background-networking'])
    p=br.new_page(viewport={'width':1366,'height':768},accept_downloads=True)
    p.set_default_timeout(14000)
    L=p.locator
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    def stop(r):
        x=r.request
        if x.url.startswith(url+'/') and (x.method=='GET' or x.url.endswith('/upload') or
          (x.url.endswith(('/respond','/minutes')) and x.post_data_json['engine']['provider']=='demo')):
            return r.continue_()
        log['nonlocal']+=1
        r.abort()
    p.route('**/*',stop)
    p.goto(url);L('#toSandbox').wait_for()
    def act(a):L('[data-act="'+a+'"]:visible').first.click()
    def snap(name):p.screenshot(path=out/(name+'.png'))
    t=time.time()
    with p.expect_response('**/v6-api/upload',timeout=125000)as req:
        L('#file').set_input_files(test)
    r=req.value
    log['uploadStatus']=r.status
    assert r.ok, r.text()[:140]
    doc=r.json()
    log.update(elapsed=round(time.time()-t,1),pages=len(doc['pages']),hidden=[x['p'] for x in doc['pages'] if x['kind']=='hidden'],
        originalImages=sum(1 for i in doc['images'] if i),automaticTopics=doc['topics'],allowedExternal=doc['authorized'])
    assert not doc['synthetic'] and not doc['authorized'] and log['pages']==67 and log['hidden']==[44]
    text=''.join(x['text']for x in doc['pages'])
    assert all(v not in text for v in ['九百万元','一千万元','八百万元','画布外','讲者备注','隐藏看板'])
    assert all(f'材料定位 {x["p"]:02d}'in x['text']for x in doc['pages']if x['p']!=44)
    log['protected']={'offCanvas':True,'speakerNotes':True,'hiddenSlide':True}
    L('#source').filter(has_text='synthetic-67').wait_for()
    L('#goal').fill('今天只讨论常规门店的首批范围，请先把可以验证的业务和不属于本期的补差分开。')
    act('topics')
    # A hidden slide is not an admissible source.
    p.get_by_label('页码 1',exact=True).fill('44')
    act('topics-save')
    assert '有正文' in L('#operror').inner_text()
    log['hiddenRejected']=True
    log['confirmedRefs']=['3,64','17','28','41','58']
    for n,v in enumerate(log['confirmedRefs'],1):
        p.get_by_label('页码 '+str(n),exact=True).fill(v)
    act('topics-save')
    act('step:1');L('#enterMeeting').click()
    L('#speak').wait_for()
    L('#main [data-jump="page"]').select_option('64')
    assert [int(x[1:])for x in L('#main .paper-mini span').all_inner_texts()]==list(range(61,68))
    log['adjacent']=list(range(61,68))
    snap('01-neighbors')
    act('note')
    L('#annotation').fill('P64 的补差仍归原单位。P3 门店范围不能扩大到配送补差。')
    L('dialog [data-jump="doc"]').select_option('3')
    assert '补差' in L('#annotation').input_value()
    snap('02-recheck')
    act('log-note')
    L('#draft').fill('建议只试核常规门店，配送补差仍留在区域。一个月结后再分别比较返工和时间。')
    with p.expect_response('**/v6-api/respond')as e:act('send')
    assert e.value.ok
    log['turn']=e.value.json()
    assert not log['turn']['engine']['live']
    act('finish')
    L('#download').wait_for()
    assert 'P64 的补差' in L('#main').inner_text()
    with p.expect_download()as dv:L('#download').click()
    dv.value.save_as(out/'report.html')
    # Verify the report offline, with scripts disabled and no origin.
    static=br.new_page(java_script_enabled=False)
    static.route('**/*',lambda r:r.abort())
    static.set_content((out/'report.html').read_text())
    ids=static.locator('figure').evaluate_all('els=>els.map(e=>e.id)')
    log['reportAppendix']=ids
    assert 'source-64'in ids and 'source-3'in ids
    assert all('讲者备注' not in x for x in static.locator('body').all_text_contents())
    assert not log['nonlocal']and not errors
    br.close()
    log['passed']=True
try:
    build()
    with sync_playwright()as pw:run(pw)
finally:
    (out/'test.json').write_text(json.dumps(log,ensure_ascii=False,indent=2))
    print({k:v for k,v in log.items()if k not in ['turn','automaticTopics']})
