"""Explicit exclusions, conditional cover and prohibited repeat actions.

A constraint exists only when the document specifies the action *and* its
condition. The policy is drawn from the page. The same input can be correct
on a different deck. Never assign a document claim to a new proposal.
"""
from dataclasses import dataclass
import re
from .facts import _arabic, _norm, _is_conditional
from .cells import grids


@dataclass
class Term:
    key:str
    condition:str
    predicate:str
    included:bool
    links:list
    note:str
    challenge:str


# Vocabulary for matching the dimensions of a cost estimate, not its sign.
DIMENSIONS=[
    r'内部(?:人力|人时|工时|人工|用工)|自有人(?:工|员)|员工工时',
    r'双轨(?:成本|运行|费)?|双线并行|并行期|并轨期|过渡期(?:间)?(?:两边|并行|重复|人工|的工时)',
    r'基础集成|基础对接|系统集成费',
    r'税费|税金|增值税',
    r'培训费|培训成本',
    r'差旅[费成]',
]
COST=r'估算|测算|成本|预算|报价|价差|差额|多花|多付|支出|费用|[万亿]元|投入'
RECEIPT=r'(?:回单|回执|凭据)(?:还|暂|一直)?(?:没|未|缺|晚|延|丢|遗|找不到|不来)|(?:等不到|没有|缺少?|没拿到|没|未收[到齐]|无|少了)(?:银行|支付)?(?:回单|回执|凭据)'
PAY=r'(?:(?:重发|重新|重复|再|二次|第二次|再度)(?:发起|发出|申请|执行|发|打|做|走|办|对外)?(?:付款|打款|付|汇款|支付|转账)|(?:支付|付款)两次|重付)'
NEG=r'并非|并不|不应|不必|无须|不能|不再|不需|不该|不允许|不可以|不可|不许|不得|禁止|严禁|切勿|别|未能|无法|不能据此|不能因此|不等于|不代表|不意味着|无需|并没有'
ABSENCE=r'整日|整天|一天|全日|全天|一整天|一整日'
ABSENT=r'缺席|请假|休假|不在岗|缺岗|离岗|不在|缺位'
SOLO=r'单人|单独|独自|一个人|自己|一人|单靠|只靠|仅靠'
COVER=r'顶|覆盖|代班|顶班|承担|代替|兜住|接手|扛|补位|替补|替岗|承接'
INCLUDE=r'包括|涵盖|包含|含有|含(?:了|在|进)?|计入|纳入|算入|算进|包进|覆盖|算在|纳进'
EXCLUDE=r'不(?:再|予)?(?:包括|涵盖|包含|含|计入|算入|算进|纳入|覆盖|算在)|未(?:含|考虑|包括|计入|包含|纳入|算进)|没(?:有)?(?:纳入|包括|计入|算进)|排除|另计|另算|单列在外|不在.{0,8}内'


def units(t):
    return re.sub(r"[零〇一二两三四五六七八九十百千]{1,9}(?=万|人|年|个月)",_arabic,t)


def sets(t):
    return set(re.findall(r'\d+(?:\.\d+)?(?=万元|万(?!人))',units(t)))


def question(s):
    return bool(_is_conditional(s) or re.search(r'是否|能否|有没有|可否|是不是|要不要|如果|假如|能不能|不如|我建议|希望|能算|若要|不确定|算不算|待确认|需核实|吗$',s))


def truth(valid,s,*,unconditional=False):
    # 'Correct me if...' is not the same as a claim about a revised option.
    if not unconditional and question(s):return 'hypothesis'
    return 'confirmed' if valid else 'conflict'


def statements(parts,pages):
    """Bind an estimate to exclusions on its own page and preserve the
    row defining its quantity. Discard ambiguous multi-project bindings."""
    rows={}
    for s,e in parts:rows.setdefault(e['p'],[]).append((s,e))
    for page,local in rows.items():
        money=[(sets(t),r)for t,r in local if sets(t)]
        for s,e in local:
            if (re.search(COST,s) or money) and re.search(EXCLUDE,s):
                terms=re.split('(?:'+EXCLUDE+')',s,maxsplit=1)[1].split(',')[0]
                dimensions=[d for d in DIMENSIONS if re.search(d,terms)]
                if dimensions:
                    yield Term('estimate.'+str(page),COST,'|'.join(dimensions),False,[e]+[q for _,q in money],
                               '原页的估算范围有明确排除项。'+e['quote'],
                               '即使报价差额不变，把两边还要投入的人力算上，原来的优先顺序会变吗？'
                               if DIMENSIONS[0] in dimensions else '这项费用还在原估算之外。算到同一口径后，原来的选择还划算吗？')
            condition=re.search(RECEIPT,s)
            move=re.search(PAY,s)
            if condition and move and condition.start()<move.start() and re.search(NEG,s[:move.start()]):
                yield Term('repeat.'+str(page),RECEIPT,PAY,False,[e],
                           '原页区分付款结果和证明材料。'+e['quote'],
                           '钱已经付了，补凭据还得等。我们准备把哪一段等待算到员工身上？')
            # Both absent function and proposed substitute must be named.
            absent=re.search(r'([\u4e00-\u9fff]{2,9}?)(?:岗)?(?:'+ABSENCE+r')(?:'+ABSENT+r')(?:时|期间|后)?([\u4e00-\u9fff]{2,7}?)(?:不能|无法|不足以)(?:'+SOLO+').{0,6}(?:'+COVER+')',s)
            if absent:
                role=absent[1].removesuffix('岗')
                deputy=absent[2]
                extra=[]
                for p in pages.values():
                    for grid in grids(p):
                        for row in grid[1:]:
                            if (role in row[0] and re.search(ABSENT,row[0]) and re.search(ABSENCE,row[0])
                                and re.search('替岗|替补|备岗',row[1]) and re.search('停|暂停',row[1])):
                                extra.append(dict(p=p['p'],quote=row[1]))
                yield Term(f'cover.{page}.{role}',re.escape(role),re.escape(deputy),False,[e]+extra,
                           e['quote']+'。'+(extra[0]['quote'] if extra else ''),
                           '平时能支援，不等于整天没人都能顶上。若找不到独立替岗，我们原定的承接范围还合适吗？')


def match(term,s):
    if term.key.startswith('estimate.'):
        if not re.search(term.predicate,s) or not re.search(term.condition,s):return
        included,excluded=re.search(INCLUDE,s),re.search(EXCLUDE,s)
        if not (included or excluded):return
        values=sets(s)
        rows=[r for r in term.links[1:]if values & sets(_norm(r['quote']))]
        if values and not rows:return
        if re.search('补充|新增|加上|另加|再加|建议改|需要把|应当|应该|应计',s) and not re.search('已经|原本|原来|本来',s):
            return 'hypothesis',term.links[:1]+rows
        return truth((not bool(excluded))==term.included,s),term.links[:1]+rows
    if term.key.startswith('repeat.'):
        c,m=re.search(term.condition,s),re.search(term.predicate,s)
        if not (c and m) or re.search(r'付款失败|未支付|未付|原指令失效|已撤销|拒付|退汇|冲正|退票|转回|原款退回',s):return
        negative=bool(re.search(NEG,s[max(0,m.start()-16):m.start()]))
        return truth(negative,s),term.links
    if term.key.startswith('cover.'):
        if not (re.search(term.condition,s) and re.search(term.predicate,s)
            and re.search(ABSENCE,s) and re.search(ABSENT,s) and re.search(SOLO,s)
            and re.search(COVER,s)):return
        if re.search(r'另有|已备|加派|另配|新增替补|配一人',s):return
        return truth(bool(re.search(NEG,s)),s),term.links


def inspect(terms,s):
    candidates={}
    for term in terms:
        result=match(term,s)
        if result:candidates.setdefault(term.key.split('.')[0],[]).append((term,*result))
    for family,items in candidates.items():
        if len(items)>1 and family!='repeat':continue
        term,status,links=items[0]
        yield term.key,status,term.note,links,s,term.challenge
