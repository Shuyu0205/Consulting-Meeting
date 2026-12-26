"""Local evidence checks for the chair, seat and consultant.

Only visible page text is authoritative here. Use table offsets when the full
grid survived rendering. For older excerpts, recover only explicit scenario
amounts and capacity formulae. Recompute from numbers actually extracted.
An unknown or unparsed relation is not evidence for a verdict.

FactBook.audit() returns exact contiguous quotes, a source, and issue records.
Each issue key identifies a page and a proposition, independent of the actor.
A conflict contradicts a supported proposition. An unsupported assertion
(e.g. claiming a queue cannot be queried from an admission stop) is a request
for proof, not a verified contradiction. Both block automatic positive action.
Confirmed applies only to that key, never the entire utterance. Hypotheticals
and proposals remain distinct. corrects() requires positive evidence for every
originally blocked key, including in multi-claim answers.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
import re
import unicodedata

from .cells import grids


def _plain(s):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s))


_NUM = r"(?<![\d.])(\d{1,9}(?:\.\d{1,5})?)(?![\d.])"
_DIGITS = dict(zip("零〇一二两三四五六七八九", (0, 0, 1, 2, 2, 3, 4, 5, 6, 7, 8, 9)))
_SCALES = {"十": 10, "百": 100, "千": 1000, "万": 10000}
_SPAN = re.compile(r"(?<![\d.])(\d{1,6}|[零〇一二两三四五六七八九十百]{1,7})个?(?:半小时|小时(?:半|"
                   r"又?(\d{1,3}|[零〇一二两三四五六七八九十]{1,4})分(?:钟|(?!摊|析|配|担))))")


def _arabic(match):
    s = match.group() if isinstance(match, re.Match) else match
    if s.isdecimal():
        return s
    if all(t in _DIGITS for t in s):
        return "".join(str(_DIGITS[t]) for t in s)
    number, pending = 0, None
    for t in s:
        if t in _DIGITS:
            pending = _DIGITS[t]
        elif t == "万":
            number = (number + (pending or 0)) * _SCALES[t]
            pending = None
        else:
            number += (pending or 1) * _SCALES[t]
            pending = None
    # Colloquial one-thousand-two is 1200. One-thousand-zero-two is 1002.
    if len(s) >= 2 and pending is not None and s[-2] in _SCALES:
        pending *= _SCALES[s[-2]] // 10
    return str(number + (pending or 0))


def _norm(s):
    s = re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))", "", _plain(s))
    # Normalize one duration before looking for a scalar. Otherwise "2 h 15 min"
    # is read as "2 h", and "1 h 30 min" may match an unrelated half-hour.
    s = _SPAN.sub(lambda m: str(int(_arabic(m[1])) * 60 + (int(_arabic(m[2])) if m[2] else 30)) + "分钟", s)
    s = re.sub(r"(?<![\d.])[零〇一二两三四五六七八九十百千万]{1,12}(?=小时|分钟|元|笔|单|次|张|人(?:月|天|配|编)|付了|[,。;？?!]|$)", _arabic, s)
    return re.sub(r"半个?小时", "30分钟", s)


def _fmt(n):
    return format(n.normalize(), "f")


def _time(value, unit):
    return Decimal(value) * (60 if unit.startswith(('小时', '时')) else 1)


def _cell_parts(page):
    """Return contiguous visible fragments. No OCR, screenshots or notes."""
    src = page["text"]
    return [m for m in re.finditer(r"[^·|｜\n\r\t]+", src) if m.group().strip()]


def _clip(page, left, right):
    return {"p": page["p"], "quote": page["text"][left:right].strip()}


def _window(page, cells, i, j):
    return _clip(page, cells[i].start(), cells[j].end())


def _proof(items):
    """Keep distinct same-page fragments. Downstream refs are unique."""
    quotes, refs = [], []
    for e in items:
        if not e or len(_plain(e["quote"])) < 4 or e in quotes:
            continue
        if e["p"] not in refs:
            if len(refs) == 3:
                continue
            refs.append(e["p"])
        quotes.append(e)
        if len(quotes) == 6:
            break
    return quotes, refs


@dataclass(frozen=True)
class _Scenario:
    label: str
    amount: Decimal
    offset: Decimal
    net: Decimal
    proof: dict
    fields: tuple = ()
    offset_name: str = "借款"
    header: dict | None = None


@dataclass(frozen=True)
class _Capacity:
    label: str
    need: Decimal
    base: Decimal
    loan: Decimal
    proof: dict
    header: dict | None = None

    @property
    def spare(self):
        return self.base + self.loan - self.need


_GROSS = r"(?:(?:认可|核准|认定|核定|审定|可报)(?:费用|总额|金额|额)?|报销(?:总额|金额)|合规金额|费用总额)"
_DEBT = r"(?:借款|借支|预借款|预支款?|预付款?)(?!余额)"
_DEDUCT = r"(?:冲抵?|抵扣|扣除|核销|扣回|扣减|抵冲|冲销|抵)"
_OFFSET = r"(?:" + _DEDUCT + r"?(?:原)?" + _DEBT + r"(?:抵扣|扣回|冲抵|核销|冲销|金额|额)?|(?:抵扣|冲抵)(?:金额|额)?)"
_NET = r"(?:(?:实付|净付|补付|应付|实发|实得|实收)(?:净额|金额|款额|额)?|到手(?:金额)?|净额|支付净额)"
_IS = r"(?:款项|额|金额|数|合计|仍为|依然是|仍然是|实际|只是|只有|就是|均为|均是|各为|都是|降至|降到|变成|变为|还剩|仍是|还是|仍按|为|是|有|了|到|成|按|仅|只|剩|:|=|约|共|可|要|应|仍|都){0,3}"
_MONEY = r"(万元|千元|元|块)?"
_TIMES = r"(小时|时|分钟|分)"
_BRANCH_DOWN = r"未批准?|没批|不批准?|降额|改了?单|改低|调低|调减|减额|驳回|拒绝|否决|未获批|未通过|不通过|不予批准|退改|改报|核减|未同意|不含|剔除|扣掉|刨除|调减|扣除费用"
_BRANCH_UP = r"获批|获准|批准|原额|全额|同意超标|允许超标|照批|审核通过|同意特批|全数认可|保留费用|包含"
_BALANCE = r"(?:借款|借支|预支)(?:余额|可冲金额|结余)(?:发生|若|如果|也|又|有|另有|确实|已经)?(?:变动|不同|变化|变更|变了|改变|调整|不足|减少|不够|已变)"
_SAMPLE = r"(?:停收|(?:暂停|停|停止|暂缓|暂不|不再)(?:受理|新增|接单|收单|接新单)|不收新单)"
_QUEUE = r"队列|任务池|系统|平台|清单|待审池|新单|中心|申请|受理|费控|提单|记录|单据|后台|查询"
_INVISIBLE = r"看不[到见]|不可见|查不[出到见]|无法(?:看[到见]|查[询到阅]?|显示|追溯)|不(?:再)?显示|消失|不留痕|没记录|没有记录|丢失|失去查询"
_VISIBLE = r"(?:仍然?|依然|都|一定|肯定|全部|还)(?:可见|能查|能看|可查)|(?:能看[到见]|看得见|能查到)(?:所有|全部)"
_PROPOSE = r"(?<!原)建议|我主张|另案|提议|不妨|重新设计|另设|争取|主张|我们可以|另一个项目|别的项目|我希望|提请修改|建议调整|敏感性(?:测算|分析)|另做|换作"
_IF = r"如果|假(?:设|如)|万一|倘若|若是|若|要是|一旦|假定|设想|会不会|能否|是否|有没有可能|可能会|有可能|暂不确认|尚待|待核|未必|不一定|没(?:有)?说|不代表|不意味着|不等于|并不能|不能(?:说|认定|推断|证明|断言)|还不确定|需要核实|有待验证"
_FIX = r"我(?:刚才|前面)?说[反错]了?|口误|更正(?:一下)?|纠正(?:一下)?|撤回(?:上句|前句|前面)?|改口|不对[,、:]|准确地说|应该说|实际应为|应当是"
_ORIGINAL = r"原案|原表|按表|原文|原例|原材料|原建议|原定|目前|既然|实际已经|既有|已确认|本来就|材料(?:已|里|上|说|表明|写|显示)|(?:第?\d+页|[Pp]\d+)"


def _branch(s):
    if re.search(_BRANCH_DOWN, s):
        return "down"
    if re.search(_BRANCH_UP, s):
        return "up"
    return ""


def _money(value, unit):
    return Decimal(value) * {None: 1, "": 1, "元": 1, "块": 1, "千元": 1000, "万元": 10000}[unit]


_JOINED = re.compile(r"(?:和|与|及|以及)(?:" + _OFFSET + "|" + _NET + "|" + _GROSS +
                      r"|(?:入账|记账|确认|核定)?费用(?:额)?)")
_CHANGE = re.compile(
    r"(?:金额|额度|额|数|部分|的|也|亦|只|随之|同步|仍然|依然|仍|相应|实际|还是|才是|就|会|跟着|应|要|均|都|保持|反而){0,5}"
    r"(?:(?P<flat>不变|没变|没有变化|没有变|未变|没动|不动|一样|照旧|无变化|相同|一致|不调整|不受影响)|"
    r"(?P<less>下降|下调|降低|减少|变少|[少低](?=了|\d)|降(?=了|至|到|\d))|"
    r"(?P<more>上升|上调|提高|增加|变多|[多高](?=了|\d)|升(?=了|至|到|\d))|"
    r"(?P<other>有变化|发生变动|不同|不一样|变了|改变|变动|变化))"
    r"(?:了)?(?P<target>至|到|为|成)?")
_AMOUNT = re.compile(_NUM + _MONEY)


def _movement(clause, term):
    """Attach the change verb to its own monetary column. A destination
    ("down to") is a level, while a distance ("down by") has a sign.
    """
    for anchor in re.finditer(term, clause):
        second = _JOINED.match(clause, anchor.end())
        move = _CHANGE.match(clause, second.end() if second else anchor.end())
        if not move or re.search(r"(?:不是|并非|不能说|不意味着|不代表|不能证明|我不认为|不能承诺|无法保证|不敢说|不能确认).{0,8}$",
                                 clause[:anchor.start()]):
            continue
        amount = _AMOUNT.match(clause, move.end())
        if amount and re.match(r"[%天笔次人个分]", clause[amount.end():]):
            continue
        if re.match(r"(?:的(?:说法|判断|观点))?(?:是)?(?:不对|错误|不成立|不可能|没有依据)", clause[(amount or move).end():]):
            continue
        direction = 1 if move["more"] else -1 if move["less"] else 0 if move["flat"] else None
        return direction, _money(*amount.groups()) if amount else None, bool(move["target"])


def _priced(s, term):
    m = re.search(term + _IS + _NUM + _MONEY, s)
    return _money(*m.groups()) if m else None


def _pieces(s):
    """Two or more named allocations must sum to the same gross on both rows."""
    return tuple((name, _money(n, u))
                 for name, n, u in re.findall(
                     r"(?:^|[,;、])([\u4e00-\u9fffA-Za-z]{1,10}(?:厂|部|店|院|区|司|站|分支))"
                     r"(?:分摊|承担|分担)?(?:为|:|=)?" + _NUM + _MONEY, s))


def _settlement_rows(page, cells):
    """An approved and amended scenario are linked by the settlement identity."""
    rows = {}
    fields = [_norm(c.group()) for c in cells]
    for i, text in enumerate(fields):
        if len(text) > 150 or not _branch(text):
            continue
        label = re.split(r"[,;:。]|" + _GROSS, text)[0]
        if not 1 < len(label) < 21 or not _branch(label):
            continue
        for j in range(i, min(i + 4, len(cells))):
            joined = ",".join(fields[i:j+1])
            if len(joined) > 174 or j > i and _branch(fields[j]) and re.match(_BRANCH_DOWN + "|" + _BRANCH_UP, fields[j]):
                break
            gross, offset, net = (_priced(joined, marker) for marker in (_GROSS, _OFFSET, _NET))
            if None not in (gross, offset, net):
                if gross - offset == net:
                    split = _pieces(joined)
                    if len(split) < 2 or sum(v for _, v in split) != gross:
                        split = ()
                    row = _Scenario(label, gross, offset, net, _window(page, cells, i, j), split)
                    rows.setdefault(_branch(label), []).append(row)
                break
    if all(len(rows.get(k, [])) == 1 for k in ("up", "down")):
        return rows["up"][0], rows["down"][0]
    return ()


def _capacity_rows(page, cells):
    """Convert all operands to minutes, preserving the actual capacity column."""
    for i in range(1, len(cells)-1):
        s = _norm(cells[i].group())
        m = re.search(r"(?:需(?:要)?|用时|负荷|需求)(?:为|:)?" + _NUM + _TIMES +
                      r"?[,、/](?:可用|本岗(?:可用)?|现有|可供|容量)(?:为|:)?" + _NUM + _TIMES, s)
        if not m:
            continue
        borrow = re.search(r"(?:支援|补入|调入|增援|增补|援助|借(?:用|来|调)?|补位|调配)(?:非本人单|(?:初审|复核|对账)(?:岗)?)?"
                           + _IS + _NUM + _TIMES, _norm(cells[i+1].group()))
        if not borrow:
            continue
        pos = i-2 if i >= 2 and re.search(r"\d", _norm(cells[i-1].group())) else i-1
        label = _plain(cells[pos].group())
        if not re.fullmatch(r"[\w与、]{2,16}", label):
            continue
        q = _window(page, cells, pos, i+1)
        if len(q["quote"]) <= 190:
            yield _Capacity(label, _time(m[1], m[2] or m[4]), _time(m[3], m[4]), _time(*borrow.groups()), q)



@dataclass(frozen=True)
class _Rule:
    key: str
    topic: str
    note: str
    proof: tuple
    challenge: str


_EQUIVALENT = {
    "千元": ("元", 1000), "万元": ("元", 10000), "亿元": ("元", 100000000),
    "小时": ("分钟", 60), "时": ("分钟", 60), "分": ("分钟", 1),
    "万笔": ("笔", 10000), "万单": ("单", 10000), "万件": ("件", 10000),
}
_UNITS = r"(亿元|万元|千元|元|万笔|万单|万件|次|笔|项|单|件|张|天|日|工作日|小时|分钟|时|分|家|人天|人月|人|%|个百分点)"
_SCALAR = re.compile(_NUM + _UNITS + "?")


@dataclass(frozen=True)
class _GridValue:
    key: str
    row: str
    column: str
    amount: str
    unit: str
    proof: tuple
    alternatives: tuple = ()

    def compare(self, value, unit):
        if self.alternatives:
            return self.amount == value
        if not unit or not self.unit:
            return Decimal(self.amount) == Decimal(value)
        a, scale = _EQUIVALENT.get(self.unit, (self.unit, 1))
        b, scale_b = _EQUIVALENT.get(unit, (unit, 1))
        if a != b:
            return None
        return Decimal(self.amount) * scale == Decimal(value) * scale_b


def _row_quote(page, row):
    raw = " · ".join(row)
    if not 4 <= len(raw) <= 195:
        return None
    if raw not in page["text"]:
        # Exact original delimiters and spacing are part of the evidence.
        lines = [line.strip() for line in page["text"].splitlines() if
                 [c.strip() for c in re.split(r"[｜|\t]", line.strip().strip("|｜"))] == row]
        if not lines or len(lines[0]) > 195:
            return None
        raw = lines[0]
    return dict(p=page["p"], quote=raw)


def _grid_columns(headings, markers):
    slots = []
    for term in markers:
        indexes = [i for i, heading in enumerate(headings) if i and re.search(term, heading)]
        if len(indexes) != 1:
            return ()
        slots.append(indexes[0])
    return tuple(slots) if len(set(slots)) == len(markers) else ()


def _table_relations(page, table):
    """Bindable column signatures, independent of table order or page ID.

    A deduction must reconcile both scenarios exactly. A staffing calculation
    must use all three operands with explicit time units. No pooling of roles.
    """
    header = _row_quote(page, table[0])
    if not header:
        return (), []
    labels = list(map(_plain, table[0]))
    settlement = _grid_columns(labels, (_GROSS + "|确认|总额|可报", _OFFSET, _NET))
    capacity = _grid_columns(labels, ("需要|需求|所需|负荷|工作量|占用",
                                      "可用|本岗|常规容量|固定容量", "支援|机动|增援|外援|补位|调入"))
    if not (capacity or settlement):
        return (), []
    cases, roles = {"up": [], "down": []}, []
    for row in table[1:]:
        label, proof = _plain(row[0]), _row_quote(page, row)
        if not proof or not 2 <= len(label) <= 22:
            continue
        def read(columns, types, convert):
            result = []
            for i in columns:
                m = _SCALAR.fullmatch(_norm(row[i]))
                if not m:
                    return None
                unit = m[2]
                if not unit and (u := re.search(r"\(" + _UNITS + r"\)$", labels[i])):
                    unit = u[1]
                if not unit or not re.fullmatch(types, unit):
                    return None
                result.append(convert(m[1], unit))
            return result
        if settlement and (side := _branch(label)):
            amounts = read(settlement, _MONEY, _money)
            if amounts and amounts[0] - amounts[1] == amounts[2]:
                debt = re.search(_DEBT, labels[settlement[1]])
                cases[side].append(_Scenario(label, *amounts, proof,
                                  offset_name=debt[0] if debt else "", header=header))
        if capacity and (times := read(capacity, _TIMES, _time)):
            roles.append(_Capacity(label, *times, proof, header=header))
    pair = ()
    if len(cases["up"]) == len(cases["down"]) == 1:
        pair = (cases["up"][0], cases["down"][0])
    return pair, roles


def _grid_values(page):
    """Require unique row *and* column names plus a native contiguous row.
    A clipped, headerless or qualified figure is not a comparable scalar.
    An actor swap is considered only among values named in that same table.
    """
    for g, grid in enumerate(grids(page), 1):
        header = _row_quote(page, grid[0])
        if not header:
            continue
        labels = [_plain(r[0]) for r in grid[1:]]
        headings = [_plain(c) for c in grid[0]]
        actors = tuple(dict.fromkeys(_plain(c) for r in grid[1:] for c in r[1:]
                           if re.fullmatch(r"[\w]{2,18}", _plain(c)) and not re.search(r"\d", c)))
        for i, row in enumerate(grid[1:], 1):
            name = labels[i-1]
            raw = _row_quote(page, row)
            if not 2 <= len(name) <= 32 or labels.count(name) != 1 or not raw:
                continue
            proof = raw, header
            for j, cell in enumerate(row[1:], 1):
                col = headings[j]
                if not 2 <= len(col) <= 30 or headings.count(col) != 1:
                    continue
                key = f"grid.{page['p']}.{g}.{i+1}.{j+1}"
                if m := _SCALAR.fullmatch(_norm(cell)):
                    unit = re.search(r"\(" + _UNITS + r"\)$", col)
                    if unit and not m[2]:
                        col = col[:unit.start()]
                    if len(col) >= 2:
                        yield _GridValue(key, name, col, m[1], m[2] or (unit[1] if unit else ""), proof)
                elif re.search(r"审批|批准|经办|负责|签认|复核|决策|最终决定|归口|主管|归属", col):
                    if _plain(cell) in actors and len(actors) >= 2:
                        yield _GridValue(key, name, col, _plain(cell), "", proof, actors)


def _cell_claim(s, cell):
    row, column = re.escape(cell.row), re.escape(cell.column)
    expression = rf"(?:{row}(?:的|对应的)?{column}|{column}(?:中|里|,)?{row})"
    if cell.alternatives:
        values = "|".join(map(re.escape, sorted(cell.alternatives, key=len, reverse=True)))
        pred = re.search(expression + _IS + r"(?:由)?(" + values + r")(?=负责|办理|决定|审批|签字|签认|执行|,|$)", s)
    else:
        pred = re.search(expression + _IS + _SCALAR.pattern + r"(?=,|$|[。；、而才的与但和一同比应])", s)
    if not pred or re.search(r"不是|并非|不按|不把|不认可|不能按|不建议", s[:pred.start()]):
        return None
    valid = cell.compare(pred[1], None if cell.alternatives else pred[2])
    if valid is not None:
        return valid, _is_conditional(s[:pred.end()])


_FRAME = r"样本|抽样|取样|配额|对照|验证|影子|试验|试点|试跑"
_COUNT = r"(笔|件|单|张|份)"


def _group_counts(page, table):
    """Recover a declared split per trial, without pooling monthly volumes,
    mixing time horizons, or assuming what the sample actually represents.
    """
    for row in table[1:]:
        if not re.search(_FRAME, _plain(row[0])):
            continue
        for value in row[1:]:
            items = re.findall(r"(?:^|[,、;。])([\u4e00-\u9fffA-Za-z]{2,15})"
                               + _NUM + _COUNT + r"(?=[,、;。]|$)", _norm(value))
            if len(items) < 2 or len({u for _, _, u in items}) != 1:
                continue
            counts = {k: v for k, v, _ in items}
            quote = _row_quote(page, row)
            if len(counts) == len(items) and quote:
                yield _plain(row[0]), counts, items[0][2], quote


def _is_conditional(s):
    if re.search(r"不等于|不代表|不意味着|不能(?:认定|说明|推断|断言)|未必|尚无依据|没有说", s):
        return True
    condition = re.search(_IF + "|" + _PROPOSE, s)
    return bool(condition and not re.search(_ORIGINAL, s[condition.start():]))


def _edited(text):
    """Discard a retracted false start, not every intervening sentence."""
    pieces = []
    text = re.sub(r"(?:我不同意|我反对|我不认同|并非|并不是|不能认为|我收回)\s*[“「‘][^”」’]{1,200}[”」’]", "", text)
    text = re.sub(r"[^。！？!?；;\n]{1,100}[？?](?=\s*(?:我算|我看应是|我觉得不|我不认同|不是|不对))", "", text)
    for sentence in re.split(r"[。！？!?；;\n]", text):
        sentence = _norm(sentence)
        sentence = re.sub(_NUM + r"(元|分钟|小时|次|单)?,(?:不对|口误|说错了),?(?:是|应为|应该是)?"
                          + _NUM + r"(元|分钟|小时|次|单)?",
                          lambda m: m[3] + (m[4] or m[2] or ""), sentence)
        edits = list(re.finditer(_FIX, sentence))
        if edits:
            sentence = sentence[edits[-1].end():]
        if sentence:
            pieces.append(sentence)
    return pieces


def _as_hours(n):
    return _fmt(n / 60) + "小时" if n % 60 == 0 else _fmt(n) + "分钟"


class FactBook:
    """Per-request facts. No global material cache or external inference."""

    def __init__(self, pages):
        src = pages.values() if isinstance(pages, dict) else pages
        self.pages = {p["p"]: p for p in src if p.get("kind", "text") == "text" and p.get("text")}
        self.rows = {}
        self.peaks = []
        self.supplement = {}
        self.rules = {}
        self.columns = {}
        self.samples = []
        self.cells = []
        for n, page in self.pages.items():
            for value in _grid_values(page):
                self.columns.setdefault((value.row, value.column), []).append(value)
            cells = _cell_parts(page)
            candidates = []
            tables = list(grids(page))
            for table in tables:
                self.samples.extend(_group_counts(page, table))
                branches, roles = _table_relations(page, table)
                if branches:
                    candidates.append(branches)
                self.peaks.extend(roles)
            if not tables:
                # 6.4 visible-text pages have no grid offsets. Recover only
                # an adjacent stage label + cell whose two unit names, counts
                # and units are simultaneously visible and independently named.
                for i in range(1, len(cells)):
                    stage, value = cells[i-1].group().strip(), cells[i].group().strip()
                    if len(stage) < 22 and re.search(_FRAME, stage) and re.search(r"\d", value):
                        self.samples.extend(_group_counts(page, [[], [stage, value]]))
            if len(candidates) == 1:
                self.rows[n] = candidates[0]
            elif not candidates and (branches := _settlement_rows(page, cells)):
                self.rows[n] = branches
            if not any(role.proof["p"] == n for role in self.peaks):
                self.peaks.extend(_capacity_rows(page, cells))
            for i, cell in enumerate(cells):
                self.cells.append((_norm(cell.group()), page, cells, i))
        self._build_terms()
        for candidates in self.columns.values():
            for cell in candidates:
                reference = f"{cell.row}的{cell.column}"
                figure = cell.amount + cell.unit
                note = f"第{cell.proof[0]['p']}页，{cell.row}行、{cell.column}列为{figure}。"
                if cell.alternatives:
                    ask = f"{reference}一栏写的是{figure}。原来这道判断保留的话，你觉得集中办还能省掉哪一步？"
                else:
                    ask = f"{reference}，我看到的是{figure}。按这个口径，你还会推荐同一个做法吗？"
                self._rule(cell.key, "", note, cell.proof, ask)

    def _find(self, term, following=None):
        for s, page, cells, i in self.cells:
            if not re.search(term, s):
                continue
            j = i
            if following:
                j += 1
                if j >= len(cells) or not re.search(following, _norm(cells[j].group())):
                    continue
            hit = _window(page, cells, i, j)
            if 4 <= len(_plain(hit["quote"])) and len(hit["quote"]) <= 195:
                return hit
        return None

    def _rule(self, key, topic, note, evidence, challenge):
        fragments, _ = _proof(evidence)
        if fragments:
            self.rules[key] = _Rule(key, topic, note, tuple(fragments), challenge)

    def _build_terms(self):
        # Productive cross-links use an explicit relation (e.g. a trigger
        # and its consequence). Matching a person's name never creates one.
        reconfirm = self._find(r"(?:费用|金额|归属).{0,13}(?:变|改).{0,20}(?:重认|重新确认|重审)")
        allocation = self._find(r"(?:按|依据|以)(?:认可|核准|报销)(?:费用|金额|总额|额).{0,5}(?:分摊|分担|分配)")
        self.cycle = self._find(r"补审(?:一次|每次)?[×x*每]?\d+(?:\.\d+)?分钟?")
        for n, (up, down) in self.rows.items():
            debt = up.offset_name
            condition_term = re.escape(debt) + r"余额(?:变化|变动|减少|改变|变更)"
            balance = (self._find(condition_term, r"重算|重核|暂停") or
                       self._find(condition_term + r".{0,12}(?:暂停|核对|重算)")) if debt else None
            gate = reconfirm if up.fields else None
            same = up.offset == down.offset
            paths = "；".join(f"{r.label}：认可{_fmt(r.amount)}−抵扣{_fmt(r.offset)}＝净付{_fmt(r.net)}元"
                            for r in (up, down))
            condition = debt + "抵扣不变" if same else "两情景抵扣额不同"
            if balance and same:
                condition += f"；{debt}余额变动另有处理，不能由费用调整推出"
            ask = "这张单改完，员工还得等重新确认。把这段时间也算进去，集中办还占优势吗？" if gate else \
                "这两种情况的应付金额得分别看。只比较处理速度，能看出金额有没有算对吗？"
            self._rule(f"settlement.{n}", _OFFSET + "|" + _NET + "|" + _BRANCH_DOWN + r"|认可金额|超标|分摊|住宿",
                       paths + "。" + condition,
                       [up.proof, down.proof, up.header, gate, balance, allocation if up.fields else None], ask)
            review = self._find(r"过账前.{0,8}" + re.escape(debt) + "余额") if debt else None
            if review:
                self._rule(f"beforePost.{n}", r"过账|借款余额|核余额|查余额|余额变化",
                           "过账前复核可冲余额。核对动作不代表余额已经变动。",
                           [review, balance, down.proof], ask)
        for row in self.peaks:
            n = row.proof["p"]
            label = row.label
            bare = label.removeprefix("独立").removesuffix("岗")
            spare = row.spare
            margin = ("余" if spare >= 0 else "缺") + _as_hours(abs(spare))
            numbers = f"{label}本岗{_fmt(row.base/60)}＋支援{_fmt(row.loan/60)}−需求{_fmt(row.need/60)}小时，{margin}"
            companion = None
            if self.cycle and re.search(r"初审|审核|受理", label):
                cycle = re.search(r"补审(?:一次|每次)?[×x*每]?" + _NUM + r"分钟?", _norm(self.cycle["quote"]))
                if cycle and Decimal(cycle[1]) > 0 and spare > 0:
                    companion = self.cycle
                    self.supplement[f"capacity.{n}.{label}"] = Decimal(cycle[1])
                    numbers += f"；按每次{cycle[1]}分钟，其他条件不变最多再补审{_fmt(spare // Decimal(cycle[1]))}次"
            ask = f"高峰时{label}加上支援还{margin}。要是退补赶在一起，我们还按原范围同时接吗？" if spare > 0 else \
                f"高峰时{label}加上支援也没有多余时间。碰到缺岗，试行范围是不是该先收一收？"
            self._rule(f"capacity.{n}.{label}", re.escape(bare) + r"|峰日|峰值|余量|刚够|富余|支援|高峰",
                       numbers, [row.proof, row.header, companion], ask)

        stop = self._find(_SAMPLE)
        select = self._find(r"影子(?:运行|试行|验证)|对照(?:样本|取样)", r"(?:\d+(?:单|笔|张|件)|样本|分层)")
        origin = self._find(r"(?:从|在).{1,9}(?:报销|提单)|(?:报销|申请)主单来源")
        if stop:
            issue = ("只拿中心接下的单来比，停收那段可能就漏了。把没接进来的也算上，员工还会少等吗？"
                     if select else "要是只比接下来的业务，暂停新增那段会不会让试验结果显得太好？")
            self._rule("intake", _SAMPLE + r"|样本|抽样|取样|选样|停单|独立替岗|留在属地|只统计|计入对照",
                       "暂停新增限定受理，不能推断单据不可查。若只抽已受理单，可能漏掉未受理部分；配额也不能证明覆盖。",
                       [stop, select, origin], issue)
        for stage, counts, unit, quote in self.samples:
            key = f"sample.{quote['p']}.{stage}"
            summary = "、".join(f"{name}{n}{unit}" for name, n in counts.items())
            self._rule(key, r"样本|样本量|配额|抽样|取样|选样|入样", f"{stage}：{summary}。配额不代表实际覆盖。",
                       [quote, stop], "分组配额我看到了。业务难度不同，怎样比较才能看出这次调整值不值？")
        clocks = self._find(r"退补.{0,10}(?:暂停|停计).{0,14}(?:员工|申请人).{0,12}(?:持续|继续|不停)")
        gate = self._find(r"(?:齐件|材料齐全).{0,16}初审|初审.{0,12}齐件")
        endpoint = self._find(r"(?:到账|员工|申请人)(?:时长|等待|到账).{0,12}(?:百分位|P\d+|分位数)")
        if clocks:
            self._rule("duration", r"员工.{0,8}(?:等|计时|时长|到账)|暂停计时|齐件|到账时长|退补|初审提速",
                       "退补时中心暂停计时，员工等待继续。齐件初审与员工到账不能替代。",
                       [clocks, gate, endpoint],
                       "退补时我们不计时，员工还在等。要是中心的数好看了，怎么知道员工也受益了？")
        if shadow := self._find(r"(?:影子|模拟|测试).{0,20}(?:拦截|禁止|不发|隔离).{0,15}(?:资金|支付|付款|实付|写账)"):
            self._rule("simulation", r"影子|试算|实付|真实支付|实际到账|资金指令",
                       "模拟拦截真实交易；试算金额不证明款已到账。", [shadow, select],
                       "这轮不动真钱，我赞成。拿到试算结果，哪些判断能做，哪些得等真实业务跑过再说？")
        if saved := self._find(r"(?:现金节约|现金收益|实际节省)(?:按|为|是)?(?:零|0|没有)"):
            self._rule("cash", r"现金|节约|省钱|人月|工资|人力成本|减薪",
                       "释放工时与现金节约分列，材料未据此减薪。", [saved],
                       "工时能腾出来，工资照发。我更想知道腾出的时间用在哪件事上，才值得现在投。")

    def _rank(self, text):
        if not text:
            return list(self.rules.values())
        s = _norm(text)
        def weight(r):
            matches = set(re.findall(r.topic, s))
            score = sum(len(x) for x in matches)
            if r.key.startswith("capacity.") and r.key.split(".")[-1] in s:
                score += 10
            return score
        columns = [self.rules[values[0].key] for (row, column), values in self.columns.items()
                   if len(values) == 1 and row in s and column in s]
        return columns + sorted((r for r in self.rules.values() if r.topic and re.search(r.topic, s)),
                                key=weight, reverse=True)

    def guide(self, text="", limit=4):
        """Compact input for a reader. Do not expose unseen pages as quotations."""
        families, priority, extra = set(), [], []
        for rule in self._rank(text):
            family = rule.key.split(".")[0]
            (extra if family in families else priority).append(rule)
            families.add(family)
            if len(priority) >= limit:
                break
        return [dict(refs=_proof(rule.proof)[1], fact=rule.note) for rule in (priority + extra)[:limit]]

    def related(self, text):
        """Primary evidence first, then other pages bearing on the relation."""
        if not text:
            return []
        groups = [_proof(rule.proof)[1] for rule in self._rank(text)]
        return list(dict.fromkeys(refs[j] for j in range(3) for refs in groups if j < len(refs)))


    def _settlement(self, s, ctx, quoted, emit):
        """Compare typed columns on the *same* row. A monetary pair can be an
        ordered change in one column or a parallel claim about two scenarios.
        A balance check is not itself a claim that a deduction changed.
        """
        if not self.rows or not re.search(_OFFSET + "|" + _GROSS + "|" + _NET +
                r"|分摊|分担|预付|余额|借款|抵扣|付款|给员工|付给|到手|照冲|支付", s):
            return
        refs = [n for n in self.rows if n in quoted]
        if len(refs) != 1:
            refs = list(self.rows)
        if len(refs) != 1:
            return
        page = refs[0]
        up, down = self.rows[page]
        key = f"settlement.{page}"
        branches = {"down": down, "up": up}
        same = up.offset == down.offset
        debt = re.escape(up.offset_name)
        marks = {"offset": _OFFSET, "net": _NET, "amount": _GROSS}
        for field, _ in up.fields:
            marks[field] = re.escape(field) + r"(?:分摊|承担|分担)"
        if up.header:
            for heading in re.split(r"[·|｜\t]", _plain(up.header["quote"]))[1:]:
                h = re.sub(r"\(.*\)", "", heading)
                if re.search(_GROSS + r"|确认|总额|可报", h):
                    marks["amount"] += "|" + re.escape(h)
        fallback = "" if re.search(r"已(?:经)?(?:实收|实付|到账|收到|付清)|真实|实际到账", s) else _branch(ctx)
        mentioned = list(dict.fromkeys(_branch(m[0]) for m in
                         re.finditer(_BRANCH_DOWN + "|" + _BRANCH_UP, s)))
        branch = _branch(s) or fallback
        grouped = bool(len(mentioned) == 2 or re.search(r"两(?:种|条|笔|个|行|档|边)|前后|批与不批|批准与否", s))
        comparison = re.compile(
            r"(?:相较于?|相比于?|相对于?|比起?)(?P<base>" + re.escape(up.label) + "|" + re.escape(down.label) +
            "|" + _BRANCH_DOWN + "|" + _BRANCH_UP + r"|原来|原先|之前|原方案)(?:特例|超标|例外|情形|方案|情况|时|后)?")
        if fallback and not _branch(s) and (previous := comparison.search(ctx)):
            branch = "up" if _branch(previous["base"]) == "down" else "down"
            grouped = True
        scope = ""
        for clause in re.split(r"[,、]", s):
            if not clause:
                continue
            current = scope + clause
            scope = current + ","
            # The word after "relative to" identifies the baseline, not the
            # current row. This works in either direction and across columns.
            if other := comparison.search(clause):
                baseline = _branch(other["base"]) or "up"
                subject = clause[:other.start()] + clause[other.end():]
                if _branch(subject) != baseline:
                    branch, grouped = ("up" if baseline == "down" else "down"), True
                    clause = subject
            branch = _branch(clause) or branch
            conditional = _is_conditional(clause) or bool(re.search(
                r"(?:假如|假设|如果|建议|我们可以|提议|万一|若|设想)", current)
                and not re.search(_ORIGINAL, clause))
            # Keep the actual observation if it precedes a proposal or a question.
            proposal = re.search(_PROPOSE, clause)
            if proposal:
                clause = clause[:proposal.start()]
                conditional = _is_conditional(clause)
            if not clause:
                continue

            def evaluate(field, side, price, negated=False):
                if field == "offset" and same:
                    slot, expected = "offset", up.offset
                elif side:
                    selected = branches[side]
                    slot = side + "." + field
                    expected = getattr(selected, field, dict(selected.fields).get(field))
                else:
                    return
                if expected is None or (negated and expected != price):
                    return
                emit(key, slot, expected == price and not negated, conditional, current)

            for field, term in marks.items():
                label = "(?:" + term + ")"
                if field in ("offset", "net", "amount") and (branch == "down" or grouped):
                    move = _movement(clause, label)
                    if move and not re.search(_BALANCE, current):
                        direction, distance, target = move
                        if target and distance is not None:
                            evaluate(field, branch, distance)
                        delta = getattr(down, field) - getattr(up, field)
                        if branch == "up" and grouped:
                            delta = -delta
                        valid = delta != 0 if direction is None else (delta > 0) - (delta < 0) == direction
                        metric = "change."
                        if distance is not None and not target:
                            valid = valid and abs(delta) == distance
                            metric = "delta."
                        slot = "offset" if field == "offset" and same else metric + field
                        emit(key, slot, valid, conditional, current)
                pair = re.search(label + r"(?:的|数额|金额|额|就|均|分别|各|依次|原来|是|按|从|为|由|:){0,6}"
                                 + _NUM + _MONEY +
                                 r"(与|和|或|到|至|(?:改|变|升|降|调|上调|下调|调整)(?:成|为|到|至))"
                                 + _NUM + _MONEY, clause)
                if pair:
                    new_direction = pair[3] not in ("与", "和", "或")
                    order = ("up", "down") if new_direction or len(mentioned) != 2 else mentioned
                    a, b = _money(pair[1], pair[2]), _money(pair[4], pair[5])
                    if not new_direction and "分别" not in s and field in ("net", "offset", "amount"):
                        if {a, b} == {getattr(up, field), getattr(down, field)}:
                            order = ("up", "down") if a == getattr(up, field) else ("down", "up")
                    evaluate(field, order[0], a)
                    evaluate(field, order[1], b)
                    continue
                pred = re.search(label + _IS + r"(?:(?:应|得|要)?(?:改为|改成|降为|降到|调整为|变为))?"
                                 + _NUM + _MONEY, clause)
                if not pred and field == "net":
                    pred = re.search(r"(?:按|付给员工|给员工|发给员工|照原来那?)" + _NUM + _MONEY +
                                     r"(?=给员工|付给|付了|支付|发给|打给|转给)", clause)
                    pred = pred or re.search(r"(?:仍按|原|照旧按|依然按|还是按)" + _NUM + _MONEY +
                                            r"(?=实付|支付|付款|打给|付给)", clause)
                if not pred or re.match(r"[次笔张天小时分人%单]", clause[pred.end():]):
                    continue
                before = clause[:pred.start()]
                if (field == "amount" and re.match(r"认可(?!金额|费用|总额|额)", pred[0])
                        and re.search(r"(?:我们?|他们?|您|大家)(?:也|不)?$", before)):
                    continue  # A speaker agreeing with a figure is not a gross-amount column.
                negated = bool(re.search(r"(?:不是|并非|不应|不再|不能|不得|没法)(?:再|仍|照)?$", before))
                if re.search(r"不足|估算|另有|可能|退还|多冲|少冲|假定|少付|少收|少了|比原来|增加|减少|差额|差异", before[-10:]):
                    continue
                price = _money(*pred.groups())
                evaluate(field, branch, price, negated)
                if grouped and re.search(r"均|都|一律|相同", clause) and field != "offset":
                    evaluate(field, "down" if branch == "up" else "up", price, negated)
            if branch == "down" or grouped:
                # Subject comes before or after the predicate. Do not assign
                # a negation on net pay to the loan mentioned in another clause.
                prior = r"(?:(?:原(?:来|先|有)?|旧)的?(?:数|金额|数额|额度|额|抵扣额|冲抵额|借款额|数目)|同(?:样|一)(?:的)?(?:金额|额)|原样|照旧)"
                reuse = r"(?:再|仍|继续)?(?:按|沿用|照)" + prior
                ban = r"(?:不能|不可|不再|不该|不应|不得|没法|禁止|无法|不宜|不许|不可以)"
                new = (r"(?:调低|降额|减少|下降|下调|变小|变少|变了|降低|调整|变化|不同|缩小|少了|变动|改变|少(?=\d))")
                link = r"(?:也|要|须|必须|必然|跟着|会|一并|随之|自动|相应|就|同样|同步|需要|得|因此|的){0,6}"
                different = (
                    re.search(ban + reuse + r".{0,5}" + _DEDUCT, clause)
                    or re.search(_DEBT + link + ban + r"(?:再|照|继续|依旧|仍然|原样){0,3}" + _DEDUCT, clause)
                    or re.search(_OFFSET + r"(?:金额|额)?" + link + new, clause)
                    or re.search(r"(?:少(?:冲|扣|抵)|不再冲|不再扣|调低|下调|减少|调整)(?:原)?" + _OFFSET, clause)
                )
                stable = (
                    re.search(r"(?:仍|照旧|还|继续|照样|依然)(?:然|可|要|能|可以)?" + reuse + r".{0,6}" + _DEDUCT, clause)
                    or re.search(_OFFSET + r"(?:金额|仍|还是|始终|均|都|也|额度|一直|依然|保持){0,4}"
                                 r"(?:不变|未变|照旧|一样|不动|相同|没变|不受影响|不调整|不下调|没动|不减少|没有变化|无变化|不随.{0,8}变|并未改变)", clause))
                balance = bool(re.search(_BALANCE, current))
                if different and not re.search(r"不(?:一定|是|必|会|需)|没有|未必|不等于|不代表", clause):
                    if balance:
                        # The balance may change for an independent reason;
                        # in that scenario the original numbers no longer bind.
                        emit(key, "balance", True, True, current)
                    else:
                        emit(key, "offset", not same, conditional, current)
                elif stable:
                    emit(key, "offset", same, conditional, current)
                if debt and debt + "余额" in current:
                    if re.search(r"不(?:意味着|表示|等于|代表|说明|能推出).{0,10}余额|余额.{0,8}(?:另|独立|分开|两回事|不一定)", clause):
                        emit(key, "balance", True, False, current)
                    elif trigger := re.search("(?:" + _BRANCH_DOWN +
                            r").{0,30}余额.{0,8}(?:变[了化动更]|减少|少了|下降|不足)", current):
                        if re.search(r"导致|意味着|就是|自然|必然|所以|随之|也|等于|说明|引起|同时|因此|就要|就", trigger[0]):
                            emit(key, "balance", False, conditional, current, unsupported=True)
                if up.net != down.net and re.search(r"(?:仍|继续|还|照样|照旧)按(?:原|旧|之前的)(?:净额|净付额|实付额)(?:付款|付|支付|结算|出款)", clause):
                    if not re.search(ban, clause):
                        emit(key, "down.net", False, conditional, current)
            if up.fields and down.fields and re.search(r"分摊|分担", clause):
                by_net = re.search(_NET + r"|扣完借款后|冲借款后", clause)
                by_gross = re.search(_GROSS, clause)
                if by_net or by_gross:
                    emit(key, "allocation", bool(by_gross) or bool(re.search(r"不按|不能按|不应按|并非按|不是按", clause)), conditional, current)


    def _capacity(self, s, ctx, emit):
        """Match an assertion to one role, its period and its loan assumption."""
        if not self.peaks or not re.search(r"分钟|小时|余量|富余|刚|恰|缺口|用完|补审|空闲|支援|机动|剩余", s):
            return

        def matching(text):
            return [r for r in self.peaks if r.label in text or
                    r.label.removeprefix("独立").removesuffix("岗") in text]

        selected = matching(s)
        if len(selected) > 1:
            # Multi-role utterance. Split only where another named role starts.
            group, active = [], None
            for part in s.split(","):
                found = matching(part)
                if len(found) > 1:
                    return
                if found and active and active != found[0]:
                    self._capacity(",".join(group), "", emit)
                    group.clear()
                group.append(part)
                if found:
                    active = found[0]
            if len(group) != len(s.split(",")):
                self._capacity(",".join(group), "", emit)
            return
        loan = r"(?:借来|借调|支援|机动(?:支援)?|增援|外援)"
        if not selected:
            if re.search(r"峰日|高峰|峰值|月末|初审|补审|余量|" + loan, s + ctx):
                selected = matching(ctx)
            if not selected and re.search(r"峰日|峰值|高峰|初审|补审|" + loan, s):
                value = re.search(loan + r"(?:的|了)?" + _NUM + _TIMES, s) or re.search(_NUM + _TIMES + loan, s)
                if value:
                    selected = [r for r in self.peaks if r.loan == _time(*value.groups())]
                if not selected and len(self.peaks) == 1:
                    selected = self.peaks
        if len(selected) != 1:
            return
        row = selected[0]
        key = f"capacity.{row.proof['p']}.{row.label}"
        s = re.split(r"[,、](?=若|如果|如再|要是|万一|假设|建议|会不会|能否|是否)", s)[0] or s
        conditional = _is_conditional(s)
        # Bind each quantity to its most recent phase. A later "after relief"
        # must not alter the earlier statement of the unaided shortfall.
        phases = list(re.finditer(
            r"(?P<before>本岗(?:自身|自己|本身)?(?:仍|还|就|原|有|剩|没|只|差|缺)|自身|本身|原来|原本|原缺口|"
            r"(?:支援|借调|机动|外援|调入|增援)前|仅靠|不用|不靠|不需要|不借|没有(?:机动|外援|支援))|"
            r"加上|补完|算上|(?:支援|机动|外援|调入|借调|增援|借来)(?:后|全?到位|\d+(?:\.\d+)?(?:小时|分钟))|"
            r"\d+(?:\.\d+)?(?:小时|分钟)(?:的)?(?:支援|借调|增援|外援)(?!前)", s))
        def before_at(pos, default=False):
            return next((m["before"] is not None for m in reversed(phases) if m.start() <= pos), default)
        before = before_at(len(s))
        margin = row.base - row.need if before else row.spare
        bare = re.escape(row.label.removeprefix("独立").removesuffix("岗"))
        metrics = (
            ("need", r"(?:需求|需要|需|负荷)", row.need),
            ("base", r"(?:本岗(?:只有|可用|有|产能|容量)?|现有容量)", row.base),
            ("loan", loan + r"(?:的|了|给" + bare + ")?", row.loan),
            ("spare", r"(?:余量|还有|还剩|剩余|富余|多出|(?<=[后还仍])多|还余|只余|余下|结余|空余|剩下|仅余|剩|余|缓冲)", margin),
            ("shortfall", r"(?:缺口|还需补|原本缺|还差|只差|尚差|还缺|仍差|(?<=[岗前后来])差)", row.need - row.base)
        )
        for tag, term, expected in metrics:
            claims = list(re.finditer(term + _IS + _NUM + _TIMES, s))
            if tag == "loan":
                claims = claims or re.finditer(_NUM + _TIMES + r"(?:的)?(?:支援|借调|机动支援|增援|外援)", s)
                if re.search(r"合计|累计|总共|共计|一共|几天", s):
                    continue
            for claim in claims:
                metric = tag
                if tag == "need":
                    # "Needs 3 min per recheck" and "needs another 2 h" are
                    # different quantities from the full role's peak-day load.
                    subject = s[:claim.start()].rsplit(",", 1)[-1]
                    if re.search(r"缺口|每[次笔单]|补审|单均|额外|追加|支援|机动|另|还|再|不|[0-9][次笔单]|补足", subject):
                        continue
                if tag in ("spare", "shortfall"):
                    base_only = before_at(claim.start(), tag == "shortfall")
                    available = row.base - row.need if base_only else row.spare
                    expected = -available if tag == "shortfall" else available
                    metric = "shortfall" if base_only else "spare"
                correct = _time(*claim.groups()) == expected
                if not re.search(r"(?:不是|并非|不止|并不|不再|没|不够)(?:只)?$", s[:claim.start()]):
                    emit(key, metric, correct, conditional, s)

        # Compare a literal zero to the computed margin. Approximation and
        # scarcity ("nearly full", "very tight") do not imply exact equality.
        extra = re.search(r"(?:还可|还能|最多|再|额外|多|新增|多接|多做|多容纳|增加|追加){1,3}"
                          r"(?:补审|审|承接|接|来|容纳|处理)?" + _NUM + r"(?:次|笔|单)(?:补审|退补)?", s)
        if extra and "补审" in s and key in self.supplement:
            count = Decimal(extra[1])
            expected = margin // self.supplement[key]
            exact = re.search(r"最多|只能|上限|极限|正好", s)
            emit(key, "rechecks", count == expected if exact else count <= expected, conditional, s)
            margin -= count * self.supplement[key]
        if before and re.search(r"本岗(?:就|也|已|仍)(?:够|能应付|能做完)|不(?:需要|用|必)(?:借调|支援|机动|增援)", s):
            if not re.search(r"(?:不是|并非|不能说|不代表|不等于).{0,8}(?:本岗|不需要|不用|不必)", s):
                emit(key, "base_adequate", row.base >= row.need, conditional, s)
        exact = (r"(?:刚刚?|刚好|恰好?|正好)(?:才|就|能|可以)?(?:够|补平|补上|用完|用尽|耗尽|抵消|填平|弥补|打平)|"
                 r"一分(?:钟)?不剩|(?:没有|没|无)(?:任何|一点|1点|一丝)?(?:富余|余量|剩余|缓冲)|"
                 r"(?:一点|1点)?余量(?:都|也)?(?:没|为零|是零|为0|是0)|零余量|不剩(?:余量|时间)|全部用完|用尽了")
        zero = re.search(exact, s)
        if zero:
            prefix = s[:zero.start()]
            if re.search(r"(?:不是|并非|不止|不只|不能说|不代表|不等于|不足以说明)[^,]{0,8}$", prefix):
                emit(key, "spare", margin != 0, conditional, s)
            elif not re.search(r"(?:还没|几乎|差不多|接近|并不|并没有|没说|快要|原本|说错了|大致|大概)[^,]{0,10}$", prefix):
                emit(key, "spare", margin == 0, conditional, s)
        if upper := re.search(r"连" + _NUM + _TIMES + r"(?:都|也)?(?:剩不下|不到|没有)", s):
            emit(key, "spare", margin < _time(*upper.groups()), conditional, s)


    def _boundaries(self, s, ctx, emit):
        if re.search(_FRAME, s) and not re.search(r"月均|每月|日均|原有单量", s):
            groups = [group for group in self.samples if any(k in s for k in group[1])]
            if len(groups) == 1:
                stage, counts, unit, row = groups[0]
                terms = {}
                for name, n in counts.items():
                    pred = re.search(re.escape(name) + r"(?:各|抽|取|抽取|选|给|为|是|样本|名额|配额|共|占){0,3}"
                                     + _NUM + _COUNT + "?", s)
                    if pred and pred[2] in (unit, None):
                        terms[name] = pred[1] == n
                if terms and (len(terms) >= 2 or stage in s):
                    swap = re.search(r"(?:建议|我想|能否|提议|请).{0,25}(?:调整|换|改为|改成|改到|增至|减至)", s)
                    emit(f"sample.{row['p']}.{stage}", "distribution", all(terms.values()),
                         bool(swap) or _is_conditional(s), s)
        if "intake" in self.rules and (re.search(_SAMPLE, s) or
                (re.search(_SAMPLE, ctx) and re.search(r"队列|样本|接收|受理|属地|新单|查询|可见|看不", s))):
            limit = re.search(_SAMPLE, s)
            premise = re.search(_INVISIBLE + "|" + _VISIBLE, s)
            if premise and re.search(_QUEUE, s) and not re.search(r"员工.{0,4}看不见.{0,5}进度", s):
                before = s[:premise.start()]
                contingent = (_is_conditional(before) or re.search(
                    r"可能|待证|不确定|不清楚|谁说|能说|怎么能|是不是|还需验证", before)
                    or re.search(r"压力测试|设想场景|模拟场景", s)
                    or re.search(r"[吗么]$", s) and "既然" not in before)
                negated = re.search(r"不等于|不代表|不意味|不一定|未必|不足以|不能(?:说|证明|断言|推出|推导|认定)|不能据此|并非|无法(?:判断|推断|断言)|没有(?:写|说|依据)|并不(?:表示|说明)|无关", before)
                explicit = self._find("(?:" + _SAMPLE + r").{0,12}(?:" +
                                      (_INVISIBLE if re.search(_INVISIBLE, s) else _VISIBLE) + ")")
                if not explicit:
                    emit("intake", "visibility", bool(negated), bool(contingent) and not negated, s, unsupported=True)
            elif re.search(r"(?:不等于|未说明|没说|不代表|未规定|无法(?:判断|推断)|未必|不能推断).{0,15}(?:可见|能否查|查到|查询|能不能看|显示)|可见性.{0,6}(?:待核|另查|未知|不确定|未定)", s):
                emit("intake", "visibility", True, False, s)
            frame = re.search(r"(?:只(?:看|取|算|抽|从|统计|选|挑|计)|仅(?:取|看|抽|统计|分析|从)).{0,12}(?:受理|接住|接收|接下|接进|中心队列|中心池)", s)
            if frame and re.search(r"(?:代表(?:全部|所有|整体|两厂)|覆盖(?:全部|所有|停收|两厂|整体)|不会(?:漏算|漏掉|遗漏)|没有偏差|没偏差|绝无偏差)", s):
                emit("intake", "coverage", bool(re.search(r"不(?:代表|能代表|能覆盖|足以)|不一定|未必|不能说", s)),
                     bool(re.search(r"能否|会不会|是否", s)), s, unsupported=True)
            elif (frame or limit) and re.search(r"漏(?:掉|算|了|记)|(?:可能|有|会|避免|防止).{0,3}偏差|样本偏|失真|选择偏|少算|不代表|纳入|计入|如何.{0,10}样本|怎么.{0,12}(?:取样|样本|算进去)", s):
                emit("intake", "coverage", True, True, s)
        if "duration" in self.rules:
            for part in re.split(r"[,、]", s):
                if re.search(r"退补|补件|退单|补正", s + ctx):
                    if re.search(r"(?:员工|申请人).{0,7}(?:也|同步|同样|一起|跟着)?(?:暂停|停表|停计|停止计时|不计|不算|不再计|扣除)|(?:双方|两边|两个时钟|两端).{0,5}(?:停表|暂停|停计|停止计时|都不计时)", part):
                        denial = re.search(r"不(?:能|应|要|可|代表|表示|意味|等于|暂停|停表|停计|停止)|并非|不是", part)
                        emit("duration", "wait", bool(denial), _is_conditional(part), part)
                    elif re.search(r"(?:员工|申请人).{0,8}(?:仍在等|还在等|不停|继续|持续|不暂停|照计|不停表|仍计)", part):
                        emit("duration", "wait", True, _is_conditional(part), part)
            if re.search(r"初审.{0,12}(?:等于|就代表|就表示|足以证明|证明|保证|必然).{0,12}(?:员工|到账|少等)", s):
                emit("duration", "metric", bool(re.search(r"不等于|并非|不表示|不代表|不能|不应|不足以", s)), _is_conditional(s), s)
        if "simulation" in self.rules and re.search(r"影子|试算|模拟", s):
            actual = re.search(r"(?:真实(?:付款|支付|出款|入账|资金)|实际到账|真(?:正)?到账|实际付款|已经到账|实付|已支付)", s)
            if actual and not re.search(r"正式|切换后|上线后|实付(?:额|金额)|测算|算例|历史|对照组|模拟原单|既往|模拟既有|真实业务", s):
                neg = re.search(r"(?:不(?:做|能|会|发|代|可|真|入|是|用|等|算|涉|把|作|证)|未|无|没|禁止|拦截|隔离|不.{0,3}真实|另验|无法|不能说明|切断|不认定|不构成|不算).{0,14}$", s[:actual.start()])
                assertive = re.search(r"足以|证明|保证|已经|等于|直接|会作|可以|能完成|视为|就是|确认|会有|已经?实现|发出", s[:actual.start()])
                if neg or assertive:
                    emit("simulation", "actual", bool(neg), _is_conditional(s) and not neg, s)
        if "cash" in self.rules and re.search(r"现金(?:节约|收益|节省)|节约(?:了)?现金|工资(?:下降|减少|节约)", s):
            if re.search(r"按零|为零|是零|按0|为0|是0|不能(?:算|当|认)|没有|并非|不等于|不代表|不能直接|不承诺|未实现|不计|不算", s):
                emit("cash", "realized", True, False, s)
            elif re.search(r"已实现|已经|肯定|等于|直接|就是|一定|折成|节约(?:了)?现金\d|现金(?:节约|收益|节省)(?:为|是|了)?[1-9]", s):
                emit("cash", "realized", False, _is_conditional(s), s)

    def audit(self, text, links=(), *, role="answer", context=""):
        """Check the observable parts of an utterance, never an inferred motive."""
        issues = []
        seen = set()
        ctx = _norm(context or "")
        quoted = {e["p"] for e in links if e.get("p") in self.pages}
        def issue(rule, field, valid, conditional, excerpt, unsupported=False):
            status = "hypothesis" if conditional else "confirmed" if valid else \
                "unsupported" if unsupported else "conflict"
            key = f"{rule}.{field}"
            if (status, key) not in seen:
                seen.add((status, key))
                row = self.rules[rule]
                issues.append(dict(key=key, status=status, note=row.note, claim=excerpt[:240],
                                   evidence=list(row.proof), repair=row.challenge))
        parts = _edited(text)
        for s in parts:
            for (row, column), candidates in self.columns.items():
                if row not in s or column not in s:
                    continue
                selected = (candidates if len(candidates) == 1 else
                            [cell for cell in candidates if cell.proof[0]["p"] in quoted])
                if len(selected) == 1:
                    cell = selected[0]
                    if verdict := _cell_claim(s, cell):
                        issue(cell.key, "value", *verdict, s)
            self._settlement(s, ctx, quoted, issue)
            self._capacity(s, ctx, issue)
            self._boundaries(s, ctx, issue)
        order = {"conflict": 0, "unsupported": 1, "confirmed": 2, "hypothesis": 3}
        issues.sort(key=lambda x: order[x["status"]])
        # A wrong end value cannot be offset by a true starting value.
        issues = sorted({i["key"]: i for i in reversed(issues)}.values(),
                        key=lambda x: order[x["status"]])
        blocked = [i for i in issues if i["status"] in ("conflict", "unsupported")]
        selected = blocked or issues
        proof, refs = _proof(e for i in selected for e in i["evidence"])
        body = "。".join(parts)
        source = "unknown"
        if re.search(_PROPOSE, body):
            source = "position" if role in ("decision", "question") else "proposal"
        elif any(i["status"] == "hypothesis" for i in issues) or _is_conditional(body):
            source = "hypothesis"
        elif issues and not blocked:
            source = "material"
        elif role in ("question", "decision") and re.search("我认为|我同意|我支持|我愿意|我反对|我担心", body):
            source = "position"
        elif blocked:
            source = "hypothesis" if blocked[0]["status"] == "unsupported" else "unknown"
        repair = blocked[0]["repair"] if blocked else ""
        for record in issues:
            record.pop("repair")
        notes = list(dict.fromkeys(x["note"] for x in selected))
        return dict(conflict=bool(blocked), note="；".join(notes[:3]), evidence=proof,
                    refs=refs, issues=issues, source=source, repair=repair)

    def corrects(self, previous_text, new_text, context=""):
        """No topic-wide clearing. A corrected amount must match the same key."""
        old = self.audit(previous_text, context=context)
        if not old["conflict"]:
            return False
        updated = self.audit(new_text, context=previous_text + "。" + context)
        if updated["conflict"]:
            return False
        wrong = {i["key"] for i in old["issues"] if i["status"] in ("conflict", "unsupported")}
        repaired = {i["key"] for i in updated["issues"] if i["status"] == "confirmed"}
        # Two checked endpoints prove the change. A direction alone never
        # clears a wrong distance or a wrong endpoint.
        for key in wrong:
            if m := re.fullmatch(r"(settlement\.\d+)\.(change|delta)\.(\w+)", key):
                both = {f"{m[1]}.{side}.{m[3]}" for side in ("up", "down")}
                if both <= repaired or (m[2] == "change" and f"{m[1]}.delta.{m[3]}" in repaired):
                    repaired.add(key)
        return bool(wrong) and wrong <= repaired
