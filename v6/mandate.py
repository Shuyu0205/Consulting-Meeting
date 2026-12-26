"""Bound simulated commitments by the goal, the proposal and each seat's rights.

A presentation level never grants authority. The editable goal can narrow
the floor, but cannot turn an advisory seat into an approver. No client data,
judgments or calls are stored here.
"""
from __future__ import annotations

import re
import unicodedata

from . import policy


def _plain(value):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', value or ''))


# Parse declared meeting terms, never the slides, a participant's title or
# the advisor's request. Ambiguous goals default to recommendations only.
_FEEDBACK = re.compile(
    r'(?:仅|只|先)?(?:收集?|汇总|征求|听取|听|征集)(?:一下|取|集)?(?:各方|领导|大家|参会人|修改|修订|各席|各部门|的){0,3}(?:意见|反馈|建议)'
    r'|反馈会|仅供汇报|(?:为|准备|筹备)(?:下次|下一次|后续)?正式评审'
    r'|(?:不[做作]?|无权|不涉及|不进行|无需|暂不|不能|不予|不负责)(?:任何|出|正式|最终|本次|试点|试验|启动|验证|立项|具体){0,3}(?:决策|拍板|做决定|作决定|决定)'
    r'|(?:只|仅)(?:做|作)?(?:专项汇报|汇报|听意见|提建议|提意见|形成建议|收反馈|收意见)'
    r'|(?:本次|今天|会上|暂|明确)?不(?:能|可|予|做|作|得|对)?(?:批准|批复|审批|通过|批)(?:启动|任何|开展|两周|影子|正式){0,3}(?:试点|试行|验证|试验)'
)
_DESIGN = re.compile(
    r'(?:达成|形成|确认|取得|敲定|只定|仅定|明确|对齐|确定)(?:局部|部分|具体|本项|专题|方案|一项|本次|初步){0,3}(?:设计|详设|流程|分工|共识)'
    r'|(?:局部|设计|专题)(?:方案|设计|工作|口径|原则)?共识|专题(?:讨论|研讨|会商)'
)
_TRIAL = re.compile(r'影子(?:环境|模式)?(?:验证|试验|运行|试跑|并行|对照|测算|核验|测试|演练|试点)?')
_GRANT = re.compile(
    r'(?:有权|获授权|已获授权|获准|获批|经授权|可(?:以)?(?:当场|现场)?|授权(?:范围)?(?:仅限|限于|内)?|只可)(?:仅|只|正式|当场|现场|直接|就此|拍板){0,2}(?:决[定策]|批准|审定|拍板|启动|批复)'
    r'|(?:正式决策会?|拍板会|授权范围(?:仅限|限于)|现场决策|当场决定|当场拍板)'
    r'|授权(?:给|由)?(?:本次|今天|本场|本会|这次|此次)(?:的)?(?:[^,;。!?]{0,8}会(?:议|谈)?)?(?:可|当场|正式|仅|只){0,2}(?:决定|批准|拍板|审定)'
    r'|(?:本次|本场|今天|本会|会上|当场|现场)(?:会议|会谈|汇报|审议)?(?:由|经|在|请|仅由)[^;。!?]{2,46}?(?:决定|批准|拍板|审定)'
)
_NO_GRANT = re.compile(
    r'(?:不具备|未获|尚无|无|未取得|没有|不在)(?:本次|本项|相关|此项|这项|该项|试点|验证)?(?:授权|决策权|批准权|审批权|表决权)'
    r'|(?:不能|无权|不得|不可|不负责)(?:批准|决定|启动|同意)(?:本次|本项|有限|任何|开展|两周|启动){0,3}(?:试点|验证|试验|试行|影子)'
    r'|(?:试点|试行|启动|影子验证)(?:与投资|和投资|事项|均|仍|还|本身|方案){0,3}(?:另报|须另|需另|另行|待批|待审|需上报|须上报|需报|须报)'
    r'|(?:如果|假如|希望|申请|争取|拟|能否|是否|尚未|不一定|未必|假设)(?:能|本次|当场|会议|今天|本场|会上){0,3}(?:获授权|有权|可决定|授权|正式决策)'
)


_LATER = re.compile(
    r'(?:审批|批准|决策|启动权|启动(?=留待|须|需|交由|另行))(?:权|仍|交|放|留|排|留待|待|安排|还|在|由|需|须|报|给|至|到|另行){0,6}'
    r'(?:下次|下周|后续|另会|上级|会后|场外|下个|另行)'
    r'|(?:下次|会后|场外|下个|下周|后续).{0,10}(?:审批|批准|拍板|表决|决定|决策)'
)


_HERE = re.compile(r'本次|本场|本会|此次|这次|这场|今天|今日|当场|现场|会上')
_BODY = re.compile(r'(?:本次|本场|此次|这次|这场|今天|今日)的?(?:[^,;。]{0,6}会(?:议|谈)?)?|本会|本席|我们')
_HOLDER = re.compile(
    r'(?:的(?:主体|决策人|审批人|人|机构|会议)?,?(?:只有|只能是|应当是|是|为|在|归|属于)'
    r'|(?:决定权|审批权|批准权|拍板权|启动权|决策权)(?:在|归|属于|交给|留给|由))([^,;。]+)'
)
_ELSEWHERE = re.compile(r'下(?:一)?(?:周|次|回|场|个)|后续|会后|将来|另开|另会|场外|届时|未来|上次|先前')
_RELAYED = re.compile(r'转述|引述|转达|传达|复述|据称|声称|原话|代理|代为|代表(?!性)|代替|转授权')
_UNCERTAIN = re.compile(
    r'并非|并不|不能|无权|不得|不由|没有权|不是|不在|不可|不一定|未经|并无|能否|是否有权|谁|哪[个次场家]'
    r'|材料|文中|原页|方案提出|报告称|原文|假设|说(?!明|清)|提到|[“「‘"][^”」’"]*$'
)
_NOT_HERE = re.compile(r'的(?:决策人|审批人|主体|人|机构|会议)?,?(?:不在|不是|并非|并不|非本|不属|另有)|[吗么]$')


def _deferred(goal):
    # Later approval of, say, a permanent migration does not defer a
    # decision about a shadow comparison. Check the object in that clause.
    for phrase in re.split(r'[,;。!?]', goal):
        if not _LATER.search(phrase):
            continue
        if re.search(r'影子|验证|启动权', phrase) or not re.search(r'正式(?:试运行|运行|启用|实施|投产)|采购|扩编|移交|切换|上线|预算', phrase):
            return True
    return False


def _grants(goal):
    """Identify the holder of each purported delegation, including clefts.

    A missing holder denotes no present mandate. An empty string denotes
    the floor. A named person must still pass the sandbox approval check.
    """
    for clause in re.split(r'[;。!?]', goal):
        grant = _GRANT.search(clause)
        trial = _TRIAL.search(clause)
        if not (grant and trial):
            continue
        scope = clause[:grant.end()]
        after = clause[grant.end():]
        tail = clause[max(grant.end(), trial.end()):]
        if (_RELAYED.search(clause) or _ELSEWHERE.search(scope)
                or _UNCERTAIN.search(scope) or _NOT_HERE.search(tail)
                or re.search(r'是否(?:申请|提请|提交|建议|上报)|希望|申请|争取|另报|另议', after.split(',')[0])):
            yield None
            continue
        # "本会有权决定的是 X" names the object. "有权决定 X 的是 Y"
        # names the holder. A future start need not imply a future approval.
        holder = _HOLDER.search(tail)
        if holder:
            who = holder.group(1)
            if _ELSEWHERE.search(who):
                yield None
            elif _BODY.fullmatch(who):
                yield ''
            else:
                yield who if _HERE.search(scope) else None
        elif grant.start() and not _HERE.search(scope):
            yield None
        else:
            yield ''


def mode(ctx):
    goal = _plain(ctx.get('goal'))
    feedback = _FEEDBACK.search(goal) or _NO_GRANT.search(goal) or _deferred(goal)
    grants = list(_grants(goal))
    if _DESIGN.search(goal) and not re.search(r'(?:只|仅)(?:做|作)?(?:收|听|汇报|征求)|仅供汇报', goal):
        if not grants or None in grants or feedback:
            return 'design'
    if feedback or None in grants:
        return 'feedback'
    return 'trial' if grants else 'review'


def guidance(ctx):
    """An instruction shared by independent seats, including the chair."""
    return '\n会议目标限定本场能形成的结果，优先于汇报深度。' + {
        'feedback': '本次只收反馈。领导可提修订意见、补充证据或约下次正式评审。得到具体改稿方向并列清待证项即可收口，主席选 limited 只表示结束征询，绝不批准或启动验证。无需证明未来试点的全部条件。assent 填 not_requested。',
        'design': '本次专题只确认所谈的局部设计，issue 表示是否接受这个设计。关键方意见一致即可 limited，仍有分歧可保留再议。不得授权试点或实施。assent 填 not_requested。',
        'trial': '只审今天目标中限定的影子验证。正式试运行、真实交易、移交、扩编和采购均不在授权内。assent 是本人对同一限定验证的独立表态：建议范围和期限清楚且愿意现在启动，才填 trial 并将 issue 置 ready，answerQuote 摘支撑判断的顾问原话。保留或拒绝填 no，本轮未触及则 not_requested。若选择 limited，主席 statement 说清期限、影子范围及禁止事项，links 引相关决议原页。正式实施的前置条件不妨碍只读验证。',
        'review': '本次只形成建议。若有权席接受有边界的后续安排，可用 limited 收口，限定在建议层面，不代替正式授权。assent 填 not_requested。'
    }[mode(ctx)] + '\n'


def _topics(ctx):
    # Starting a test has an object (scope) and an authorization path
    # (mandate). Last speaker's topic cannot bypass either gate.
    return {'scope', 'mandate', (ctx.get('prompt') or {}).get('topic', 'mandate')}


def _named_roles(ctx):
    """Resolve explicitly named requirements against configured seats.

    A title may make a seat necessary, never sufficient. An ambiguous name
    cannot be converted into a simulated signature.
    """
    goal = _plain(ctx.get('goal'))
    staff = ctx['board']['people']

    def resolve(item):
        candidates = [p for p in staff if any(item in _plain(p.get(k)) for k in ('name','title','id'))]
        return candidates[0] if len(candidates) == 1 else None

    for holder in _grants(goal):
        if holder:
            yield 'approve', resolve(holder)
    patterns = [
        ('approve', r'由([^,;。]{2,22}?)(?=在|经|听取|征得|待|决定|拍板|批准|审定|签批)'),
        ('consent', r'(?:征得|取得|需经|须经|需有|须有|需要|必须|需|须|在|经|待|由)([^,;。]{2,30}?)(?:专业同意|签认|会签|同意)'),
    ]
    for right, pattern in patterns:
        for text in re.findall(pattern, goal):
            if right == 'approve' and _BODY.fullmatch(text):
                continue
            if right == 'consent':
                text = re.split(r'在|经|取得|征得|需要|需有|必须|待', text)[-1]
            for item in re.split('、|及|和|与', text):
                item = re.sub(r'(?:的|专业|分别|共同|都|已|先|明确|给出|出具|作出|书面)+$', '', item)
                if len(item) < 2:
                    continue
                yield right, resolve(item)


def required(ctx):
    if mode(ctx) != 'trial':
        return set()
    named = {p['id'] for _, p in _named_roles(ctx) if p}
    return named | {p['id'] for p in ctx['board']['people']
                    if any(p['powers'].get(t) in ('approve', 'consent') for t in _topics(ctx))}


def _duration(text):
    """Calendar and working days are different promises."""
    digits = '零一二三四五六七八九'
    for n, unit in re.findall(r'(\d{1,4}|[一二三四五六七八九十两]{1,3})个?(工作日|星期|周|天|日)', _plain(text)):
        raw = n
        n = n.replace('两', '二')
        if n.isdecimal():
            v = int(n)
        elif '十' in n:
            tens, _, ones = n.partition('十')
            if (tens and len(tens) > 1) or ones and (len(ones) > 1 or ones == '十'):
                continue
            v = 10 * digits.index(tens or '一') + digits.index(ones or '零')
        elif len(n) == 1:
            v = digits.index(n)
        else:
            continue
        if v:
            yield (v * (7 if unit in ('星期', '周') else 1), unit == '工作日'), raw + unit


def _term(text):
    """Only a duration describing the proposed trial is relevant."""
    for phrase in re.split(r'[。！？；\n]', text or ''):
        match = _TRIAL.search(phrase)
        if not match:
            continue
        prior = list(_duration(phrase[:match.start()]))
        if prior:
            return prior[-1]
        after = next(_duration(phrase[match.end():]), None)
        if after:
            return after
    return None, ''


# Detect acts beyond the narrow scope. Negation matters: "不采购" is a
# boundary, "不采购就不能启动" is a condition, not consent to a shadow run.
_OUTSIDE = re.compile(
    r'(?:同时|直接|同步|顺便|同意|新增|开始|允许|批准|启动|立即|可以|本次|照常|先行|随即|要求|需要|必须|仍要|还是要|转为|转入|自动|另行|马上|追加|决定|并|要|先|再|也)(?:正式|全面|直接|真实|实际|立即|同步|进行|予以|立项|新增)*'
    r'(?:全额|一次性|追加|全面|立即|直接|永久|新增)?(?:采购|增编|扩编|拨款|购买|上线|试运行|转正|切换|放款|入账|写账|付款|支付|移交|买入|签约|划款|扩围|落地|实施|拨付)'
    r'|(?:采购|移交|扩编|上线|试运行|投资|付款|实施|预算|拨款)(?:已|同时|即刻|一并|也|当场|获|照常)(?:经|获)?(?:生效|批|通过|启动|执行|放行|落地)'
)
_BINDING = re.compile(
    r'(?:正式|当场|立即|现在|已经?|一致|全体|本次|予以)?(?:批准|获批|拍板|批复|核准|授权启动|审议通过|表决通过|决议通过)(?!权|人|条件|之前|前|后|再|时)'
    r'|(?:已经?|一致|集体|全体|大家|会议|当场|都|现|我们|就此)(?:同意|签认|核定|授权|表决|决议|决定|通过|批准)'
    r'|(?:同意|决定|确定|允许|可以|现在|开始|立即|直接|那就|按此|明天|启动)(?:先|开展|开始|做|进行|进入|启动|为期|的|两周|这项|该项|有限|无采购|只读){0,7}(?:试点|试行|影子|上线|验证|实施|采购|支付|移交|拨款|试运行)'
    r'|(?:试点|验证|试行|上线|试运行)(?:已经?|即|获|正式|立即|下周|明天|可以)(?:启动|通过|开始|执行|开展|推进|落地)'
)


def _unqualified(pattern, text):
    # Preserve conditional suggestions ("若获批再实施") and explicit limits.
    for clause in re.split(r'[。；;！？!?\n]', _plain(text)):
        for match in pattern.finditer(clause):
            before = clause[:match.start()]
            if re.search(r'(?:不|无权|尚未|不得|不能|不可|禁止|不再|无需|暂缓|未|不予|没有|不含|不含任何|不作|不代表|不把|另报|另行|另议|待|还需|需要|须|要不要|是否|申请|提请|上报|交由|报请|才能|方可)$', before):
                continue
            if re.search(r'(?:若|如果|假如|等到|除非|假设|一旦|比如|待到|在.{0,8}以后)[^,]{0,20}$', before):
                continue
            if re.search(r'(?:若|如果|假如|等到|假设|一旦).*[,]', before):
                continue
            if re.match(r'后|前|时|另议|还须|仍需|须另', clause[match.end():]):
                continue
            return True
    return False


def _outside(text):
    return _unqualified(_OUTSIDE, text)


def _binding(text):
    return _unqualified(_BINDING, text) or _outside(text)


def limit_opinion(ctx, v):
    """Keep premature decisions out of the next turn's independent memory."""
    for key in ('reason', 'thought', 'changeReason', 'aside'):
        text = v.get(key)
        if not text or not _binding(text):
            continue
        remainder = ''.join(s for s in re.findall(r'[^。！？]+[。！？]?', text) if not _binding(s))
        v[key] = remainder or ('' if key in ('aside', 'changeReason') else '具体安排保留到本次收口时确认。')
    return v


def _decision(code, label, why):
    return dict(code=code, label=label, why=why)


def _has_basis(p, answer):
    q = _plain(p.get('answerQuote'))
    return bool(len(q) >= 2 and q in _plain(answer) and p.get('issue') == 'ready' and
                p.get('signal') not in ('overreach', 'unanswered'))


def _excluded(boundary):
    for part in re.split(r'[。;，,]', boundary):
        if _NO_GRANT.search(part) or _FEEDBACK.search(part) or re.search(r'(?:只有|仅有|只提|只做|只能)(?:建议|咨询|汇报|转报|提供意见|提建议)', part):
            return True
        deny = re.search(r'不能|不可|不得|不负责|不具有|没权|无权|没有权|不享有|不属于|不予|不批准|不审批|不决定|无审批|无批准|不具备', part)
        if not deny:
            continue
        scope = part[deny.start():]
        if re.search(r'试点|试验|试行|验证|启动|影子|本项|本次', scope):
            return True
        if re.search(r'审|批|决定|授权|拍板|表决', scope) and not re.search(r'资金|预算|投资|移交|采购|扩编|编制|正式|付款|支付|上线', scope):
            return True
    return False


def _gates(ctx, out, opinions):
    """Return the first missing condition, never grant power from a title."""
    staff = ctx['board']['people']
    pos = {p['id']: p for p in out['positions']}
    eligible = required(ctx)
    if any(not any(p['powers'].get(t) == 'approve' for p in staff) for t in _topics(ctx)):
        return _decision('escalate', '需上提', '所议事项、范围或启动验证的批准权不在场内。仅保留建议，请有权机构审议。')
    for power, seat in _named_roles(ctx):
        scope = {'mandate'} if power == 'approve' else _topics(ctx)
        valid = seat and any(seat['powers'].get(t) == power for t in scope)
        if not valid:
            return _decision('escalate', '需核授权', '会谈目标点名的必要席位与实际权限不符，请核对后再议。')
    for p in staff:
        if p['id'] not in eligible:
            continue
        person = p['name']
        if _excluded(_plain(p.get('boundary'))) and any(
                p['powers'].get(t) == 'approve' for t in _topics(ctx)):
            return _decision('escalate', '需核授权', person + '的职责边界与本次授权不一致，先核实再报。')
        if not _has_basis(pos.get(p['id'], {}), ctx['answer']) or (
                opinions is not None and opinions.get(p['id'], {}).get('assent') != 'trial'):
            need = '批准' if any(p['powers'].get(t) == 'approve' for t in _topics(ctx)) else '专业同意'
            if (opinions or {}).get(p['id'], {}).get('assent') == 'no':
                return _decision('verify', '仍有保留', person + '对本轮限定验证明确保留意见，未取得' + need + '。')
            return _decision('verify', '待' + need, '尚未取得' + person + '对同一限定验证的明确' + need + '，保留意见待确认。')
    return None



def _boundary(ctx):
    """Find an actual limitation, neither an OCR guess nor a title like 'approval'."""
    for p in ctx.get('pages', []):
        if p.get('kind', 'text') != 'text':
            continue
        for clause in re.split(r'[。！？\n·]', p['text']):
            phrase = clause.strip()
            if (4 <= len(phrase) <= 90 and re.search(r'验证|影子|试点', phrase)
                    and re.search(r'仅决定|只决定|不审批|不涉及采购|不采购|不增编', phrase)):
                return dict(p=p['p'], quote=phrase)
    return None


_DECLINE = re.compile(
    r'(?:反对|抵制|拒绝|不同意|不赞成|不主张|不支持|不接受|不建议|不要|撤销|撤回|取消|放弃|不宜|暂缓|推迟|暂不|停止|不再|不做|不开展|不启动)'
    r'[^,。;]{0,14}(?:影子|试验|试点|试跑|验证|对照)'
    r'|(?:影子|试验|试点|验证|对照)[^,。;]{0,12}(?:暂缓|不做|不可行|先不做|先不批|不启动|不可启动|应取消|改期)'
)
_CONDITION = re.compile(
    r'(?:如果|若|假如|等到|只有|(?<!等)待|一旦|得先|除非|尚待|能否|假设|是否|未确认|待批)[^。;]{0,70}影子'
    r'|影子[^,。;]{0,24}(?:另报|待审|待批|等候|另议|验证申请|报批|尚待|前提是|需先|要先|须先|还需)'
    r'|影子[^。;]{0,14},(?:还|但|先|仍|只|启动|开展|本次|今天){0,3}(?:需先|须先|要先|待审|另报|另议|暂缓|仅申请|提申请)'
)
_ACT = re.compile(r'建议|主张|提议|安排|同意|先|启动|开展|请批|做|采用|进行|愿意|请求|跑|改成|改为|按此|接受|赞成|申请|试一试|批准|准予|就按|只限|限定|可以|照此|执行')
_REPORTED = re.compile(r'(?:原案|方案|材料|原文|当时|原本|之前|举例|例如|案例)[^。;]{0,28}影子')
_EXCESS = re.compile(r'(?:权限|付款权|记账权|资金权|审批权|职权|职责|授权)(?:一并|也|直接|正式)?(?:交给|划归|移交|上收|转交|转移)|(?:发起|执行|放行)(?:实际|真实)(?:付款|交易|支付)')


def _plan(ctx, out, statement):
    """Bind assent to a real, unwithdrawn proposal, not the chair's invention."""
    j = out['judgment']
    if j['kind'] in ('pending', 'conflict') or j['level'] not in ('pilot', 'proceed'):
        return ''
    if not j['action'] or not j['boundary'] or not j['evidence']:
        return ''
    period, label = _term(ctx['goal'])
    if not period or not _TRIAL.search(statement) or not _ACT.search(statement):
        return ''
    for clause in (ctx['answer'], j['action'], j['boundary'], statement):
        if _outside(clause) or _unqualified(_EXCESS, clause):
            return ''
        if _term(clause)[0] not in (None, period):
            return ''
    for clause in (ctx['answer'], statement):
        if _DECLINE.search(_plain(clause)) or _CONDITION.search(_plain(clause)):
            return ''
    retired = set(j.get('resolves', []))
    for t in ctx['turns']:
        retired.update(t['result']['judgment'].get('resolves', []))
    for i in reversed(range(len(ctx['turns']) + 1)):
        if i + 1 in retired:
            continue
        proposal = ctx['answer'] if i == len(ctx['turns']) else ctx['turns'][i]['answer']
        if _DECLINE.search(_plain(proposal)) or _CONDITION.search(_plain(proposal)):
            return ''
        if _TRIAL.search(proposal):
            if _REPORTED.search(proposal) and not re.search(r'(?:(?:我|现|仍|今天)(?:们)?(?:主张|建议|提议|赞成|同意)|建议把|建议将|改成|改为)', proposal):
                return ''
            if _term(proposal)[0] != period or _outside(proposal) or not _ACT.search(proposal):
                return ''
            break
    else:
        return ''
    return label


def _safe(text, otherwise):
    return text if text and not _binding(text) else otherwise


def _cap(ctx, decision):
    """Meeting goals also constrain intermediate decisions and counterfactuals."""
    if decision['code'] == 'hold':
        return decision
    purpose = mode(ctx)
    if purpose == 'feedback':
        return _decision('verify', '记录反馈', '本场只形成修改意见与待证事项。启动与否留待正式评审。')
    if purpose == 'design':
        return _decision('verify', '专题意见', '本场只讨论局部设计。不据此启动试点或实施。')
    if purpose == 'review' and decision['code'] in ('advance', 'local'):
        code = 'local' if re.search(r'(?:审|审议|讨论|评议|论证)(?:试点|验证|试行)', _plain(ctx.get('goal'))) else 'verify'
        return _decision(code, '限定建议', '当前意见只供后续审议，不构成试点或实施授权。')
    return decision


def compare(ctx, i, board, raw_decision):
    """Recheck the same evidence. Never invent a vote for a newly empowered seat."""
    t = ctx['turns'][i]
    prior = dict(ctx, turns=ctx['turns'][:i], board=board, answer=t['answer'], prompt=t['prompt'])
    value = _cap(prior, raw_decision)
    if mode(prior) != 'trial' or value['code'] not in ('local', 'advance'):
        return value
    result = t['result']
    pending = _gates(prior, result, {r['id']:r for r in result['positions']})
    if pending:
        return pending
    if result['decision']['code'] != 'local':
        return _decision('verify', '仅为权限对照', '改权不补造主席收口或缺失的本轮确认。')
    return result['decision']


def _clean_voices(out):
    # No aside, preview or model-suggested line is an institutional resolution.
    out['reactions'] = [r for r in out.get('reactions', []) if not _binding(r['text'])]
    for p in out.get('positions', []):
        if _binding(p.get('trustReason')):
            p['trustReason'] = '本人对顾问的判断与会议授权分列。'
        if _binding(p.get('reason')):
            p['reason'] = '仅记录本席意见，整场结论以本次授权和收口发言为准。'
    q = out['next']
    if q.get('phase') != 'wrap' and _binding(q['text']) and '?' not in _plain(q['text']):
        q['text'] = _safe(q.get('reason'), '这个安排先作为建议记下，权限范围还要核对。')


def _fresh(opinions):
    return any(v.get('intervention') != 'yield' and v.get('question') and v.get('decisive')
               for v in (opinions or {}).values())


def _wrap(ctx, out, speaker, status, label, line, reason, basis):
    q = out['next']
    rec = q.setdefault('track', dict(concerns=[], blockers=[], proposed=''))
    rec.update(mode=status, label=label, target='', reason=reason)
    q.update(phase='wrap', speaker=speaker, topic=ctx['prompt']['topic'],
             text=line, reason=reason, hint=reason)
    refs = list(dict.fromkeys(e['p'] for e in basis))[:3]
    if refs:
        q.update(refs=refs, basis=[next(e for e in basis if e['p']==p) for p in refs])
    out['reactions'] = []
    return speaker


def _clip(text, limit=64):
    text = text.strip('。；，、 ')
    return text[:limit] + ('…' if len(text)>limit else '')


def _revision(answer, judgment, purpose):
    """Draft from what was actually offered. Never convert an unasked concern
    or a settled exclusion into a request for additional proof.
    """
    phrases = re.split('[。；，,;！!？?]', answer)
    clauses = [s.strip() for s in phrases if len(_plain(s)) >= 4 and not _binding(s)]
    if purpose == 'design':
        clauses = [s for s in clauses if not _TRIAL.search(s)] or clauses
    proposed = [s for s in clauses if _ACT.search(s) or re.search(r'比较|核对|核验|保留|采用|补充|沿用|样本|安排|替代', s)]
    if proposed:
        return _clip('……'.join(proposed[:2]))
    action = _safe(judgment['action'], '')
    if action and _plain(action) in _plain(answer):
        return _clip(action)
    return ''


# In a feedback meeting, even a conditional execution instruction is out
# of scope. Keep the chair's reasoning and remove the whole offending act.
_ORDER = re.compile(
    r'启动|批准|授权|开跑|放行|拍板|表决通过|照办|照此执行'
    r'|(?:同意|安排|立即|即日|今天|明天|下周|现在|开始|着手|请|正式|准予|直接|按此|可以|负责|先做|就做)'
    r'[^,;。]{0,10}(?:试跑|试点|试行|影子|移交|采购|落地|上线|执行|立项|招标|拨款|付款|开工|签约|进场)'
    r'|(?:试点|验证|移交|影子|试行|立项|上线|采购)[^,;。]{0,8}(?:开始|获准|生效|通过|执行|开展|落地)'
)


def _feedback_line(statement, answer, basis):
    """Preserve substantive chair feedback even without editorial verbs."""
    lines = [s.strip() for s in re.split(r'[。；;！!\n]', statement) if s.strip()
             and not _binding(s) and not _ORDER.search(_plain(s))]
    line = '。'.join(lines)
    # A concrete reference to what was discussed is enough. Boilerplate
    # such as "今天就到这里" must not replace the advisor's proposal.
    context = _plain(answer + '。' + '。'.join(e['quote'] for e in basis))
    anchored = any(term in context for term in re.findall(r'(?=([\w-]{4}))', _plain(line)))
    if line and (anchored or re.search(r'修订|改稿|修改|改一|改成|补上|补充', line)):
        return line + '。'
    return ''


def finalize(ctx, out, chair_id=None, choice=None, opinions=None, conflict=False):
    """Set the final floor and decision after the ledger has been reconciled."""
    q, j = out['next'], out.get('judgment')
    _clean_voices(out)
    if not j:
        return q['speaker']
    rec = q.get('track') or {}
    kind = mode(ctx)
    chair = chair_id if chair_id in (opinions or {}) else ctx['prompt']['speaker']
    intent = (choice or {}).get('choice') or rec.get('mode', 'continue')
    wrap = q.get('phase') == 'wrap'
    statement = (choice or {}).get('statement') or (q['text'] if wrap else '')
    stale = set(policy.outstanding(ctx['turns'])) - set(j.get('resolves', []))
    blocked = conflict or stale or j['kind'] == 'conflict'
    active = [v for v in rec.get('concerns', []) if v['state'] in ('open', 'stalled')]
    missed = any(v.get('missed', 0) >= 2 for v in active)
    silent = not _fresh(opinions)
    basis = ((opinions or {}).get(chair, {}).get('links', []) + j['evidence']
             + ctx['prompt'].get('basis', []))
    for p in out['positions']:
        if (kind != 'trial' or p['issue'] == 'outside'
                or p.get('assent') == 'trial' and (blocked or not _has_basis(p, ctx['answer']))):
            p['assent'] = 'not_requested'
    decision = out['decision'] = _cap(ctx, out['decision'])
    if blocked:
        if decision['code'] != 'hold':
            out['decision'] = _decision('hold', '先核前提', '本场仍有未更正的事实或主张分歧。')
        if wrap:
            q.update(text=_safe(j.get('reading'), '这个前提需要先核清。'), phase='discussion',
                     reason='先核清依据，再谈下一步。', hint='先核清依据，再谈下一步。')
            rec.update(mode='continue', label='待核前提', reason=q['reason'])
        return q['speaker']
    if ctx.get('respondingTo'):
        # An answer to an aside cannot stand in for the pending decision.
        if kind == 'trial' and decision['code'] in ('local', 'advance'):
            out['decision'] = _decision('verify', '已记录补充', '本次接话只补充意见，启动验证须回到原议题另行确认。')
        return q['speaker']

    if kind == 'review':
        if wrap and _binding(statement):
            q['text'] = '这次先形成建议，允许做哪一步，交有权机构另行审议。'
            rec.update(label='形成建议，另行报审', reason=decision['why'])
            q.update(reason=decision['why'], hint=decision['why'])
        return q['speaker']

    if kind in ('feedback', 'design'):
        lead = next((p for p in out['positions'] if p['id']==ctx['prompt']['speaker']), {})
        action = _revision(ctx['answer'], j, kind)
        answered = next((v for v in rec.get('concerns', []) if v['state'] in ('answered', 'bounded')
                         and v.get('quote') and v.get('turn') == len(ctx['turns']) + 1), None)
        useful = (action and lead.get('signal') not in ('overreach','unanswered') and
                  (answered or (j['action'] and j['level'] != 'hold' and
                                (opinions is None or lead.get('answerQuote')))))
        if missed or wrap and intent == 'defer':
            focus = _clip(active[0]['title']) if active else '还不能确认的条件'
            line = '“' + focus + '”先记作待证。请补好依据，下一次再审。'
            return _wrap(ctx, out, chair, 'defer', '待补证后再议', line, decision['why'], basis)
        if not useful or not (silent or intent == 'limited'):
            if wrap:
                q.update(phase='discussion', text='这个提法先保留，眼下还没有具体的修改意见。')
                rec.update(mode='continue', label=decision['label'], reason=decision['why'])
            return q['speaker']
        subject = action
        if kind=='feedback' and opinions is None and not wrap:
            # A pending local intervention is not a silent room. In particular
            # mentioning the word “proposal” must not erase a live objection.
            from .planning import lookup
            if lookup(ctx):return q['speaker']
        if kind == 'feedback':
            line = (_feedback_line(statement, ctx['answer'], basis)
                    or '把“' + subject + '”作为建议写进修订稿。')
            if active:
                line += '待核的“' + _clip(active[0]['title']) + '”单列。'
            elif '待证' not in line and '待核' not in line:
                line += '预期效果标为待证。'
            if '正式评审' not in line:
                line += '改完带到下次正式评审，今天不作决定。'
            label = '形成修订意见，待正式评审'
            out['decision'] = _decision('verify', label, decision['why'])
            return _wrap(ctx, out, chair, 'limited', label, line, decision['why'], basis)
        topic = ctx['prompt']['topic']
        seats = {x['id'] for x in ctx['board']['people'] if x['powers'].get(topic) in ('approve','consent')}
        ready = {p['id'] for p in out['positions'] if _has_basis(p, ctx['answer'])}
        if opinions and seats and seats <= ready and len(ready) >= 2 and not active:
            line = '“' + subject + '”，这个设计口径先对齐到这里，试行还要另议。'
            label = '形成局部设计共识'
            out['decision'] = _decision('verify', label, decision['why'])
            return _wrap(ctx, out, chair, 'limited', label, line, decision['why'], basis)
        return _wrap(ctx, out, chair, 'defer', '汇总设计意见，待确认',
                     '“' + subject + '”作为备选写进去。还缺必要的确认，改完再一起看。', decision['why'], basis)

    # Explicit, time-limited shadow decision. No scripted/offline votes.
    gate = _gates(ctx, out, opinions or {})
    if wrap and rec.get('mode') == 'limited' and not gate and not rec.get('blockers'):
        term = _plan(ctx, out, statement)
        if term and intent == 'limited' and any(
                p['id']==chair_id and p['powers'].get('mandate') == 'approve' for p in ctx['board']['people']):
            phrase = term + '影子验证'
            note = '只限' + phrase + '，不采购、不扩编，不写正式账或发起真实支付。试运行和移交另议。'
            out['decision'] = _decision('local', '仅同意' + phrase, note)
            scope = _boundary(ctx)
            if scope:
                basis = [scope] + basis
            line = '我们先做' + phrase + '。不采购，不动正式账和资金，到期再看结果。'
            return _wrap(ctx, out, chair, 'limited', out['decision']['label'], line, note, basis)
    if gate and (intent == 'limited' or decision['code'] in ('advance', 'local', 'escalate')):
        out['decision'] = gate
    elif decision['code'] in ('local', 'advance'):
        out['decision'] = _decision('verify', '尚未确定启动', '期限、边界、必要同意和收口意见须对应同一项验证。')
    if missed and silent and not wrap:
        line = '这项还没有说清楚，先把“' + _clip(active[0]['title']) + '”带回去核实，再议是否启动。'
        return _wrap(ctx, out, chair, 'defer', '待补证后再议', line, out['decision']['why'], basis)
    if wrap or (gate and gate['code']=='escalate' and silent and intent=='limited'):
        why = out['decision']['why']
        label = '保留建议，另行报审' if gate and gate['code']=='escalate' else '暂缓验证，补证再议'
        return _wrap(ctx, out, chair, 'defer', label, '先把建议留下。' + why, why, basis)
    return q['speaker']


def sanitize_report(ctx, draft):
    """The notes editor may suggest edits, never enlarge a simulated mandate."""
    for r in draft.get('reviews', []):
        page = str(r['evidence']['p'])
        r['recommendation'] = _safe(r['recommendation'], '请区分原页已有的安排和本次建议。')
        r['nextStep'] = _safe(r['nextStep'], '先核实第 ' + page + ' 页的适用范围，再请有权者判断。')
        r['edit'] = _safe(r['edit'], '第 ' + page + ' 页将待审建议与已确认事项分列。')
    for row in draft.get('viewpoints', []):
        row['opinion'] = _safe(row['opinion'], '本席的意见不代表整场授权。')
        row['talk'] = _safe(row['talk'], '核对所议事项的实际授权范围。')
    return draft
