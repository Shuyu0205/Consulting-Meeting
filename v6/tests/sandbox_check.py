"""Stakeholder setup controls only. The browser receives the two frontend assets
via local route fulfillment. No credential, inference, client deck or external service.
Run python3 -B v6/tests/sandbox_check.py [artifact-directory].
"""
from pathlib import Path
import json
import sys
from playwright.sync_api import sync_playwright

HERE=Path(__file__).resolve().parents[1]
BASE="http://127.0.0.1:3611"
OUT=Path(sys.argv[1]) if len(sys.argv)>1 else HERE.parent/'scratch/six/sand/isolated'
OUT.mkdir(exist_ok=True,parents=True)
topics=[{'id':k,'title':v,'refs':[2*i+2]} for i,(k,v) in enumerate([('scope','首批范围'),('system','平台与投入'),('staffing','定编与分工'),('value','收益口径'),('mandate','授权与扩围')])]
HTML="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Stakeholder setup test</title>
<style>*{box-sizing:border-box}body {background:#f4f5f1;margin:0;color:#142f2e;font:15px/1.6 "Noto Sans CJK SC",sans-serif}
button,input,textarea,select{font:inherit;color:inherit}button{background:none;border:0}
main{margin:auto;max-width:1440px;padding:0 clamp(20px,3vw,52px) 32px}
#bar{height:64px;background:white;border-bottom:1px solid #dce2dd;display:flex;align-items:center;padding:0 3vw;gap:24px}#bar small{color:#61716d}
</style><link rel="stylesheet" href="/v6/sandbox.css">
<header id="bar"><b>CONTRA</b><small>6.0 · 沙盘单独验收</small></header><main></main>
<script type="module" src="/setup.js"></script></html>"""
SETUP="""
import {mountSandbox,presetBoard,validateBoard} from "/v6/sandbox.js";
const topics=__TOPICS__;
const board=presetBoard();
window.original=board;
window.preset=presetBoard;
window.validate=validateBoard;
window.store={n:0,entered:[],back:0,last:presetBoard()};
window.load=(b,opts={})=>{
 if(window.dispose)window.dispose();
 window.dispose=mountSandbox(document.querySelector('main'),{
  topics,board:b,onChange:s=>{store.n++;store.last=s},onBack:()=>store.back++,onNext:s=>store.entered.push(s),...opts});
};
load(board);
""".replace('__TOPICS__',json.dumps(topics,ensure_ascii=False))
assets={
    '/':('text/html',HTML),
    '/v6/sandbox.js':('text/javascript',(HERE/'web/sandbox.js').read_text()),
    '/v6/sandbox.css':('text/css',(HERE/'web/sandbox.css').read_text()),
    '/setup.js':('text/javascript',SETUP)
}
class Run:
    def __init__(self,pw):
        self.browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--disable-background-networking','--no-sandbox'])
        self.p=p=self.browser.new_page(viewport=dict(width=1440,height=960))
        self.errors=[]
        self.records={}
        p.on('pageerror',lambda e:self.errors.append(str(e)))
        p.on('console',lambda m:self.errors.append(m.text[:200]) if m.type=='error' else None)
        p.route('**/*',self.route)
        p.set_default_timeout(4000)
        p.goto(BASE+'/')
        p.wait_for_selector('.sd-root')
    def route(self,r):
        url=r.request.url
        name=url[len(BASE):] if url.startswith(BASE+'/') else ''
        if name in assets:
            mime,blob=assets[name]
            r.fulfill(body=blob,content_type=mime+';charset=UTF-8')
        else:
            self.errors.append('unexpected request '+url[:70])
            r.abort()
    def snap(self,name,full=False):
        self.p.wait_for_timeout(100)
        self.p.screenshot(path=OUT/(name+'.png'),full_page=full)
    def size(self,w,h):
        self.p.set_viewport_size(dict(width=w,height=h))
        self.p.wait_for_timeout(100)
    def act(self,name,extra=''):
        self.p.locator('[data-sd="'+name+'"]'+extra+':visible').first.click()
    def read(self,q):
        return self.p.evaluate('()=>('+q+')')
    def get(self,q):
        return self.p.locator(q)
    def enter(self):
        self.p.locator('.sd-actions .sd-go:visible,.sd-mobile .sd-go:visible').click()
    def person(self,id):
        self.act('person','[data-pid="'+id+'"]')
    def field(self,key,txt):
        self.get('[data-field="'+key+'"]').fill(txt)
    def tab(self,k):
        self.act('tab','[data-tab="'+k+'"]')
    def level(self,val):
        self.act('level',f'[data-value="{val}"]')
    def store(self,name):
        self.records[name]=self.read('store.last')
    def wrapcheck(self):
        return self.p.evaluate("""() => {
          const controls = [...document.querySelectorAll('.sd-root button,.sd-role-meta,.sd-outcome,.sd-heading,.sd-dtabs,.sd-profile-head,.sd-board,.sd-detail,.sd-grid')].filter(e=>e.clientWidth>0&&e.scrollWidth>e.clientWidth+2).map(e=>[e.className,e.innerText.slice(0,14),e.scrollWidth,e.clientWidth]);
          const nodes=[...document.querySelectorAll('.sd-map .sd-person,.sd-link')].map(e=>e.getBoundingClientRect());
          const overlap=[];
          nodes.forEach((a,i)=>nodes.forEach((b,j)=>{if(i<j&&Math.min(a.right,b.right)>Math.max(a.left,b.left)+1&&Math.min(a.bottom,b.bottom)>Math.max(a.top,b.top)+1)overlap.push([i,j]);}));
          return {width:innerWidth,delta:document.documentElement.scrollWidth-innerWidth,overlap,controls};
        }""")
    def finish(self):
        self.records['errors']=self.errors
        (OUT/'result.json').write_text(json.dumps(self.records,ensure_ascii=False,indent=2))
        self.browser.close()
        assert not self.errors,self.errors

def setup_checks(z):
    assert z.read('validate(preset())')==''
    assert z.read('validate(preset(1))')==''
    assert z.read('validate({...preset(),people:[]})')!=''
    assert z.read('validate({...preset(),highest:"unknown"})')!=''
    assert z.read('validate({...preset(),relations:[{from:"cfo",to:"cfo",type:"协同"}]})')!=''
    assert z.read('store.n')==0
    z.store('opening')
    z.snap('01-open')
    z.enter()
    assert z.read('JSON.stringify(store.entered[0])===JSON.stringify(original)')
    assert z.read('localStorage.length')==0
    z.person('cto');z.level(2)
    assert z.read('store.last.people[2].powers.system')=='consent'
    assert z.read('store.last.people[2].support')==2
    assert z.read('original.people[2].support')==-1
    z.field('name','卓竹')
    z.field('title','战略发展部总经理')
    z.field('background','集团投资与资产整合')
    z.field('concerns','当前平台是否仍有复用空间？')
    z.field('interests','只申请有增量价值的投资。')
    z.act('topic','[data-topic=system]')
    z.tab('power')
    z.field('boundary','不代替公司立项审批。')
    z.get('select[data-param=powers][data-topic=system]').select_option('approve')
    z.get('select[data-param=influence][data-topic=system]').select_option('1')
    z.act('focus','[data-topic=scope]')
    assert '联批' in z.get('.sd-decision').inner_text()
    z.snap('02-policy')
    z.act('table')
    z.snap('03-matrix')
    z.act('cell','[data-topic=system][data-pid=president]')
    z.get('select[data-param=powers][data-topic=system]').select_option('advise')
    assert z.read('store.last.highest')=='president'
    assert '卓竹批准' in z.get('.sd-decision').inner_text()
    assert '无本项批准权' in z.get('.sd-high small').inner_text()
    z.get('#sd-highest').select_option('')
    assert z.read('store.last.highest')==''
    assert '卓竹批准' in z.get('.sd-decision').inner_text()
    assert '场内获授权者' in z.get('.sd-high small').inner_text()
    z.enter()
    assert z.read('store.entered.length')==2
    assert z.read('store.entered.at(-1).people[2].influence.system')==1
    assert z.read('store.entered.at(-1).people[2].focus.includes("scope")')
    z.store('authority')
    z.act('map');z.person('cfo');z.tab('links');z.snap('04-links')
    z.get('select[data-type="0"]').select_option('依赖')
    z.get('textarea[data-note="0"]').fill('先确认可用预算的明细。')
    z.act('flip','[data-rel="0"]')
    assert z.read('store.last.relations[0].from')=='cfo'
    assert z.read('store.last.relations[0].note').endswith('明细。')
    z.act('unlink','[data-rel="0"]')
    assert z.read('store.last.relations.length')==3
    z.act('pair')
    assert z.read('store.last.relations.length')==4
    z.act('add');z.enter()
    assert z.read('store.entered.length')==2
    assert z.get('.sd-feedback').is_visible()
    z.snap('05-invalid')
    z.field('name','纪乔');z.field('title','制造公司负责人');z.field('concerns','交接后属地是否重复作业？')
    z.level(-1);z.tab('links')
    z.get('[data-peer]').select_option('cfo')
    z.act('pair')
    z.get('textarea[data-note="4"]').fill('一起验证交接前后总工时。')
    z.enter()
    assert z.read('store.entered.length')==3
    z.store('committee')
    z.snap('06-added')
    z.act('save')
    z.get('[name=presetName]').fill('联合评审')
    z.get('.sd-saving [type=submit]').click()
    assert z.read('localStorage.length')==1
    z.act('presets');z.snap('07-presets');z.act('usePreset','[data-built="1"]')
    z.enter()
    assert z.read('store.entered.at(-1).people.every(p=>!Object.values(p.powers).includes("approve"))')
    assert z.read('store.entered.at(-1).highest')==''
    assert '上提' in z.get('.sd-decision').inner_text()
    z.store('external')
    z.act('undo')
    assert z.read('store.last.people.length')==5
    z.person('guest_1');z.get('#sd-highest').select_option('guest_1')
    z.act('remove');z.act('removeYes')
    assert z.read('store.last.people.length')==4 and z.read('store.last.highest')==''
    assert z.read('store.last.relations.every(r=>r.from!=="guest_1"&&r.to!=="guest_1")')
    z.p.reload()
    z.act('presets');z.act('useLocal')
    assert '沿用的权责' in z.get('.sd-message').inner_text()
    assert z.read('store.last.people.length')==5
    assert z.read('store.last.people[4].name')=='纪乔'
    z.act('presets');z.act('deleteLocal');z.act('deleteConfirmed')
    assert z.get('[data-sd=useLocal]').count()==0
    z.act('close')
    z.act('back')
    assert z.read('store.back')==1

def layouts(z):
    z.p.evaluate('load(preset())')
    for w,h in [(1536,864),(1280,800),(1100,768),(968,780),(840,884),(720,840),(560,790),(430,920),(390,844),(360,830),(320,680)]:
        z.size(w,h)
        stat=z.wrapcheck()
        print(stat)
        z.records['map'+str(w)]=stat
        assert stat['delta']==0 and not stat['controls'] and not stat['overlap'],stat
        assert z.get('.sd-link:visible,.sd-mobile-link:visible').count()==4, f'One of four relationship labels is hidden at {w}px'
        if w in [1280,968,390,320]:
            z.snap(str(w)+'-map',True)
        if w==390:
            z.person('cfo');z.level(-2)
            z.tab('power')
            z.get('[data-param=powers][data-topic=scope]').select_option('approve')
            z.snap('08-phone-editor')
            z.enter()
            assert z.read('store.entered.at(-1).people[1].support')==-2
            z.act('table')
            z.snap('09-phone-matrix',True)
            z.act('map')
            z.p.evaluate('load(preset());scrollTo(0,0)')
    z.p.evaluate("""()=>{
      const b=preset();
      for(let n=4;n<8;n++){b.people.push({...b.people[n%3],name:'席位'+n,id:'g'+n});b.relations.push({from:'g'+n,to:'president',type:'汇报',note:'共同核对工作量。'})}
      load(b);scrollTo(0,0);
    }""")
    for w in (1440,1200,1080,952,711,558,390):
        z.size(w,900);stat=z.wrapcheck()
        print('8-seat',stat)
        z.records['large'+str(w)]=stat
        assert stat['delta']==0 and not stat['controls'] and not stat['overlap'],stat
        if w in [1440,1080,390]: z.snap(str(w)+'-large',True)
    assert z.get('[data-sd=add]').is_disabled()
    z.p.evaluate('dispose()')
    assert z.get('.sd-root').count()==0

if __name__=='__main__':
    with sync_playwright() as pw:
        trial=Run(pw)
        try:
            setup_checks(trial)
            layouts(trial)
        except Exception:
            trial.snap('error',True);print('errors',trial.errors);raise
        finally:
            trial.finish()
    print('sandbox checks complete')
