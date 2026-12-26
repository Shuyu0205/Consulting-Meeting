"""Read-only checks over captured UI events and the downloaded HTML report.

No browser/server calls. Recheck a single earlier run with:
python3 -B v6/tests/journey_audit.py <scenario directory>
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from lxml import html

TOPICS = ('scope','system','staffing','value','mandate')
SAMPLE = dict(zip(TOPICS, [[3,4,5,6,7],[10,11,12,13],[8,9,7],[14,2,9],[15,16,6]]))
UPLOAD = dict(zip(TOPICS, [[1],[3],[2],[4],[5]]))


def audit(trace, report):
    failures, findings = [], []
    events = trace['events']
    goals = UPLOAD if trace['case'] == 'upload' else SAMPLE
    initial = {x['id']: x['refs'] for x in trace.get('suggested', trace['topics'])}
    actual = {x['id']: x['refs'] for x in trace['topics']}
    pages = []
    for k, required in goals.items():
        match = set(required).issubset(initial[k])
        if not match:
            failures.append('初选页码遗漏核心依据 '+k)
        elif initial[k][0] != required[0]:
            findings.append('首选页与主依据不同 '+k)
        if actual[k] != required:
            failures.append('沙盘转入会谈时丢失确认页码 '+k)
        pages.append(dict(topic=k, primary=required[0], suggested=initial[k],
                          allAnchorsPresent=match, usedInMeeting=actual[k]))

    routes, counts = [], Counter()
    for i, e in enumerate(events):
        if e['operation'] != 'respond':
            continue
        q, prev = e['result']['next'], e.get('question')
        auto = bool(prev and not e.get('manual'))
        switch = bool(prev and prev['topic'] != q['topic'])
        handoff = bool(prev and prev['speaker'] != q['speaker'])
        flow = ('opening' if not prev else 'manual' if not auto else
                'autoTopic' if switch else 'autoFollowUp')
        nxt = events[i+1] if i+1 < len(events) else {}
        # A question is discussed only when a subsequent answer actually addresses it.
        taken = bool(nxt.get('answer') and nxt.get('question') == q)
        picked = bool(nxt.get('respondingTo') and nxt.get('answer'))
        if picked:
            counts['pickup'] += 1
            answer = nxt['question']
            if not any(x['id']==answer['speaker'] and x['text']==answer['text']
                       for x in e['result']['reactions']) or prev['topic'] != answer['topic']:
                failures.append('气泡接话对象未正确绑定 '+str(i))
            counts['answers'] += 1
        elif nxt.get('answer') and not taken:
            failures.append('上一条提问和实际作答对象不一致 '+str(i))
        if taken:
            counts['answers'] += 1
        counts[flow] += 1
        counts[flow+'Answered'] += int(taken)
        if handoff:
            k = 'autoSpeaker' if auto else 'manualSpeaker'
            counts[k] += 1
            counts[k+'Answered'] += int(taken)
        marker = bool(re.search(r'“\s*(?:[Pp]\.?\s*)?\d{1,3}\s*/\s*\d{1,3}\s*”', q['text']))
        if marker:
            failures.append('客户将独立页码当作引文 '+q['text'])
        if not set(q['refs']).issubset(actual[q['topic']]):
            findings.append('提问使用议题外页码，需人工确认 '+q['text'])
        routes.append(dict(event=i, flow=flow, speaker=q['speaker'], topic=q['topic'],
                           speakerChanged=handoff, refs=q['refs'], question=q['text'],
                           pageNumberQuoted=marker, answered=taken,
                           nextAction='answer' if taken else 'pickup' if picked else 'switch' if nxt.get('manual') else 'end'))

    people = trace['board']['people']
    doc = html.fromstring(report)
    roles = []
    disclosure = doc.find_class('disclosure')[0].text_content()
    reported = list(map(int, re.findall(r'(\d+)\s*次', disclosure)))
    measured = [counts[k] for k in ('autoTopic','autoTopicAnswered','manual','pickup')]
    if len(reported) == 4 and reported != measured:
        failures.append('换题及顾问接话计数与实际发言不一致 '+str((reported,measured)))
    for row in doc.find_class('decision'):
        label = row.find('div/h3').text_content().strip()
        k = next(x['id'] for x in trace['topics'] if x['title'] == label)
        auth = row.find_class('authority-row')[0].text_content().strip()
        verdict = row.find_class('verdict')[0].text_content().strip()
        owners = [x['name'] for x in people if x['powers'][k]=='approve']
        consents = [x['name'] for x in people if x['powers'][k]=='consent']
        if any(x not in auth for x in owners + consents):
            failures.append('报告与沙盘权责名单不一致 '+label)
        if not owners and not re.search('场外|上提|另报|无人', auth):
            failures.append('场内无批准权，报告未作提示 '+label)
        if not owners and re.search('可推进|已通过|获批', verdict):
            failures.append('场内无人有批准权却放行 '+label)
        if re.match(r'^批准\s', auth):
            findings.append('权限行可能被读成审批结果 '+label)
        roles.append(dict(topic=k, approvalRequiredFrom=owners,
                          consentRequiredFrom=consents, line=auth, status=verdict))
    if len(roles) != len(goals):
        failures.append('离线报告决策条目不全')
    if not re.search('模拟', doc.text_content()):
        failures.append('离线报告缺少模拟声明')
    for k, change in trace.get('powerComparison', {}).items():
        if trace['case'] != 'review' and change['after']['code'] in ('local','advance'):
            failures.append('对照中撤掉批准权却仍放行 '+k)
    appendix = []
    for figure in doc.findall('.//figure'):
        n = int(figure.get('id').rsplit('-',1)[-1])
        src = figure.find('img').get('src')
        if 'images' in trace and sha256(src.encode()).hexdigest() != trace['images'][n-1]:
            failures.append('报告附图与放映原图不符 P'+str(n))
        appendix.append(n)
    needed = {n for x in routes if x['answered'] for n in x['refs']}
    needed.update(note['p'] for e in events for note in e['notes'])
    if needed.difference(appendix):
        failures.append('报告缺少已引用原页 '+str(sorted(needed.difference(appendix))))
    for shot, boxes in trace.get('buttons', {}).items():
        for key, box in boxes.items():
            if not box['inside']:
                findings.append(f'{shot} {key} 需滚动，底边 y={box["bottom"]}')
            elif not box['centerClear'] and not box['disabled']:
                failures.append(f'{shot} {key} 主按钮被遮挡')
    return dict(case=trace['case'], counts=counts, pages=pages, routes=routes, roles=roles,
                disclosure=disclosure,
                appendix=appendix, buttons=trace.get('buttons', {}),
                failed=failures, forReview=findings)


if __name__ == '__main__':
    base = Path(sys.argv[1])
    checks = audit(json.loads((base/'trace.json').read_text()), (base/'recap.html').read_text())
    print(json.dumps(checks,ensure_ascii=False,indent=2))
