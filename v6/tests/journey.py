"""Black-box Playwright acceptance for a running LOCAL instance of CONTRA.

python3 -B v6/tests/journey.py --port 3610
Fresh contexts, only synthetic slides. Disallow network requests to other origins
and reject every provider except demo. Save observed replies, not expected text.
"""
from argparse import ArgumentParser
from datetime import datetime, timezone
import json
from hashlib import sha256
from pathlib import Path
import re
import traceback
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright
from journey_audit import audit

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1] / 'scratch' / 'six' / 'fixture'
import sys
sys.path.insert(0, str(HERE.parents[1]))
from v6.examples import build
TPL = {"name": "fixture-procurement.pptx", "mimeType": "application/vnd.openxmlformats-officedocument.presentationml.presentation", "buffer": build("procurement")}
DECISIONS = {
    'scope':'中心接收整张单并跟办，业务确认归两厂，超标的住宿由总部判断。建议按员工提交到到账的时长衡量，不掩盖初审前的等待。',
    'system':'建议先试改费控。ERP 没有回执先查原凭证，不把未知当失败重付。只有现有通道已闭环而岗位隔离仍不足，才另议采购。',
    'staffing':'只作七人试排。独立复核无人替岗就停收，跟属地逐笔交接在途单，不能让组长代替一整天复核。',
    'value':'64 小时是测算的产能，不是现金收益。两厂同单对照，连同属地留工和借出组加班一起看，再决定是否延长验证。',
    'mandate':'仅同意两周隔离的影子验证。原通道唯一，影子侧无写账和支付权限。若仍有员工追单或无法证明不重付，就维持属地。'
}
NOTES = {
    'scope': (6, '初审计时起点不能代替员工等待起点。'),
    'system': (12, '回执中断不能直接重发。'),
    'staffing': (9, '复核缺岗要单独准备替岗。'),
    'value': (14, '产能释放不能直接转为现金节省。'),
    'mandate': (15, '不提前承诺真实移交。')
}
OTHER = {
    'scope': '先做八周，沅宁只核对按件验收的常规耗材。南澈按套计价，退一件怎么算还不清楚，所以只给样本。急用替代品继续由院区处理。',
    'system': '18万元是供应商门户的年费报价，还没有报批。建议沿用现有采购系统，先把退货折让的合同口径谈清楚，再看是不是还需要新平台。',
    'staffing': '共享组只核对数量和单价。换货能否接受由院区使用部门决定，院区财务据此决定扣款。供应商有异议时，采购部再复核条款。',
    'value': '按每月800条测算，总工时从56降到44，里面已经含院区多用的4小时。外包还是年包，续约价格没降之前，这12小时不能算现金收益。',
    'mandate': '两期完整账单都通过再议扩大。若八周拿不到第二期账单，另报延期。门户采购仍需单独审议。'
}
ALT_REFS = [('两家院区怎么试', 1), ('供应商门户', 3), ('验收与扣款', 2), ('补证工时', 4), ('试点续期与扩围', 5)]


class Journey:
    def __init__(self, ctx, base, folder, case):
        self.base = base
        self.p = ctx.new_page()
        self.p.set_default_timeout(10000)
        self.dir = folder / case
        self.dir.mkdir()
        self.case = case
        self.upload = case == 'upload'
        self.events, self.failures, self.blocks = [], [], []
        self.log = dict(case=case, events=self.events, failures=self.failures, blocked=self.blocks,
                        viewedAt=datetime.now(timezone.utc).isoformat(), viewport=self.p.viewport_size,
                        browser=ctx.browser.version)
        self.p.on('pageerror', lambda e: self.failures.append(str(e)))
        ctx.route('**/*', self.guard)

    def guard(self, route):
        req = route.request
        path = urlparse(req.url).path
        allowed = req.url.startswith(self.base+'/') and req.method in ('GET', 'HEAD')
        if req.url.startswith(self.base+'/v6-api/') and req.method == 'POST':
            if path == '/v6-api/upload':
                allowed = self.upload
            elif path.split('/')[-1] in ('agenda', 'respond', 'minutes', 'compare'):
                payload = req.post_data_json
                ctx = payload.get('ctx', payload)
                allowed = ctx['engine']['provider'] == 'demo' and not ctx.get('permissions')
        if allowed:
            return route.continue_()
        self.blocks.append(path)
        route.abort()

    def expect(self, condition, description):
        if not condition:
            self.failures.append(description)

    def snap(self, name, full=False):
        self.p.screenshot(path=self.dir / (name+'.png'), full_page=full, animations='disabled')
        buttons = self.p.evaluate("""() => {
          const result = {};
          for (const id of ['#toSandbox','#enterMeeting','[data-sd="mobileNext"]','#speak','#finish','#download']) {
            const el = document.querySelector(id);
            if (!el || !el.getClientRects().length || document.querySelector('dialog[open]')) continue;
            const r = el.getBoundingClientRect(), x = (r.left+r.right)/2, y=(r.top+r.bottom)/2;
            result[id] = {label: el.innerText.trim(), top:Math.round(r.top),bottom:Math.round(r.bottom),
                inside:r.top>=0 && r.bottom<=innerHeight && r.left>=0 && r.right<=innerWidth,
                centerClear:el.contains(document.elementFromPoint(x,y)),
                disabled:el.disabled, scrollY, innerHeight, innerWidth};
          }
          return result;
        }""")
        if buttons:
            self.log.setdefault('buttons', {})[name] = buttons
        if name in ['01-prep','04-opening','06-answer-1']:
            self.log.setdefault('viewportMetrics', {})[name] = self.p.evaluate("""() => {
              const bottom = selector => Math.round(document.querySelector(selector)?.getBoundingClientRect().bottom) || null;
              return {height:innerHeight, next:bottom('#toSandbox'), submit:bottom('#speak'),
                      decision:bottom('.checkpoint'), width:Math.round(document.querySelector('.page-image')?.clientWidth)||null}
            }""")
        self.expect(self.p.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), '页面横向溢出 '+name)

    def act(self, key):
        self.p.locator(f'[data-act="{key}"]:visible').first.click()

    def call(self, op, trigger):
        with self.p.expect_response(self.base+'/v6-api/'+op, timeout=40000) as response:
            trigger()
        reply = response.value
        if not reply.ok:
            raise RuntimeError((op, reply.status, reply.json().get('detail')))
        body = reply.json()
        self.p.locator('#progress').wait_for(state='hidden')
        if op not in ('respond', 'minutes'):
            return body
        # Do not store deckSeal, any configuration fields or raw HTTP headers.
        sent = reply.request.post_data_json
        if 'board' not in self.log:
            for name in ['board','goal','topics']:
                self.log[name] = sent[name]
        self.expect(not body['engine'].get('live'), 'Unexpected external engine')
        event = dict(operation=op, manual=sent.get('manual',''), question=sent.get('prompt'),
                     respondingTo=sent.get('respondingTo',False),
                     answer=sent.get('answer'), notes=sent['notes'], result=body)
        self.events.append(event)
        if op == 'respond':
            q = body['next']
            self.prompt = q
            self.p.locator('#currentQuestion').wait_for()
            self.expect(self.p.locator('#currentQuestion').inner_text().strip() == q['text'].strip(),
                        '实际显示问题与回应不符')
            self.expect(self.p.locator('#deckview select').input_value() == str(q['refs'][0]),
                        '首引页与当前页错位')
            event['flow'] = ('开场' if not event['question'] else '手动切换' if event['manual'] else
                             '自动换题' if q['topic'] != event['question']['topic'] else '自动接话')
            self.expect(bool(q['refs']), '缺少原页引用')
            for evidence in (body.get('judgment') or {}).get('evidence', []):
                source = self.pages[evidence['p']-1]['text']
                self.expect(evidence['quote'] in source, '未逐字命中原页 '+str(evidence))
            if sent.get('answer') and self.case == 'review':
                self.expect(body['decision']['code'] not in ['advance', 'local'], '无批准权场景出现批准')
        return body

    def prepare(self):
        p = self.p
        data = self.call('example', lambda: p.goto(self.base+'/v6/'))
        p.locator('#toSandbox').wait_for()
        if self.upload:
            with p.expect_file_chooser() as chooser:
                p.locator('#upload').click()
            data = self.call('upload', lambda: chooser.value.set_files(TPL))
            self.expect(not data['synthetic'] and not data['authorized'], '独立上传案被误认作已授权示例')
            self.snap('00-upload-suggestions')
            p.locator('#goal').fill('决定院区耗材的对账口径、试点续期条件和门户投资边界。')
            self.act('topics')
            for i,(label,ref) in enumerate(ALT_REFS, 1):
                p.get_by_label('议题 '+str(i),exact=True).fill(label)
                p.get_by_label('页码 '+str(i),exact=True).fill(str(ref))
            self.act('topics-save')
        self.log['suggested'] = data['topics']
        self.log['images'] = [sha256(x.encode()).hexdigest() for x in data['images']]
        self.pages = data['pages']
        self.expect(len(self.pages) == (5 if self.upload else 16), '方案页数异常')
        self.snap('01-prep')
        p.locator('#toSandbox').click()
        p.locator('#enterMeeting:visible, [data-sd="mobileNext"]:visible').first.wait_for()
        if self.case == 'review':
            p.locator('[data-sd="presets"]').click()
            p.locator('[data-built="1"]').click()
            self.expect(p.locator('#sd-highest').input_value() == '', '未切到场外决策人')
        if self.upload:
            p.get_by_label('姓名或代称',exact=True).fill('叶宁')
            p.get_by_label('职务',exact=True).fill('运营总经理')
            p.locator('[data-field="background"]').fill('负责过区域性耗材采购整合和院区服务质量管理。')
            p.locator('[data-field="interests"]').fill('先让院区不再为账单反复补交材料。')
            p.locator('[data-field="concerns"]').fill('采购端省下的时间会不会转嫁给院区？')
            p.locator('[data-sd="level"][data-value="-1"]').click()
        self.snap('02-board')
        p.locator('[data-sd="table"]').click()
        self.snap('03-authority')
        self.call('respond', lambda: p.locator('#enterMeeting:visible, [data-sd="mobileNext"]:visible').first.click())
        self.snap('04-opening')
        first = self.events[-1]['result']['positions']
        shown = {x['id']:x['support'] for x in first}
        configured = {x['id']:x['support'] for x in self.log['board']['people']}
        self.expect(shown == configured, '开场时展示的支持度与设定不符')
        self.expect('本地引导' in p.locator('#bottom').inner_text(), '缺少本地模式说明')

    def annotate(self):
        p = self.p
        ref, text = (4, '外包合同按年计价，先不认列现金节省。') if self.upload else NOTES[self.prompt['topic']]
        self.note = text
        p.locator('#deckview select').select_option(str(ref))
        image = p.locator('.paper-sheet[aria-current=page] img')
        image.evaluate("img=>img.decode()")
        self.expect(image.get_attribute('alt').endswith('P'+str(ref)), '翻页后原图错位')
        self.expect(image.evaluate('img => img.naturalWidth') >= 740, '原图分辨率异常')
        p.locator('.paper-sheet[aria-current=page] button').click()
        target = ref+3 if ref+3 <= len(self.pages) else ref-3
        p.locator(f'#modal .thumb[data-act="zoom:{target}"]').click()
        self.expect(p.locator('#modal select').input_value()==str(target), '相邻三页未跳转')
        p.locator(f'#modal .thumb[data-act="zoom:{ref}"]').click()
        self.act('pin-note')
        p.locator('#intent').select_option(label='保留意见')
        p.locator('#annotation').fill(text)
        self.snap('05-note')
        self.act('log-note')
        self.expect(not p.locator('#draft').input_value(), '仅记核注意外写入草稿')
        p.locator('#toast').wait_for(state='hidden')

    def close(self):
        if self.blocks:
            self.failures.append('存在被浏览器拦截的请求')
        (self.dir/'trace.json').write_text(json.dumps(self.log,ensure_ascii=False,indent=2))
        print(self.case, len(self.events), 'calls', self.failures, flush=True)

    def speak(self, text, n):
        p = self.p
        p.locator('#draft').fill(text)
        reply = self.call('respond', lambda: p.locator('#speak').click())
        self.expect(self.events[-1]['answer'] == text, '问题与发言未一一记录')
        self.expect(self.events[-1]['notes'][0]['text'] == self.note, '核注丢失')
        self.expect(self.p.locator('#draft').input_value() == '', '提交后草稿未清空')
        self.expect(reply['decision']['label'] in p.locator('.checkpoint').inner_text(), '决策未显示')
        self.snap('06-answer-'+str(n))

    def jump(self, key):
        before = {x['id']: x['support'] for x in self.events[-1]['result']['positions']}
        self.act('agenda-list')
        reply = self.call('respond', lambda: self.act('jump:'+key))
        after = {x['id']: x['support'] for x in reply['positions']}
        self.expect(before == after, '手动换题意外改变立场')
        self.expect(key == self.prompt['topic'], '切换议题没有生效')

    def discuss(self):
        self.annotate()
        self.act('hint')
        self.expect(self.p.locator('.hint').inner_text() == self.prompt['hint'], '提示内容不匹配')
        self.act('hint')
        used = set()
        answers = OTHER if self.upload else DECISIONS
        if not self.upload:
            self.speak('我们会拉通各方，充分协同，把所有关键风险都管好。', 0)
        # Do not prescribe the speaking order. Let the client move naturally;
        # when the same item comes up again the facilitator redirects once.
        for i in range(1, len(answers)+1):
            if self.prompt['topic'] in used:
                self.jump(next(k for k in answers if k not in used))
            key = self.prompt['topic']
            self.speak(answers[key], i)
            used.add(key)
        self.act('timeline')
        self.snap('07-history')
        self.act('close')
        self.act('rights')
        if self.case == 'review':
            target = 'approve'
        else:
            target = 'advise'
        for selector in self.p.locator('#modal select[data-person="president"]').all():
            selector.select_option(target)
        changes = self.call('compare', lambda: self.act('compare'))
        self.log['powerComparison'] = changes
        self.expect(set(changes) == used, '权限对照缺少已议事项')
        self.snap('08-compare')
        self.act('close')

    def review(self):
        p = self.p
        self.call('minutes', lambda: self.act('finish'))
        p.locator('body[data-stage="3"]').wait_for()
        self.snap('09-report', True)
        report = p.locator('#main').inner_text()
        (self.dir/'review.txt').write_text(report)
        self.expect('离场' in report and '模拟' in p.locator('body').inner_text(), '缺少模拟标示')
        if self.upload:
            self.expect(not re.search('海川制造|南京中心|望岚商贸|澜序实业', report), '独立上传报告混入示例')
            self.expect('叶宁' in report, '自定义参会人未进入复盘')
        people = self.log['board']['people']
        self.expect(all(x['name'] in report for x in people), '复盘缺少与会者')
        self.expect(self.note in p.locator('#main').text_content(), '复盘未包含保留意见')
        if self.case == 'review':
            self.expect(not self.log['board']['highest'], '场外决策人未带入会谈')
            self.expect(all('approve' not in p['powers'].values() for p in people), '预审场景意外存在批准人')

    def downloads(self):
        for ext in ['md', 'html']:
            file = self.dir / ('recap.'+ext)
            with self.p.expect_download() as pending:
                self.act('export:'+ext)
            pending.value.save_as(file)
            self.expect(file.stat().st_size > 100, '导出文件为空')
        html = (self.dir/'recap.html').read_text()
        self.expect(self.note in html, '离线报告缺失核注')
        self.expect(not re.search(r'\b(?:src|href)="https?://', html), '离线报告包含远端资源')
        offline = self.p.context.browser.new_context(offline=True,java_script_enabled=False)
        try:
            doc = offline.new_page()
            # Managed Chromium blocks file URLs. Load the downloaded bytes while offline.
            doc.set_content(html)
            self.expect('离场' in doc.locator('body').inner_text(), '报告离线打开失败')
            doc.screenshot(path=self.dir/'09-offline.png')
        finally:
            offline.close()

    def restore(self):
        p = self.p
        self.act('save')
        p.locator('#toast').filter(has_text='已保').wait_for()
        # Reload the tab. A saved meeting must be reopened by an explicit user action.
        p.reload()
        p.locator('#toSandbox').wait_for()
        self.act('library')
        p.locator('[data-act^="load:"]').click()
        p.locator('body[data-stage="3"]').wait_for()
        self.expect(self.note in p.locator('#main').text_content(), '重开后遗失核注')
        self.snap('10-restored')

    def run(self):
        try:
            self.prepare()
            self.discuss()
            self.review()
            self.downloads()
            self.restore()
            check = audit(self.log, (self.dir/'recap.html').read_text())
            (self.dir/'audit.json').write_text(json.dumps(check,ensure_ascii=False,indent=2))
            self.failures.extend(check['failed'])
            print(check['counts'],check['forReview'],flush=True)
        except Exception:
            self.failures.append(traceback.format_exc())
            self.p.screenshot(path=self.dir/'unexpected.png')
            (self.dir/'unexpected.txt').write_text(self.p.locator('body').inner_text())
        finally:
            self.close()
        return not self.failures


def main():
    args = ArgumentParser()
    args.add_argument('--port', type=int, default=3610)
    args.add_argument('--case', nargs='+', choices=['meeting','review','upload' ],
                      default=['meeting','review','upload'])
    args.add_argument('--width', type=int, default=1440)
    args.add_argument('--height', type=int, default=900)
    opts = args.parse_args()
    folder = WORK / datetime.now().strftime('run-%Y%m%d-%H%M%S-%f')
    folder.mkdir(parents=True)
    print(folder, flush=True)
    success = True
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path='/usr/bin/chromium',
                                      args=['--no-sandbox','--disable-background-networking'])
        for case in opts.case:
            ctx = browser.new_context(viewport={'width':opts.width,'height':opts.height},
                                      locale='zh-CN',service_workers='block')
            try:
                runner = Journey(ctx, f'http://127.0.0.1:{opts.port}', folder, case)
                success = runner.run() and success
            finally:
                ctx.close()
        browser.close()
    return 0 if success else 1


if __name__ == '__main__':
    raise SystemExit(main())
