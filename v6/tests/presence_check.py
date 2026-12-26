"""Browser regression for the synthetic meeting. Run against an offline local server.

python -B v6/tests/presence_check.py 3610 scratch/six/presence
"""
import hashlib
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

GOAL = '今天只讨论平台与投入。原通路已经能正式入账，现在值得新建吗？'
VAGUE = '我同意各位，项目组会统一安排，稳步推动。'
REUSE = '我建议先用现有系统验证能否跨单位汇总未清项，不采购。'
LIMIT = '先用现有系统验证能否汇总未清项，财务正式账不动。只有获授权的新增事项才能预制，已入账的业务只核原凭证，不改属地授权。'
ERROR = '120万元已经批了，包含长期运维费。'
REPAIR = ('我撤回前面关于投资已批的说法。P5 的 120 万元只是暂估，尚未获批，也不含长期运维。'
          '先用现有系统验证能否跨单位汇总未清项，财务正式账不动。')
CLARIFY = '暂时不能下判断。我想先澄清，现有系统的未清项能否跨单位汇总？'
ANALOGY = ('另一家制造集团也补过一套台账，结果月末仍要属地补数。这个案例不能照搬，'
           '先看现有系统能否把未清项一次汇总，把重复追账降下来。')
NOTE = '第5页区分概算、正式批准和长期运维。'
CASES = {'generic': [VAGUE], 'detail': [REUSE, LIMIT],
         'correction': [ERROR, VAGUE, REPAIR], 'eight': [REUSE],
         'clarify': [CLARIFY], 'analogy': [ANALOGY, ANALOGY]}


def save(path, content):
    path.write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding='utf-8')


def run(browser, url, folder, case):
    folder.mkdir(parents=True, exist_ok=True)
    page = browser.new_page(viewport={'width': 1440, 'height': 900}, accept_downloads=True,
                            service_workers='block')
    page.set_default_timeout(10000)
    trace = {'case': case, 'events': [], 'posts': [], 'errors': []}
    find = page.locator

    def act(key):
        find(f'[data-act="{key}"]:visible').first.click()

    def shot(name):
        page.wait_for_timeout(220)
        page.screenshot(path=folder / (name + '.png'), animations='disabled')

    def guard(route):
        req = route.request
        if req.url.startswith(url + '/'):
            if req.method == 'GET':
                return route.continue_()
            if req.method == 'POST' and req.url in (url + '/v6-api/respond', url + '/v6-api/minutes'):
                data = req.post_data_json
                if data['engine']['provider'] == 'demo' and not data['permissions']:
                    trace['posts'].append(req.url.rsplit('/', 1)[-1])
                    return route.continue_()
        trace['errors'].append('unexpected network request')
        route.abort()

    def setup():
        page.goto(url)
        find('#goal').fill(GOAL)
        act('topics')
        for pick in find('input[data-include]').all():
            pick.set_checked(pick.get_attribute('data-include') == 'system')
        act('topics-save')
        find('#toSandbox').click()
        if case == 'eight':
            for title in ['运营负责人', '采购负责人', '内审主管', '共享负责人', '人力总监']:
                find('[data-sd=add]:visible').first.click()
                find('[data-field=name]').fill(title[:2] + '代表')
                find('[data-field=title]').fill(title)
                find('[data-field=concerns]').fill('月末要增加临时人员，试点还做吗？')
        for selector in ('[data-pid=cto]', '[data-value="-2"]', '[data-topic=system]', '[data-pid=cfo]'):
            find('[data-sd]' + selector + ':visible').first.click()
        find('[data-field=concerns]').fill('我支持先试，但现有的财务记账权会跟着系统变化吗？')
        find('[data-sd=tab][data-tab=power]').click()
        find('select[data-param=powers][data-topic=system]').select_option('consent')

    def seats():
        return find('.seat').evaluate_all("""rows => Object.fromEntries(rows.map(s => [
            s.dataset.id, {trust: Number(s.dataset.trust), support: Number(s.dataset.support),
            expression: s.dataset.expression, label: s.querySelector('.seat-trust')?.textContent}
        ]))""")

    def draft_preview():
        before = seats()
        count = len(trace['posts'])
        draft, preview = find('#draft'), find('#draftPreview')
        draft.fill(REUSE[:-1])
        page.wait_for_timeout(750)
        assert not preview.is_visible(), 'unfinished statement caused a reaction'
        draft.press('End')
        page.keyboard.insert_text('。')
        page.wait_for_timeout(120)
        assert not preview.is_visible(), 'draft reacted without debouncing'
        preview.wait_for(state='visible')
        trace['preview'] = preview.inner_text()
        assert trace['preview'].strip() and before == seats()
        shot('draft')
        draft.fill('')
        preview.wait_for(state='hidden')
        act('agenda-list')
        act('hints')
        draft.fill(ERROR)
        page.wait_for_timeout(800)
        assert not preview.is_visible() and before == seats()
        draft.fill('')
        act('agenda-list')
        act('hints')
        trace['draftPosts'] = len(trace['posts']) - count
        assert trace['draftPosts'] == 0

    def respond(answer=''):
        if answer:
            find('#draft').fill(answer)
        with page.expect_response('**/v6-api/respond') as ev:
            find('#speak' if answer else '#enterMeeting').click()
        res = ev.value
        assert res.ok, res.status
        data, sent = res.json(), res.request.post_data_json
        assert not data['engine']['live'] and sent['discussion'] == ['system']
        assert not sent.get('manual') and sent['answer'] == answer
        if not answer:
            trace.update(board=sent['board'], goal=sent['goal'], pages=sent['pages'])
        q = data['next']
        assert q['topic'] == 'system'
        for evidence in q['basis'] + (data.get('judgment') or {}).get('evidence', []):
            assert evidence['quote'] in sent['pages'][evidence['p'] - 1]['text']
        page.wait_for_function('q=>document.querySelector("#currentQuestion")?.textContent===q', arg=q['text'])
        find('#progress').wait_for(state='hidden')
        states = seats()
        # Hash rendered geometry only. Changing a data attribute alone must not pass.
        shape = find('.seat[data-id=cto] svg.portrait').evaluate('e => e.innerHTML')
        event = dict(answer=answer, result=data, seats=states,
                     ctoGeometry=hashlib.sha256(shape.encode()).hexdigest())
        trace['events'].append(event)
        assert len(states) == len(data['positions']) == (8 if case == 'eight' else 3)
        assert find('.seat svg.portrait').count() == len(states)
        assert find('#deckview .page-image img').first.evaluate('e => e.complete && e.naturalWidth > 0')
        for row in data['positions']:
            state = states[row['id']]
            assert -2 <= row['trust'] <= 2 and (answer or row['trust'] == 0)
            assert row['trustReason'].strip() and row['cue'].strip()
            assert row['trust'] == state['trust'] and row['support'] == state['support']
            assert state['expression'] and state['label']
            seat = find(f'.seat[data-id="{row["id"]}"]')
            assert row['trustReason'] in seat.get_attribute('aria-label')
            if row['id'] == q['speaker']:
                assert row['cue'] in find('.speaker-cue').inner_text()
        assert not find('#draftPreview').is_visible()
        shot('turn-' + str(len(trace['events']) - 1))
        if answer in (REUSE, REPAIR) and case != 'eight':
            cto = next(r for r in data['positions'] if r['id'] == 'cto')
            seat = find('.seat[data-id=cto]')
            seat.hover()
            concern = find('#seatConcern').text_content()
            assert cto['trustReason'] in concern and cto['cue'] in concern
            seat.click()
            assert cto['trustReason'] in find('#modal .notice').text_content()
            shot('cto')
            act('close')

    def extra_seats():
        assert find('#seatScroll').is_visible()
        for direction, limit in [('prev', 'left'), ('next', 'right')]:
            for _ in range(8):
                if find(f'[data-act={direction}-seat]').is_disabled():
                    break
                act(direction + '-seat')
                page.wait_for_timeout(490)
            seat = find('.seat').first if limit == 'left' else find('.seat').last
            assert seat.evaluate("""e => {
              const r=e.getBoundingClientRect(), box=e.closest('.seats').getBoundingClientRect();
              return r.left >= box.left-2 && r.right <= box.right+2;
            }""")
            shot(limit)
        for width in [390, 820, 1280, 1440]:
            page.set_viewport_size({'width': width, 'height': 900})
            assert page.evaluate('document.documentElement.scrollWidth-innerWidth') <= 1
            if width == 390:
                page.wait_for_timeout(360)
                assert find('.seat.talking').evaluate('''e => {
                    const r=e.getBoundingClientRect(), box=e.closest('.seats').getBoundingClientRect();
                    return r.left >= box.left-2 && r.right <= box.right+2;
                }''')
                shot('mobile')

    def report():
        with page.expect_response('**/v6-api/minutes') as ev:
            act('finish')
        assert ev.value.ok and not ev.value.json()['engine']['live']
        find('#download').wait_for()
        trace['headline'] = find('#main h1').inner_text()
        trace['current'] = find('.views').inner_text()
        trace['decision'] = find('.decision').inner_text()
        final = trace['events'][-1]['result']
        assert find('.views .review-trust').count() == len(final['positions'])
        assert final['decision']['why'] in trace['decision']
        for row in final['positions']:
            review = find(f'.views .review-trust[data-id="{row["id"]}"]')
            assert int(review.get_attribute('data-trust')) == row['trust']
            if row['trustReason'] != row['reason']:
                assert row['trustReason'] in review.inner_text()
            if row['id'] == final['next']['speaker']:
                assert '会中有模拟发言' in review.locator('..').inner_text()
        shot('report')
        find('.views').scroll_into_view_if_needed()
        shot('opinions')
        with page.expect_download() as download:
            find('#download').click()
        dest = folder / 'report.html'
        download.value.save_as(dest)
        html = dest.read_text(encoding='utf-8')
        assert all(s in html for s in CASES[case])
        assert html.count('class="review-trust"') == len(final['positions'])
        assert all(f'data-id="{r["id"]}" data-trust="{r["trust"]}"' in html for r in final['positions'])
        if case == 'correction':
            assert '不再计入未决冲突' in html and NOTE in html
            assert '这次陈述不符' not in trace['current'] + trace['decision']

    page.route('**/*', guard)
    page.on('pageerror', lambda e: trace['errors'].append(str(e)))
    try:
        setup()
        respond()
        if case == 'detail':
            draft_preview()
        if case == 'eight':
            extra_seats()
        for line in CASES[case]:
            if line == REPAIR:
                act('basis')
                picker = find('#modal select[data-jump=doc]')
                if picker.input_value() != '5':
                    picker.select_option('5')
                    act('rebind')
                find('#annotation').fill(NOTE)
                shot('source')
                act('log-note')
                find('#toast').wait_for(state='hidden')
            respond(line)
        report()
        assert trace['posts'] == ['respond'] * len(trace['events']) + ['minutes']
        assert not trace['errors']
        return trace
    except Exception:
        shot('failure')
        raise
    finally:
        save(folder / 'trace.json', trace)
        page.close()


def compare(cases):
    for key in ['board', 'goal', 'pages']:
        assert all(t[key] == cases['generic'][key] for name, t in cases.items() if name != 'eight')
    events = {k: t['events'] for k, t in cases.items()}
    assert all(rows[0] == events['generic'][0] for name, rows in events.items() if name != 'eight')
    vague, point = events['generic'][1], events['detail'][1]
    # The critic starts at the lowest support. Evasion can still damage trust.
    assert vague['seats']['cto']['support'] == events['generic'][0]['seats']['cto']['support'] == -2
    assert vague['seats']['cto']['trust'] < 0 < point['seats']['cto']['trust']
    assert vague['seats']['cfo']['trust'] == vague['seats']['president']['trust'] == 0
    assert events['clarify'][1]['seats']['cto']['trust'] >= 0
    analogy, repeat = events['analogy'][1:]
    assert analogy['seats']['cto']['trust'] > 0
    assert analogy['result']['decision']['code'] == 'verify'
    for seat, state in analogy['seats'].items():
        assert repeat['seats'][seat]['trust'] == state['trust']
        assert repeat['seats'][seat]['support'] == state['support']
    assert vague['seats']['cto']['expression'] != point['seats']['cto']['expression']
    assert len({e['ctoGeometry'] for e in [events['generic'][0], vague, point]}) == 3
    assert vague['result']['next']['speaker'] == 'cto'
    assert point['result']['next']['speaker'] == 'cfo' and '记账权' in point['result']['next']['text']
    roles = {s['id']: s for s in point['result']['positions']}
    assert roles['cfo']['support'] == 2 and roles['cfo']['issue'] == 'open'
    assert roles['cto']['issue'] == 'ready' and roles['cto']['trust'] > roles['cfo']['trust']
    assert point['result']['decision']['code'] == 'verify'
    done = events['detail'][2]['result']
    assert done['decision']['code'] == 'local' and done['next']['speaker'] == 'president'
    assert events['detail'][2]['seats']['cfo']['trust'] > point['seats']['cfo']['trust']
    error, unresolved, repaired = events['correction'][1:]
    assert error['result']['judgment']['kind'] == 'conflict'
    assert len({e['ctoGeometry'] for e in [error, unresolved, repaired]}) == 3
    assert error['result']['decision']['code'] == unresolved['result']['decision']['code'] == 'hold'
    assert error['seats']['cto']['trust'] < 0
    # The prior factual error has been withdrawn. The separate evasion still counts.
    assert unresolved['seats']['cto']['trust'] < repaired['seats']['cto']['trust'] < 0
    assert repaired['result']['judgment']['resolves'] == [1]
    assert repaired['result']['decision']['code'] == 'local'


if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 3610
    output = Path(sys.argv[2] if len(sys.argv) > 2 else 'scratch/six/presence')
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path='/usr/bin/chromium',
                                      args=['--no-sandbox', '--disable-background-networking'])
        runs = {}
        for name in CASES:
            runs[name] = run(chromium, f'http://127.0.0.1:{port}', output / name, name)
            print(name, runs[name]['headline'], flush=True)
        chromium.close()
    compare(runs)
    print('Passed: contrasting reactions, trust, correction, offline reports, 8 seats, no draft POST.')
