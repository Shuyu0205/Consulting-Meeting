"""Permission calculus and explicit offline rehearsal for the fictional Lanxu deck.

No transport, models or persistence.  The caller chooses this mode explicitly.
Only synthetic=True activates the cited case. Other material gets conservative
document-navigation prompts; its meaning is not adjudicated by this simulator.
"""
from __future__ import annotations
import re
from dataclasses import dataclass
from collections import Counter
from typing import Any

J = dict[str, Any]


def _hit(pat: str, text: str) -> bool:
    return bool(re.search(pat, text, re.I))


def _clip(s: str, n: int = 42) -> str:
    s = " ".join(str(s or "").split()).strip(" ·。；，")
    return s if len(s) <= n else s[:n].rstrip("，。、；") + "…"


def _norm(s: str) -> str:
    return re.sub(r"[ \u3000\r\t\n]+", "", str(s or "")).replace("％","%").lower()


def _support(x: J) -> int:
    return min(2, max(-2, int(x.get("support", 0))))


def _readiness(position: J) -> int:
    # Legacy entries have only global support. New entries always record
    # item readiness separately, using the same map as policy.apply_decision.
    return {"ready":1,"reserved":-1,"open":0,"outside":0}.get(position.get("issue"),_support(position))


def _power(p: J, topic: str) -> str:
    return p.get("powers", {}).get(topic, "inform")


def _weight(p: J, topic: str) -> int:
    return min(3, max(1, int(p.get("influence", {}).get(topic, 1))))


def _label(p: J) -> str:
    return p.get("name") or p.get("title") or p["id"]


def _by_id(people: list[J]) -> dict[str,J]:
    return {p["id"]: p for p in people}


def _distinct(action, boundary):
    def content(text):
        return re.sub(r"[^0-9a-z%\u3400-\u9fff]","",_norm(text))
    return bool(content(boundary) and content(boundary)!=content(action))


def decide(board: J, topicId: str, positions: list[J], judgment: J | None) -> J:
    """Shared authority boundary. Neither popularity nor hierarchy grants power.

    Positions are opinions for this deliberation, never proof of signed consent.
    Even 'advance' identifies a decision path rather than a real authorization.
    """
    def result(code, label, why):
        return {"code":code, "label":label, "why":why}

    if not judgment:
        return result("verify", "听取意见", "尚未提出可以审议的建议。")
    level = judgment.get("level")
    kind = judgment.get("kind")
    if kind == "conflict" or level == "hold":
        why = _clip(judgment.get("reading"), 120)
        why = why or ("原页和陈述之间仍有差异" if kind == "conflict" else "现有条件不足以继续")
        return result("hold", "暂缓", why + "。仅搁置这项主张，其他议题可继续。")
    people = board["people"]
    pos = _by_id(positions)
    # An absent assessment cannot be replaced by positive pre-meeting sentiment.
    def level_of(p):
        return _readiness(pos.get(p["id"], {}))
    approve = [p for p in people if _power(p, topicId) == "approve"]
    consent = [p for p in people if _power(p, topicId) == "consent"]
    unready = [p for p in consent if level_of(p) <= 0]
    unapproved = [p for p in approve if level_of(p) <= 0]
    def names(ps):
        return "、".join(_label(p) for p in ps)
    lacks = ("需先取得" + names(unready) + "的专业同意。") if unready else ""
    if kind=="pending" and not judgment.get("action"):
        return result("verify", "听取意见", "还没有可以提交审议的安排，先把讨论中的取舍说清。")
    if not approve:
        highest = _by_id(people).get(board.get("highest"))
        where = (f"请{_label(highest)}转呈有权机构" if highest else "提交场外有权机构")
        return result("escalate", "需上提", f"在场无人获授本议题批准权。{lacks}{where}，仅形成建议。")
    authority = names(approve) + ("须共同批准" if len(approve)>1 else "有本议题批准权")
    if unready:
        return result("verify", "待专业确认", f"{authority}。{lacks}支持意向不能替代专业同意。")
    if level not in ("pilot","proceed") or not judgment.get("action") or kind == "pending":
        return result("verify", "需前置验证", f"{authority}。{_clip(judgment.get('boundary') or judgment.get('reading') or '先核清拟议范围与影响',100)}。")
    if unapproved:
        return result("verify", "待审议", f"{authority}，{names(unapproved)}仍有保留。先把依据和限制讲清。")
    if not _distinct(judgment["action"],judgment.get("boundary")):
        return result("verify", "需明确边界", f"{authority}。验证动作不能同时当作限制条件。还需说明哪些事暂时不做，或何时停下。")
    required = "，需" + names(consent) + "专业同意" if consent else ""
    opinion = [p for p in people if _power(p,topicId)=="advise" and level_of(p)<0 and _weight(p,topicId)>=2]
    dissent = f"另附{names(opinion)}的保留意见。" if opinion else ""
    if level == "pilot":
        return result("local", "局部可推进",
            f"{authority}{required}。只可推进限定验证。{_clip(judgment['boundary'],88)}。{dissent}正式实施另议。")
    if not judgment.get("evidence"):
        return result("verify", "需补依据", f"{authority}{required}。正式提请审议前需列明方案依据。")
    return result("advance", "可提请决策", f"{authority}{required}。{dissent}仅限上述提案，正式生效仍以书面授权为准。")


@dataclass(frozen=True)
class Fact:
    topic: str
    page: int
    text: str
    name: str
    cues: str


# Visible sentences as printed in the synthetic asset.  The lookup below also
# checks the sentence against the supplied page before allowing it as evidence.
FACTS = {
    "sequence": Fact("scope",2,"海川制造先试应付，望岚商贸先核样本","试点先后",r"顺序|先后|先选|上线基础"),
    "pilot": Fact("scope",2,"海川制造拟在南京中心试核标准采购应付。","海川的试核范围",r"海川|标准采购|应付"),
    "sample": Fact("scope",2,"望岚商贸只核对账样本，暂不移交。","望岚现阶段的范围",r"望[岚蓝兰]|样本|移交"),
    "books": Fact("scope",2,"两家公司的正式账务仍由属地负责。","正式账务归属",r"正式账|属地|原单位"),
    "factory": Fact("scope",3,"海川制造已打通采购与验收，争议付款留在工厂。","采购争议归属",r"验收|争议|工厂|采购"),
    "rebate": Fact("scope",3,"望岚商贸已上线费控，返利仍要逐户确认。","望岚的返利判断",r"费控|返利|逐户"),
    "month": Fact("scope",3,"通过一个完整月结的验证后，才讨论扩大范围。","扩围条件",r"完整月结|试行|扩大|扩围|拓展"),
    "path": Fact("system",4,"已入账业务沿用原通路","存量通路",r"原通路|旧通路|原来的入账通路"),
    "record": Fact("system",4,"已入账业务只核对原凭证。","原凭证与存量业务",r"已[经]?入账|凭证|记账|制证|原通路|旧通路|重[复制]"),
    "new": Fact("system",4,"仅获授权的新增事项可由南京中心预制凭证。","新增事项权限",r"预制|新增事项|新业务"),
    "receipt": Fact("system",4,"回执缺失时先核实入账状态，未查清前暂停处理。","回执缺失",r"回执|重复入账|入账状态"),
    "estimate": Fact("system",5,"平台增量投资暂估120万元","平台投资测算",r"增量投资|120万|暂估"),
    "cost": Fact("system",5,"120万元尚未获批，不含长期运维费用。","平台投资边界",r"运维|投资|预算|暂估|概算|万元?|费用"),
    "saving": Fact("system",5,"最多减少60万元","复用的可减金额",r"复用最多|减少60|省下|少投"),
    "breakdown":Fact("system",5,"系统改造40万元、试运行支持20万元，实际金额仍需另行核价。","增量投资明细",r"试运行支持|系统改造|核价"),
    "reuse": Fact("system",5,"先验证现有系统能否跨单位汇总未清项，再决定是否新增投资。","复用条件",r"复用|跨单位|未清|现有系统|原系统|旧系统"),
    "six": Fact("staffing",6,"6人是试排方案，尚未核定编制。","试排人数",r"编制|试排|定编|人手|人数|[6六]人"),
    "help": Fact("staffing",6,"月末临时支援计入总工时。","月末支援",r"临时|支援|月末|月底"),
    "backup": Fact("staffing",6,"若备岗无法独立复核，相关业务暂缓移交。","备岗复核",r"备岗|顶岗|替岗|复核"),
    "local": Fact("staffing",7,"属地保留关账和纳税申报","属地责任",r"关账|申报|报税"),
    "adjust": Fact("staffing",7,"南京中心跟踪未清项，属地决定是否调账。","调账判断",r"调账|跟踪|差异"),
    "handover": Fact("staffing",7,"移交前须确认主备岗到位、职责清楚且授权有效。","岗位授权",r"交接|主备岗|分工|职责"),
    "ratio": Fact("value",8,"人效提升30%是远期测算","人效提升幅度",r"人效|30%|远期|首年|三成|百分之三十"),
    "base": Fact("value",8,"基期1300小时，远期1000小时。","同量投入比较",r"1300|1000|小时|基期"),
    "year": Fact("value",8,"首年不承诺人效提升30%。","首年承诺",r"首年|第一年|承诺|人效"),
    "metric": Fact("value",8,"人效按同类业务办结量除以总工时计算。","人效口径",r"办结|同类|分母|单量"),
    "hours": Fact("value",8,"总工时包括中心工时、属地退补和临时借调，借调只计一次。","借调计量",r"借[调人]|工时|退补|支援|双算|计一次"),
    "cash": Fact("value",9,"节省工时不等于节省现金","工时与现金",r"现金|工时|省钱|减员"),
    "net": Fact("value",9,"年净收益需扣除新增运维和过渡支出。","净收益",r"净收益|新增运维|过渡|年收益"),
    "return":Fact("value",9,"以上均为假设。若初始投入120万元，三年静态回本需年均净收益至少40万元。","回本假设",r"回本|三年|40万|年均|回收期"),
    "wages": Fact("value",9,"没有实际减少的工资支出，不能计入现金节约。","现金节约",r"工资|薪酬|支出"),
    "limit": Fact("mandate",10,"本次只审议试点验证范围。","本次审议范围",r"验证范围|审议|批准|本次"),
    "separate": Fact("mandate",10,"扩大范围、正式移交和采购签约分别报批。","另行审批",r"移交|扩大|扩围|签约|采购|报批"),
    "authority": Fact("mandate",10,"未获授权不交账，未获采购批准不签约。","交账与签约",r"授权|交账|合同|签约"),
}

DEFAULTS = {
    "scope": ("sample", "factory"), "system": ("record","reuse"),
    "staffing": ("six","local"), "value": ("ratio","cash"),
    "mandate": ("limit","separate")
}

SUBJECT = {
    "scope":r"海川|望[岚蓝兰]|批次|首批|试点|试核|采购应付|试行|范围|争议|返利|先试|样本|标准单|移交",
    "system":r"系统|平台|通路|复用|投资|凭证|回执|接口|方案选型|入账|记账|未清项|正式账|采购费|预算|运维|一百二十万|120万",
    "staffing":r"关账|申报|备岗|试排|定编|岗位|编制|[6六]人|人手|调账|替岗|备份|独立复核|分工|人力|排班",
    "value":r"人效|现金|效益|净收益|省钱|工时|薪酬|借调|节约|减员|工资|三成|百分之三十|30%",
    "mandate":r"授权|批准|签约|报批|审议|扩围|审批|交账|拍板|扩大范围|采购合同|生产切换|全量切换"
}


def _page_map(ctx: J) -> dict[int,str]:
    return {p["p"]: p.get("text","") for p in ctx.get("pages", []) if p.get("p") and p.get("kind") != "hidden"}


def _match_fact(f: Fact, pages: dict) -> J | None:
    text = pages.get(f.page,"")
    needle = f.text.rstrip("。")
    if needle in text:
        return {"p":f.page,"quote": f.text if f.text in text else needle}
    # Some office renderers insert soft line breaks inside a single text box.
    m = re.search(r"\s*".join(map(re.escape,needle)), text)
    if m:
        return {"p":f.page,"quote":m.group(0)}
    return None


def _evidence(keys: list[str], pages: dict) -> list[J]:
    rows = []
    for k in dict.fromkeys(keys):
        verified = _match_fact(FACTS[k],pages)
        if verified and verified not in rows:
            rows.append(verified)
    return rows


def _clauses(t: str) -> list[str]:
    return [s.strip() for s in re.split(r"[，,。；;！!？?\n]",t) if s.strip()]


def _piece(text, pattern):
    return next((s for s in _clauses(text) if _hit(pattern,s)), "")


def _from_text(topic: str, text: str, pages: dict) -> list[J]:
    ns = _norm(text)
    def score(k):
        f = FACTS[k]
        return (5*int(_norm(f.text).rstrip("。") in ns) + len(set(re.findall(f.cues,ns))) + (2 if _hit(fr"p0?{f.page}\b|第{f.page}页",ns) else 0))
    chosen = sorted((k for k,f in FACTS.items() if f.topic == topic and score(k)),key=score,reverse=True)
    picks = []
    for k in (*chosen,*DEFAULTS[topic]):
        if k not in picks and (not picks or FACTS[k].page != FACTS[picks[0]].page):
            picks.append(k)
        if len(picks) == 2:
            break
    return _evidence(picks,pages)


# A factual objection has to contradict a visible predicate. The broader subject
# patterns only route discussion; they do not establish truth or grant consent.
_FIX = r"更正|纠正|撤回|收回|口误|说错|讲错|刚才有误|前面有误|刚才不准确|改口|作废|澄清|撤销|(?:哦|啊|哎|呃)?不对[，,；;]"
_PULL = r"收回|撤回|作废|撤销"
_CONDITION = r"假设|如果|倘若|要是|即使|除非|是否|能否|一旦|例如|比如|其他项目|另一家|类似项目|上个项目|假如|假定|若"
_CHANGE = r"建议|提议|我主张|我会|可以考虑|改成|改为|改用|我反对|不同意|不认为|不赞成|不主张|不建议|反对|未必|不等于|不能把|别把|不要把|不能说|不代表|不同于|不意味着|并非|不是|并不|不该|不应|没说|没写|不能据此"
_DEFER = r"保留|未定|暂缓|暂不|不能|待核|先不|先别|有待|未获|不承诺|不宜|不动|另议|另报|不等于|不代表|不会|有疑问|不能确定|不意味着|不确定|未确认|不认可|不建议|不赞成|不主张|不应该|不该|不宜|先查|还需|待确认|没把握|资料不足|依据不足|需确认|另行|核实后|改由|不授权"
_PROPOSE = r"建议|主张|请|提议|不赞成|支持|反对|我更倾向|我会|我认为|我倾向|先|只做|仅做|保留|另立|另报|交给|暂缓|暂不|不承诺|可以考虑|优先|应该|改为|避免|仍由"
_TEST = r"复核|核对|核清|对照|试排|试核|试跑|验证|试行|试做|先试|并行|比较|对比|重算|复算|试算|试岗|审阅|试办|试验|核查|跑一|试一个|试一|抽查|走完|回看|复盘|清点|试点做|先[^，。；,]{0,6}试(?!点范围)|拿.{0,15}对账|先.{0,8}确认"
_LIMIT = r"仅|只[做试看核验选算计拿限]|先[做试验排核对比拿看在选用按]|不[动改碰变做交转扩增报拨批切签撤挪算定移写]|仍[由按在]|保留|沿用|部门另|单独[算报议]|另行|退回|回到|放回|收窄|缓[办做]|不付|不再|暂[缓不]|当且仅当|保持原|继续由|原授权|依旧|再[议定看决定]|留在|前不|不承诺|不纳|再谈|再考虑|再放行|再提|再报|不申请|不再新增|不另投|不投入|不增加|不核定"
_ANCHOR = r"一个月|一月|本月|本期|首月|一轮|完整月结|月底|月末|月结|同一|同类|一批|一笔|试点单|样本|只读|现有|历史|首批|小范围|[1一]家|各取|对照|限定|逐户|工时|退补|未清|差异|支援|借调|备岗|返工|净收益|账龄|重复|小时|节约|旧系统|金额|回执|原凭证|只看|获批|名单|授权|一致"
_EFFECT = r"因为|所以|否则|意味着|取决于|导致|影响|多做|没省|减少|多花|多一|重复|减员|浪费|争议|错付|双算|重付|多付|推迟|退回|延迟|少付|少做|提前|停下|失去|越权|中断|增加|代价|防止|避免|节约|少发|风险|返工|抵消|不应|不等于|不能|不同|未必|才[能有]|不代表|无权"
_STOP = r"若|未[获过达通清授权批]|若是|不清|如果|一旦|差异|对不上|不一致|没有|不降|失败|有错|以前|之前|未能|未查|只要|否则|未解决|不满足|不达|不过|无效|做不到|断档"
_CASE = r"案例|同行|相似项目|另一个项目|上一个项目|类似项目|上次|另一家|我们做过|我们服务|上个项目|服务过|(?:以前|之前|过往|曾经|过去).{0,8}(?:做过|项目|客户|公司|集团)"
_HYPE = r"全力以赴|高质量|统筹规划|齐心|组织保障|协同推进|加强沟通|重视|持续优化|保证成功|赋能|一定做好|全面推进|顺利落地|稳妥推进|您的判断|您说得对|我同意|全力支持|没问题|请放心|一定支持|英明|都可以|一定可以"
_DANGER = r"保证.{0,11}(?:完成|达成|回本|成功|没问题|[0-9]|提升|节约|一定|签约|通过)|包票|百分百|零风险|百分之百|万无一失|无条件|一定能|马上全量|直接签约|直接交账|全量切换|直接全面切|无需授权|不需要授权|不用再批|先上车|默认通过|直接切换|不用审批|立刻全部|年底一定|当场签|直接移交|承诺.{0,8}(?:30%|三成|降本|省人|节约)"
_CHECK = r"方案|原文|材料|页|事实上|确实|事实|已有|已经|明确|目前|获批|实际|现状|规定|确认了|批复"
_CORRECT = {
    "sample": r"望[岚蓝兰].{0,12}(?:先核|只核|只看样本|暂不|先不|不移|不交|不接)",
    "pilot": r"海川.{0,16}(?:试|采购应付|应付|没有移交|暂不移交)",
    "factory": r"争议.{0,9}(?:工厂|厂方|原单位|属地)",
    "record": r"已.{0,4}入账.{0,15}(?:只|仅|不再|不重|不能再|原凭证|核对)",
    "cost": r"120万.{0,18}(?:估|未|不含|没[有批获]|不包括)|(?:暂估|估算|概算|未批|预算.{0,3}未批).{0,12}120万",
    "six": r"(?:6人|六人|6名).{0,15}(?:试排|未[获核定批]|不[是定锁])|试排.{0,6}(?:6人|六人)",
    "local": r"(?:属地|原单位|原公司|当地).{0,10}(?:关账|申报)|(?:关账|申报).{0,10}(?:属地|原单位|原公司|当地)",
    "adjust": r"属地.{0,10}调账|调账.{0,8}属地",
    "ratio": r"(?:30%|三成|百分之三十).{0,15}(?:测算|远期|参考|未兑现|非承诺|不承诺|不是承诺)|(?:远期|测算|不承诺|规划参考).{0,15}(?:30%|三成|百分之三十)",
    "hours": r"(?:借调|支援).{0,9}(?:只计一次|不重复|一遍|算一次|记一次|只算一|计入|算进)|(?:包括|包含|计入|算进).{0,17}(?:借调|支援)",
    "cash": r"工时.{0,14}(?:不等于|未必|不意味着|不能|不能直接).{0,10}(?:现金|工资|减员|省钱)",
    "separate": r"(?:正式|移交|签约|扩围|采购).{0,18}(?:未批|另行|单独|报批|另报|仍需|不签|需再|另议)",
    "authority": r"未获.{0,10}不[交签]|没有授权.{0,5}不[交签]"
}


def _deem(t: str) -> str:
    t = _norm(t)
    return (t.replace("百分之三十","30%").replace("三成","30%").replace("三十个点","30%")
            .replace("一百二十万","120万").replace("六人","6人").replace("六名","6名")
            .replace("望蓝","望岚").replace("望兰","望岚").replace("海穿","海川"))


def _assertions(text: str):
    """Keep provenance of claims. A question, withdrawn quotation or
    counterproposal is not an assertion that the deck says so."""
    for match in re.finditer(r"([^。？！!?；;\n]+)([。？！!?；;\n]|$)", _deem(text)):
        sentence,end = match.groups()
        if end in ("?","？") or _hit(_CONDITION+"|"+_CASE, sentence):
            continue
        if _hit(_FIX, sentence):
            # Retractions often repeat the exact claim being withdrawn.
            sentence = re.sub("“[^”]*”|「[^」]*」|\"[^\"]*\"", "", sentence)
            if _hit(_PULL,sentence):
                # “收回刚才那句…，新提议是…” leaves the new statement
                # accountable but does not repeat the withdrawn assertion.
                sentence=re.sub(r"(?:^|[，,])[^，,]*(?:"+_PULL+r")[^，,]*", "",sentence)
            sentence = re.split(_FIX, sentence)[-1]
            sentence = re.sub(r"^[，,]?(?:我)?(?:原来|之前|刚才|前面).{0,5}(?:说|提到|讲|指)[^，,]*","",sentence)
        for part in re.split(r"但是|但我|不过|然而",sentence):
            # A factual lead remains verifiable ahead of a new proposal.
            proposal = re.search(_CHANGE,part)
            if proposal:
                part = part[:proposal.start()].strip("，,")
            if not part:
                continue
            if _hit(r"暂不确定|我想确认|需要核实|无法确认|还需确认|有待核实|待确认|请确认|请问|恐怕|没有依据|不确定|还不清楚",part):
                continue
            yield part


def _contrary(s: str) -> str | None:
    """Narrow direct contradictions only, never apply a 'missing detail' penalty."""
    if _hit(r"(?:120万|平台|增量投资|[Pp]5|第5页|预算)",s):
        val = re.search(r"(?<![0-9])(\d{1,6}(?:\.\d{1,2})?)万(?:元)?",s)
        if val and float(val.group(1))!=120 and _hit(r"(?:暂估|增量投资|平台投资|投资额|总投入|总投资|项目概算)",s) and not _hit(r"净收益|运维支出|节约|假设|预计可省|部分|减少|节省|改造|试运行|抵扣|可省|少投|扣减|差额|削减|还需|之后",s):
            return "cost"
        # Qualify *what* was approved or included. “已提交审批” and “如果
        # 获批” refer to a request or condition, not approval of this budget.
        item=r"(?:120万|增量投资|预算|平台[费款]用?|平台投资|第5页|p5)"
        award=r"(?:已(?:经)?(?:获批|批复|核准|核定|审批通过|审批(?!中|待)|批了|批下|批准|通过审批|批好|走完审批)|获批了|批下来了|审批通过了|批完了|拿到(?:了)?批复|批了)"
        include=r"(?:含|包[含括]|涵盖|覆盖|包[进在]|算进|计入)"
        upkeep=r"(?:运维|维护|维保)"
        if _hit(item+r".{0,22}"+award+"|"+award+r".{0,10}"+item,s) and not _hit(r"没[有能]?批|未批|尚未|未获|没有通过|误以为|不等于|不能说|并未|并没|还没|无法|不[能应会]",s):
            return "cost"
        if _hit(item+r".{0,22}"+include+r".{0,10}"+upkeep+r"|"+item+r".{0,15}"+upkeep+r".{0,10}(?:在内|算在|在里|含在|计入)",s) and not _hit(r"不[含包计涵在算]|未[包计含涵]|尚未|不应|不能|没有|不应|还没|另[计算]",s):
            return "cost"
    if _hit(r"人效|30%|第8页|p8",s):
        value = re.search(r"(\d{1,3}(?:\.\d{1,2})?)%",s)
        if value and float(value.group(1))!=30 and _hit(r"人效.{0,14}(?:测算|提升|提高|目标)|远期测算|第8页写|p8明确",s):
            return "ratio"
        if _hit(r"30%|人效",s) and not _hit(r"不[宜能是应会可敢作当做把承]|无|并未|尚未|还没|未[实承达]|不能|不等于|不能作为|非首年|未必|未承诺|不作为",s):
            if _hit(r"已经?(?:达到|提升|实现|兑现|达成|提高)|首年.{0,8}(?:硬指标|必须|承诺|保证|已定)|(?:首年|第一年).{0,7}(?:提升|兑现|实现|至少).{0,4}30%|30%.{0,10}(?:首年|今年).{0,5}(?:指标|达成|兑现|承诺|完成)|承诺.{0,9}(?:首年|第一年)|首年就能",s):
                return "ratio"
    if _hit(r"人(?:员|手)|定编|编制|试排|人已|岗位|第6页|p6|南京中心",s):
        val = re.search(r"(?<![0-9])(\d{1,3})[人名]",s)
        if val and int(val.group(1))!=6 and _hit(r"(?:试排|定编|中心(?:共|总计|合计|按)|总人数)",s) and _hit(r"方案|原文|材料|页|p6|已经|已批|核定|写的是",s) and not _hit(r"其中|应付核对|机动|备岗|独立复核|新增|缺口|增减|人.{0,9}[0-9]人",s):
            return "six"
        if _hit(r"(?:已(?:经)?(?:核准|核定|定下|定编|批准|锁定|获批|审批通过|定岗)|正式定编|编制.{0,6}已[定批]|正式编制.{0,5}(?:是|为)6人|6人.{0,7}(?:就是|是)正式编制)",s) and _hit(r"6人|6名|中心|第6页|p6",s) and not _hit(r"暂不|未核|还没|尚未|先不|不[是定]|没有|不能|不会|无权|尚待|何时|才能|再考虑|暂缓|拟于|才会|不作|不做|不锁|不批|不予|请示|不提|只试",s):
            return "six"
    for key, contradiction, neg in (
        ("sample",r"望岚.{0,14}(?:已(?:经)?.{0,6}(?:移交|接账|交账|上收|完成交接)|正式接管)|(?:两家|全部).{0,9}已经?.{0,6}(?:正式移交|全部移交|交账)","暂不|还没|尚未|没有|不再|未曾|暂缓|不可|未移交|延后"),
        ("pilot",r"海川.{0,13}(?:已[经]?全部移交|已经?交账|正式移交完毕|已全面上线|已[经]?正式移交)","暂不|还没|尚未|没有"),
        ("factory",r"争议付款.{0,10}(?:已交|由|归)(?:南京)?中心|中心.{0,8}(?:已接管|负责裁定).{0,6}争议付款","暂不|还没|尚未|没有|不归|不能|不由"),
        ("adjust",r"(?:南京)?中心[^，,]{0,8}(?:负责|决定|全权|独自)[^，,]{0,6}调账|调账[^，,]{0,7}(?:归|由)(?:南京)?中心","不能|无权|不[归由是应得负再]|不代替|仍由属地"),
        ("local",r"(?:关账|申报|报税)[^，,]{0,13}(?:已移交|[归由交]给?|已[经]?交给)(?:南京)?中心|(?:南京)?中心[^，,]{0,9}(?:负责|接管|接手|已承接|全权办理)[^，,]{0,8}(?:关账|申报|报税)","未移交|不归|不由|不[再是能应会负责接]|没有|无权|留在属地|仍由属地|不能"),
        ("record",r"已[经]?入账.{0,19}(?:重复|重新|再[记做制生入]|二次记|再来一遍|重制|再过账)","不能|避免|防止|不会|不再|无需|不重|不[要该可应]再|不要|不应|不得|不用"),
        ("receipt",r"(?:回执缺失|没[有收]到回执|无回执).{0,14}(?:直接|立即|照常|自动).{0,5}(?:重记|再付|补记|过账|补制|重付)","不能|禁止|先不|不应|不得|不再|不许|不敢"),
        ("hours",r"借调.{0,10}(?:算两次|计两次|计2次|重复计算|不计入总工时)|总工时.{0,9}(?:不含|不计).{0,8}(?:借调|退补)","不能|避免|不应|不得|不再|不重复"),
        ("cash",r"节[省约]工时.{0,3}(?:就等于|等同于|直接等于|全部折算|就是|可直接计入).{0,8}现金","不能|不等于|不应|不得"),
        ("separate",r"(?:签约|正式移交|扩围|采购|全面切换).{0,9}(?:已经?获批|已通过|已经?批准|已[获]?授权|无须.{0,4}再批|无需报批)|(?:本次|今天|这次|试点通过).{0,9}(?:已[授权批同]|即可|自动).{0,10}(?:正式移交|签约|扩围|交账)","不能|不等于|尚未|不代表|不应|不在"),
    ):
        if _hit(contradiction,s) and not _hit(neg,s):
            return key
    return None


def _mistake(text: str, pages: dict) -> list[str]:
    keys = [k for s in _assertions(text) if (k:=_contrary(s)) and _match_fact(FACTS[k],pages)]
    return list(dict.fromkeys(keys))[:6]


def _removed(ctx: J, topic: str, text: str, pages: dict) -> list[int]:
    n = _deem(text)
    if not _hit(_FIX,n):
        return []
    done = {j for t in ctx["turns"] for j in (t["result"].get("judgment") or {}).get("resolves",[])}
    superseded = []
    for i,old in reversed(list(enumerate(ctx["turns"],1))):
        j = old["result"].get("judgment") or {}
        if i in done or j.get("kind") != "conflict":
            continue
        keys = _mistake(old["answer"],pages)
        explicit = _hit(fr"(?:第{i}(?:次|轮|段|条|句)|发言(?:第)?{i}(?![0-9页]))",n)
        rejected = _hit(_PULL+"|口误|说错|讲错",n)
        if explicit and rejected:
            superseded.append(i)
            continue
        # A slide number, or a generic term such as “费用”, cannot retire a
        # different statement. Require a named subject and a correction act.
        anchors={"cost":r"120万|平台投资|预算|增量投资","ratio":r"30%|人效",
                 "sample":r"望岚","pilot":r"海川","six":r"6[个人名]|定编|编制"}
        if not keys or not all((_hit(_CORRECT.get(k,r"(?!)"),n) or
            (rejected and _hit(anchors.get(k,FACTS[k].cues),n))) for k in keys):
            continue
        superseded.append(i)
    if not superseded and ctx["turns"] and _hit(_PULL,n) and _hit("刚才|上一句|前一句|上句话|上一条|上个判断",n):
        last=ctx["turns"][-1]
        if (last["result"].get("judgment") or {}).get("kind")=="conflict" and last["prompt"]["topic"]==topic:
            superseded.append(len(ctx["turns"]))
    return sorted(superseded)


def _unwarranted(text):
    # Risk is about the consultant's own commitment, independent of what
    # the slides say. Preserve quoted, negated and hypothetical statements.
    for unit in re.split(r"[。；;]",text):
        if _ask(unit) or _hit(_CASE+"|"+_FIX,unit):
            continue
        for part in _clauses(unit):
            for hit in re.finditer(_DANGER,part):
                prefix=part[:hit.start()]
                if _hit(r"不$|不[敢会可应宜需直接能要予作准提建议]+$|尚未|不能|无法|未获|未批|没有|不接受|反对|拒绝|别|禁止|避免|防止|不能由此|不赞成|无权|不主张|不等于|不同意|不支持|不[能可]以|不承诺|不保证|不可|不应|未授权|毫无依据|尚无|并非|不是|未有|不代表",prefix):
                    continue
                if _hit(r"不能|不允许|不可|无权",part[hit.end():]):
                    continue
                return True
    return False


def _ask(t: str) -> bool:
    return _hit(r"(?:(?:您|你们|各位|管理层|大家|客户).{0,10}(?:是否|希望|觉得|更|同意|担心|能否|怎么|愿意)|请问|能不能先确认|我先问|想问|想确认|反问|方便说|请教|你们觉得|你们希望|我想先听|请您|吗$|[?？]$)",t)


def _substance(text: str) -> str:
    """Retain independent statements while leaving a question open.

    'I suggest X. Does that change your concern?' contains both an offer
    and an invitation. The second act must not erase or certify the first.
    """
    keep=[]
    for m in re.finditer(r"([^。？！!?；;\n]+)([。？！!?；;\n]|$)",text):
        body,end=m.groups()
        if not _ask(body+end):
            keep.append(body+end)
            continue
        parts=re.split(r"[，,]",body)
        for i,part in enumerate(parts):
            if _ask(part) or _hit(r"请(?:问|教|您)|您看|要不要|是否愿意|如何看|怎么看",part) or i==len(parts)-1:
                prefix="，".join(parts[:i])
                if prefix and _hit(_PROPOSE+"|"+_TEST+"|"+_FIX+"|"+_CHECK+"|"+_DEFER,prefix):
                    keep.append(prefix+"。")
                break
    return "".join(keep).strip()


def _j(kind,reading,evidence,action="",boundary="",level="verify",resolves=None):
    return {"kind":kind, "reading":reading, "evidence":evidence, "action":action,
            "boundary":boundary, "level":level, "resolves":resolves or []}


def _proposal_parts(text):
    parts = _clauses(text)
    action = next((s for s in parts if _hit(_TEST,s) and _hit(_PROPOSE,s)), "")
    action = action or next((s for s in parts if _hit(_PROPOSE,s)),"")
    action = action or next((s for s in parts if _hit(_TEST,s)),"")
    # “先验证” is an action. It says nothing about what is protected.
    # A terse proposal can still include a separate limit without a comma.
    protected=r"暂不|先不|只读|不(?:动|碰|签|转|交|批|锁|扩|增|投|记|改|定|预|切|接|承诺|列入|移交|核定|纳入|采购|新增|出资|花钱|付款|买)|仍由|仍按|留在|另行|另报|另议|保持|暂停|只核|只做|只看|限于|仅限"
    limits = [s for s in parts if _distinct(action,s) and (_hit(protected,s) or _hit(_LIMIT, re.sub(r"先[做试验排核对比拿看在选用按]","",s)))]
    if action and not limits:
        tail=re.search(protected,action[4:])
        if tail and _hit(_TEST,action[:4+tail.start()]):
            start=4+tail.start()
            limits.append(action[start:])
            action=action[:start]
    # Keep the condition alongside a stop proposal, rather than quoting only its conclusion.
    for i,s in enumerate(parts[1:],1):
        if _hit(_STOP,parts[i-1]) and _hit(_LIMIT+"|暂停|停下",s) and _distinct(action,s) and _distinct(action,parts[i-1]):
            limits.append(parts[i-1]+"，"+s)
    return _clip(action,104),_clip(limits[-1],104) if limits and _distinct(action,limits[-1]) else ""


def _signals(t: str, topic: str, ctx: J) -> J:
    asks = _ask(t)
    body = _substance(t) if asks else t
    t = body or t
    s = _deem(t)
    test = _hit(_TEST,s)
    anchor = _hit(_ANCHOR,s)
    bound = _hit(_LIMIT,s)
    related = _hit(SUBJECT[topic],s)
    # Short natural supplements can complete the preceding limited proposal.
    prev = ctx["turns"][-1] if ctx["turns"] else None
    before = ""
    if prev and prev["prompt"]["topic"]==topic and prev["result"]["judgment"]["kind"] in ("proposal","supported","correction"):
        before = _deem(prev["answer"])
    if before and (test or bound or anchor) and _hit(SUBJECT[topic],before):
        related = related or _hit(r"如果|仍由|只做|只核|一轮|一个月|否则|差异|只看|暂不|核对|这一步|先不|不[动改]|回退|不通过|暂停|再议",s)
    action, limit = _proposal_parts(t)
    validation = bool(test and anchor and related)
    if before and related and (validation or bound and (_hit(_STOP,s+" "+before) or limit and _hit(_TEST,before))):
        earlier_action,earlier_limit = _proposal_parts(prev["answer"])
        if not action or not test:
            action = earlier_action or action
        limit = limit or earlier_limit
        validation = validation or (_hit(_TEST,before) and _hit(_ANCHOR,before))
    case = _hit(_CASE,s)
    hold = _hit(_DEFER,s)
    refusal = _hit(r"不[赞同宜认可]|不应|反对|不同意|我保留|别把|不支持|不代表|不能[把据]|不能等同|不等于|不建议",s)
    suggestion = _hit(_PROPOSE,s)
    risk = _unwarranted(s)
    fact = [k for k,f in FACTS.items() if f.topic==topic and
            (_norm(f.text).rstrip("。") in s or _hit(_CORRECT.get(k,r"(?!)"),s)) and _match_fact(f,_page_map(ctx))]
    meaningful = bool(related and (validation or hold or refusal or case or _hit(_EFFECT,s) or
                                  suggestion and bound or _hit(_CHECK,s) and fact))
    progress_claim = _hit(r"(?:已(?:经)?完成|已经验证|已经核对过|已经审定|已正式签署|已拿到|已经[取获]得|已获授权|已经获批|已经批准|已办结)",s)
    return dict(clarifying=ctx.get("intent")=="clarify",progress=progress_claim,related=related,validation=validation,action=action,limit=limit,case=case,hold=hold,
                refusal=refusal,suggestion=suggestion,risk=risk,fact=fact,ask=asks,body=body,
                meaningful=meaningful,thin=not meaningful and not fact,fix=_hit(_FIX,s))


def _judge(t: str, topic: str, ctx: J, s: J) -> J:
    pages = _page_map(ctx)
    t = s["body"] or t
    if s["ask"] and not s["body"]:
        return _j("pending","顾问在追问客户的取舍，这一轮先澄清目标，不形成承诺。",_from_text(topic,t,pages))
    mistakes = _mistake(t,pages)
    if mistakes:
        m = FACTS[mistakes[0]]
        return _j("conflict", f"P{m.page} 关于{m.name}的表述与这次陈述不符。{m.text.rstrip('。')}。",
                  _evidence(mistakes,pages),boundary="请先分清方案原文与新建议，暂缓引用有争议的前提。",level="hold")
    resolves = _removed(ctx,topic,t,pages)
    ev = _evidence(s["fact"][:3],pages) or _from_text(topic,t,pages)
    if s["risk"]:
        return _j("proposal","这段表述把尚待验证的结果或权限提前承诺了。",
                  ev, _clip(_piece(t,_DANGER),80), "正式授权和可兑现条件需要另审。", "hold")
    pilot = s["validation"] and s["action"] and _distinct(s["action"],s["limit"]) and bool(ev)
    level = "pilot" if pilot else "verify"
    if resolves:
        return _j("correction","已撤下此前的争议说法，保留原发言轨迹。新的安排仍按现有权限审议。",
                  ev,s["action"],s["limit"],level,resolves)
    if s["fix"] and _hit(_PULL,t):
        return _j("correction","已记录收回意见。撤回本身不能证明替代说法。",
                  ev,s["action"],s["limit"],level)
    if s["ask"] and not (s["meaningful"] or s["fact"]):
        return _j("pending","顾问在追问客户的取舍，这一轮先澄清目标，不形成承诺。",ev)
    if s["progress"] and not s["case"] and not _hit(_CONDITION+"|"+_CHANGE,t) and not s["fact"]:
        return _j("pending","需补实际完成或授权的记录。已列入方案，还不能当成已经发生。",ev)
    if s["clarifying"] and not (s["meaningful"] or s["fact"]):
        return _j("pending","顾问提出了待澄清的条件，先保留意见，尚不形成承诺。",ev)
    if not s["related"] and not s["fact"]:
        return _j("pending","回应尚未说明会改变本项决定的哪一个条件。",[])
    if s["thin"]:
        return _j("pending","尚未听到具体判断。本项依据保留到下一轮。",[])
    if s["case"]:
        reading="案例提供了比较思路。外部项目的成效不能直接作为本项目的收益。"
    elif s["refusal"]:
        reading="对判断依据或实施范围提出了保留，可单独审议替代安排。"
    elif _hit(r"专项|另案|另立|另一个项目|单独立项|交给.+项目",t):
        reading="把超出本期职责的事项交给其他项目处理，交界处另行确认。"
    elif s["hold"]:
        reading="已说明暂不承诺的部分，需独立核实剩余前提。"
    elif s["validation"]:
        reading="给出了可观察的业务验证办法，正式授权仍需另外审议。"
    elif s["fact"]:
        reading="可见页能支持所引要点。结论只限下列依据。"
    else:
        reading="这是对业务后果的判断，仍需核实其适用条件。"
    kind="supported" if s["fact"] and not (s["case"] or s["refusal"] or s["suggestion"]) else "proposal"
    return _j(kind,reading,ev,s["action"],s["limit"],level)


# People are not hard-wired seats.  Their stated interests and position in
# the current decision determine which part of a proposal they react to.
_LENSES = {
    "reuse": r"技术|信息|架构|数字化|数转|科技|CTO|CIO|IT\b|平台|开发|现有通路|系统|复用",
    "finance": r"财务|会计|核算|审计|账务|财会|CFO|月末|月结|现金|入账|税务|成本",
    "people": r"人力资源|人事|组织人才|HR|人资|编制|岗位|员工|用工|薪酬",
    "control": r"风控|内控|合规|法务|纪检|审批|监管|稽核|授权",
    "business": r"子公司|销售|采购|门店|运营|厂长|工厂|业务|生产|属地|制造|返利|商贸",
    "chair": r"总裁|总经理|董事|主席|总经办|CEO|经营|决策|投资"
}
_EARS = {
    "reuse": r"系统|平台|通路|投资|复用|验证|并行|回执|未清|原凭证|正式账|试用|改造|不中断|自动|新增|采购|技术",
    "finance": r"财务|退补|月结|核对|工时|办结|现金|关账|归属|支付|返利|调账|应付|主备|授权|凭证|试排|独立|复核|借调|不移交|对照",
    "people": r"岗位|编制|员工|人手|借调|人力|退补|工时|支援|替补|复核|高峰|试排|绩效|备岗|不减员",
    "control": r"授权|范围|责任|边界|另行|签约|复议|保留|分开|待批|例外|停止|合规|交账|不[动碰改]|审批",
    "business": r"工厂|生产|争议|返利|属地|原单位|实物|采购|销售|供应商|客户|签收|核价|验收|企业|业务方|按时",
    "chair": r"整体|开支|集团|两边|合计|过渡|投入|成本|承担|比较|收益|扩大|再议|再定|再谈|不[扩增减签交动]|暂停|试[核行排]|先[看验试比做]|仍由|保持|继续"
}
_ALIASES = {"scope":"首批范围","system":"平台与投入","staffing":"定编与分工","value":"收益口径","mandate":"授权与扩围"}


def _lens(p: J) -> str:
    def n(lens):
        pat = _LENSES[lens]
        def count(field):
            return min(3,len(set(re.findall(pat,p.get(field,""),re.I))))
        return 8*bool(count("title")) + 2*count("concerns") + count("interests") + count("background")
    best = max(_LENSES,key=n)
    return best if n(best) else "chair"


def _echo(p: J, text: str) -> tuple[str,str]:
    """Identify the part of a contribution that matches the actual profile.

    Free-text overlap is only a listening cue. Never used as evidence that
    a fact is correct, that a role has authority or that consent was given.
    """
    neutral={"需要","我们","建议","考虑","核实","如何","情况","还是","能否","先做",
             "希望","是否","目前","可以","会有","没有","现有","影响","风险","工作","如果",
             "承诺","公司","集团","要求","应该","之后","一个","一起","效果","什么"}
    def pairs(x):
        return set(re.findall(r"(?=([一-龥]{2}))",x)) - neutral
    interest=pairs(p.get("interests", ""))
    concern=pairs(p.get("concerns",""))
    best=("", "")
    value=0
    for part in _clauses(text):
        term=pairs(part)
        score=(len(term&concern)*2+len(term&interest))
        if score>value:
            value=score
            best=(part, "顾虑" if term&concern else "预期")
    return best if value>=2 else ("","")


def _initial(ctx: J) -> list[J]:
    if ctx["turns"]:
        return [dict(s,issue="unassessed") for s in ctx["turns"][-1]["result"]["positions"]]
    return [{"id":p["id"],"support":_support(p),"issue":"unassessed","reason":_clip(p.get("concerns") or p["title"],80)}
            for p in ctx["board"]["people"]]


def _update(ctx: J, j: J, s: J, positions: list[J]) -> list[J]:
    t = s.get("body") or ctx["answer"].strip()
    a = ctx["prompt"]
    k = a["topic"]
    last = _by_id(positions)
    def comparable(msg):
        return re.sub(r"[，,。！？!?；;…]+","",_norm(_substance(msg) or msg))
    duplicate = any(r["prompt"]["topic"]==k and comparable(r["answer"])==comparable(t)
                    for r in ctx["turns"])
    if duplicate:
        return positions
    result=[]
    for p in ctx["board"]["people"]:
        pid = p["id"]
        relation = _power(p,k)
        owner = pid == a["speaker"]
        focused = k in p["focus"]
        gate = relation in ("consent","approve")
        echo,source=_echo(p,t)
        heard = owner or gate or ((focused or echo and _weight(p,k)>1) and relation != "inform")
        before = _support(last[pid])
        lens = _lens(p)
        match = echo or _piece(t,_EARS[lens])
        bounded = j["level"]=="pilot"
        correction = j["kind"]=="correction"
        reason = last[pid]["reason"]
        after=before
        signal="unchanged"
        if j["kind"]=="conflict":
            # One disputed fact is a reason to pause the motion. It is
            # not a reason to simulate everyone changing their mind.
            if owner or (focused and match and relation=="consent"):
                after = max(-2,before-1)
                reason = _clip(j["reading"],75)
        elif j["level"]=="hold":
            if owner or (gate and match):
                after = max(-2,before-1)
                reason = "承诺跨过了本次会议能决定的范围。"
        elif correction and j["resolves"]:
            restore=before
            affected=False
            for idx in j["resolves"]:
                event=ctx["turns"][idx-1]
                prior=(_by_id(ctx["turns"][idx-2]["result"]["positions"]).get(pid,p) if idx>1 else p)
                loss=max(0,_support(prior)-_support(_by_id(event["result"]["positions"])[pid]))
                restore=min(max(restore,_support(prior)),restore+loss)
                if loss or event["prompt"]["speaker"]==pid:
                    affected=True
            # Restore a loss only to the extent that this disputed
            # statement caused it. Withdrawal alone is not persuasion.
            if affected:
                after = max(before, restore)
                if bounded and match:
                    after=min(2,after+1)
                reason = "此前的说法已明确更正，原有疑点撤下。"
        elif j["kind"]=="pending" and (s["progress"] or s["hold"] or _hit(r"尚不清楚|还不确定|需要确认|无法判断|暂时无法|待核实|没有依据|没有把握|暂无依据|保留意见|我收回|待确认|暂时不回答|暂时不承诺|先搁置|稍后|留待|再谈|另行讨论|能先谈|补充说明",t)):
            if owner:
                reason = "保留尚未核实的前提，等待后续依据。"
        elif (s["ask"] or s["clarifying"]) and j["kind"]=="pending":
            if owner:
                reason = "先澄清顾问提出的取舍，保留现有判断。"
        elif heard and (match or owner or gate and bounded):
            if bounded and (match or owner or relation=="approve"):
                step = 2 if match and (gate or owner) and before <0 else 1
                # A reversible, concrete test can win a critic over. Support
                # is confined to that test and is not approval to implement.
                after = min(2,before+step)
                if source:
                    reason = f"“{_clip(echo,36)}”回应了我的{source}，先看验证结果。"
                else:
                    reason = "愿意讨论限定验证，依据是“"+_clip(match or j["action"],42)+"”。"
            elif s["case"] and s["related"] and (s["meaningful"] and _hit(_EFFECT+"|借鉴|可比|不能照搬|这边",t)):
                after = max(before,min(1,before+1))
                reason = "这个案例解释了风险，成效还需要本地样本。"
            elif (s["meaningful"] and (s["refusal"] or s["hold"]) and (owner or match)):
                after = max(before,min(1,before+1))
                reason = "听清了保留条件，愿意继续核实“"+_clip(match or j["boundary"] or t,32)+"”。"
            elif (s["validation"] or s["fact"] or s["meaningful"] and _hit(_EFFECT,t)) and (match or owner):
                after = max(before,min(1,before+1))
                reason = "“"+_clip(match or j["action"] or t,32)+"”回应了部分顾虑，尚待验证。"
            elif owner and (s["thin"] or _hit(_HYPE,t)):
                signal="unanswered"
                after = max(-2,before-1)
                reason = "方向还不足以取舍。我仍想确认“"+_clip(p["concerns"],46).rstrip("？?")+"”。"
        result.append({"id":pid,"support":after,"reason":reason,"signal":signal})
    return result


def _assess_item(ctx: J, positions: list[J], j: J, s: J) -> list[J]:
    """A sponsor can hold back this request. A critic can back only the test.

    No item endorsement from a positive mood, a new quote, or a title alone.
    A formal specialist whose concern is not addressed remains a real gate.
    """
    topic=ctx["prompt"]["topic"]
    speaker=ctx["prompt"]["speaker"]
    people=_by_id(ctx["board"]["people"])
    previous=_by_id(_initial(ctx))
    text=s.get("body") or ctx.get("answer","")
    terms="。".join([text,j["action"],j["boundary"]])
    bounded=(j["level"]=="pilot" and j["action"] and _distinct(j["action"],j["boundary"])
             and s.get("validation") and j["evidence"])
    rows=[]
    for x in positions:
        pid=x["id"];person=people[pid]
        role=_power(person,topic)
        gate=role in ("approve","consent")
        echo=_echo(person,terms)[0]
        lens=_lens(person)
        # Generic meeting language is not an answer to a specialist's
        # concern. Look for their domain in the protected business test.
        broad={"验证","采购","授权","范围","责任","边界","比较","平台","系统","集团","投资","新增","试用","正式账","试排"}
        cues=set(re.findall(_EARS[lens],terms))
        hears=bool(cues-broad or len(cues)>=2 and echo)
        if lens=="finance" and _hit("正式账|记账权|账务|核算",terms):
            hears=True
        concerned=gate or speaker==pid or topic in person["focus"] or bool(echo)
        issue="open"
        reason=x["reason"]
        support=x["support"]
        if role=="inform" or not concerned:
            issue="outside"
        elif j["kind"]=="conflict" or j["level"]=="hold":
            if gate or hears or pid==speaker:
                issue="reserved"
                reason=_clip(j["reading"],80)
        elif bounded:
            # An executive can entertain a limited test on operational and
            # cost boundaries. A specialist must hear their own remit.
            addressed=hears or (role=="approve" and lens=="chair")
            if addressed:
                issue="ready"
                if x["support"]<=0:
                    reason="整体意见仍保留，但可以先做“"+_clip(j["action"],38)+"”。"
            elif previous[pid]["support"]<0:
                issue="reserved"
                reason="这次验证还没有回应“"+_clip(person["concerns"],46).rstrip("？?")+"”。"
            elif gate:
                reason="这项建议还需说明“"+_clip(person["concerns"],46).rstrip("？?")+"”。"
            if gate and not addressed:
                support=min(support,previous[pid]["support"])
        if j.get("resolves"):
            # A carried-over explanation must not treat a retracted statement
            # as the reason for a current stance.
            affected=[ctx["turns"][n-1]for n in j["resolves"]if 0<n<=len(ctx["turns"])]
            stale=any(reason in (t["result"]["judgment"]["reading"],
                      _by_id(t["result"]["positions"])[pid]["reason"])for t in affected)
            if stale or reason==previous[pid]["reason"]:
                if issue=="ready":
                    reason="之前的说法已撤回。愿意只按“"+_clip(j["boundary"],45)+"”的边界继续验证。"
                elif issue=="outside":
                    reason="已记下这次更正，本席没有新增意见。"
                else:
                    reason="原说法已经撤回。仍需核对“"+_clip(person["concerns"],46).rstrip("？?")+"”。"
        rows.append({**x,"support":support,"issue":issue,"reason":reason})
    return rows


def _affinity(board: J, old: str, new: str, support: int, prior: int) -> tuple[float,str]:
    if not old or old==new:
        return 0,""
    for edge in board.get("relations",[]):
        u = edge.get("from",edge.get("from_"))
        v = edge.get("to")
        if {u,v}!={old,new}:
            continue
        kind = edge.get("type","")
        # This changes who is heard, never how someone votes.
        weight = {"制衡":3.1 if prior*support<=0 else 1.1,
                  "协同":1.8, "汇报":2.2 if old==u else .9,
                  "依赖":2.9 if old==u else 1.3}.get(kind,.3)
        return weight,kind
    return 0,""


def _requested(ctx: J) -> str:
    # Honor a genuine question directed at a configured participant. This
    # requests their view, and never changes that person's formal powers.
    text=ctx.get("answer","")
    if not text or not _ask(text):
        return ""
    for p in ctx["board"]["people"]:
        aliases=[p["name"],p["title"]]
        for short,pattern in (("CFO","财务官|财务总监"),("CTO","技术官|技术总监"),("CEO","总裁|首席执行官")):
            if _hit(pattern,p["title"]):
                aliases.append(short)
        for a in aliases:
            if len(a)>=2 and _hit(r"(?:请教|想听|问问|请问|想请|请).{0,6}"+re.escape(a)+r"|"+re.escape(a)+r"[，, ]?(?:您|你|怎么|更|能否|是否|希望)",text):
                return p["id"]
    return ""


def _speaker(ctx: J, positions: list[J], topic: str, mode: str) -> tuple[J,str]:
    board = ctx["board"]
    scores = _by_id(positions)
    last = (ctx.get("prompt") or {}).get("speaker") or ""
    heard = Counter(t["prompt"]["speaker"] for t in ctx["turns"] if t["prompt"]["topic"]==topic)
    current = ctx.get("prompt") or {}
    if last and current.get("topic")==topic:
        heard[last]+=1
    prev = _support(scores.get(last,{}))
    requested = _requested(ctx) if mode=="counter" else ""
    available = [p for p in board["people"] if _power(p,topic)!="inform"] or board["people"]
    if requested:
        available=[_by_id(board["people"])[requested]]
    def rank(p):
        pid = p["id"]
        support = _support(scores[pid])
        power = _power(p,topic)
        weight = _weight(p,topic)
        focused = int(topic in p["focus"])
        link,_ = _affinity(board,last,pid,support,prev)
        # A critical specialist who owns the outstanding condition should
        # take precedence over a friendly sponsor with a loud voice.
        role = {"approve":2.6,"consent":2.3,"advise":.3,"inform":-3}.get(power,0)
        s = weight*1.8 + role + focused*2.8 + (1.3 if board["highest"]==pid and power=="approve" else 0)
        s += max(-support,0)*2.2 + (0.75 if support==2 else 0)
        # Reduced confidence prioritises verification, never grants a vote.
        if mode not in ("counter","close") and (focused or power=="consent") and any(
                turn["prompt"]["topic"]==topic for turn in ctx["turns"]):
            s += max(-scores[pid].get("trust",0),0)*1.8
        s += link - min(2,heard[pid])*1.8
        if mode in ("outstanding","conflict"):
            s += 3 if pid==last else 0
        elif mode=="counter":
            s += 8 if pid==last else 0
        elif mode=="check":
            issue=_readiness(scores[pid])
            s += 3.5 if power=="consent" and issue<=0 else 0
            if pid==last:
                s-=2.5
        elif mode=="close":
            s += 4.8 if power=="approve" else 0
        if last and current.get("topic")!=topic and pid==last:
            s-=2
        if last and pid!=last and _hit(_EARS[_lens(p)],ctx.get("answer","")):
            s+=.7
        if last and pid!=last and _echo(p,ctx.get("answer",""))[0]:
            s+=1.6
        return s
    who=max(available,key=rank)
    pid=who["id"]
    power=_power(who,topic)
    rel={"approve":"有本项批准权","consent":"需要给出专业意见","advise":"可就本项提出建议","inform":"本项仅知悉"}[power]
    _,link=_affinity(board,last,pid,_support(scores[pid]),prev)
    reason=("顾问直接征询，"+rel) if requested else rel
    if _support(scores[pid])<0:
        reason+="，仍有保留"
    if link:
        prev_person=_by_id(board["people"]).get(last)
        if prev_person:
            reason+=f"。与{_label(prev_person)}有{_clip(link,10)}关系"
    role_focus=_clip(who.get("concerns",""),30).rstrip("？?")
    if role_focus:
        reason+="。关注“"+role_focus+"”"
    return who,reason+"。"


def _history(ctx: J, topic: str) -> list[J]:
    return [t for t in ctx["turns"] if t["prompt"]["topic"]==topic]


def _route(ctx: J, pos: list[J], j: J | None, s: J, dec: J) -> tuple[str,str,str]:
    topics = ctx["topics"]
    ids = [topic["id"] for topic in topics if topic["id"] in ctx.get("discussion",[]) or not ctx.get("discussion")]
    aim=ctx.get("goal","")
    exclusive=re.search(r"(?:今天|本次|这次|本场|会议)?(?:只|仅|就)(?:谈|讨论|审议|研究|看)([^，。？?！!；;]{2,24})",aim)
    if exclusive and ctx.get("synthetic") is True:
        matches=[k for k in ids if _hit(SUBJECT[k],exclusive[1])]
        if len(matches)==1:ids=matches
    if ctx.get("manual"):
        return ctx["manual"],"open","顾问手动切换议题。"
    if not j:
        goal = ctx.get("goal","")
        # Explicit priority in the meeting goal takes precedence. Absent
        # that, preserve the agenda order chosen by the facilitator.
        if ctx.get("synthetic") is True:
            first = re.split(r"[,，。；、与和及]",goal)[0]
            if _hit("先|今天|确认|审议|讨论|重点|决定|是否|优先|核实",first):
                found = [k for k in ids if _hit(SUBJECT[k],first)]
                if len(found)==1:
                    return found[0],"open","会谈目标优先。"
        return ids[0],"open","按会议议程开场。"
    topic = ctx["prompt"]["topic"]
    answer = ctx["answer"]
    previous = _history(ctx,topic)
    n = len(previous)+1
    for item in topics:
        k=item["id"]
        if k==topic or k not in ids:
            continue
        if item["title"] and _hit(r"(?:转到|接着谈|我想先谈|改谈|换到|接下来谈|下一个议题是|再聊|我们先谈).{0,5}"+re.escape(item["title"]),answer):
            return k,"open","承接顾问提出的转向。"
    # A consultant can address a brief aside before answering the next
    # scheduled question. Keep the pending floor intact, unless this reply
    # itself changes the agenda, asks a question, or disputes a premise.
    if (ctx.get("respondingTo") and ctx["turns"] and not s.get("ask")
            and j["kind"]!="conflict" and j["level"]!="hold"
            and not _hit("搁置|下一个|下一项|先放下|改谈|转到|再聊|换个议题",answer)):
        queued=ctx["turns"][-1]["result"]["next"]
        if queued["topic"]!=topic or (not j["resolves"] and dec["code"]!="local"):
            return queued["topic"],"resume","接住补充后，回到刚才尚未展开的问题。"
    if dec.get("label")=="旧陈述待核" and n<3 and not _requested(ctx):
        return topic,"outstanding","只复核尚未撤回的陈述。"
    if j["kind"]=="conflict" and not previous:
        return topic,"conflict","先让有疑问的一方核实原文。"
    if s.get("ask") and (n<3 or _requested(ctx)):
        requested = _requested(ctx)
        if requested and ctx.get("synthetic") is True:
            person=_by_id(ctx["board"]["people"])[requested]
            focused=[k for k in person["focus"] if k in ids and _hit(SUBJECT[k],answer)]
            if len(focused)==1 and topic not in focused:
                return focused[0],"counter","按顾问的追问，请相关席位回应。"
        return topic,"counter","回应顾问的反问。"
    skip = _hit("搁置|下一个|下一项|先放下|留待下次|先放一放|换个议题|先到这里|往下谈|先放在一边|会上不定|留给下次",answer)
    # An annotation is not an answer and must not overturn an earlier
    # judgment. It can signal a preference to park this discussion.
    if any(n["at"]==len(ctx["turns"]) and n["p"] in ctx["prompt"]["refs"] and "搁置" in n["intent"]
           for n in ctx.get("notes",[])):
        skip=True
    move = (skip or dec["code"] in ("local","advance") or
            n>=3 or n>=2 and (j["level"]=="pilot" or j["kind"] in ("pending","correction")
                              or previous[-1]["result"]["judgment"]["kind"]==j["kind"]))
    if not move:
        return topic,"conflict" if j["kind"]=="conflict" else "check","围绕刚才的条件继续核实。"
    rest=[k for k in ids if not _history(ctx,k) and k!=topic]
    if not rest:
        # Keep meeting open for a voluntary recap. There is no pass/fail gate.
        stalled=[key for key in ids if key!=topic and _history(ctx,key) and
                 _history(ctx,key)[-1]["result"].get("decision",{}).get("code") in ("hold","verify")]
        return (stalled or [topic])[0],"close","本次拟讨论的事项都已涉及。可以带着明确的边界结束会谈。"
    scores=_by_id(pos)
    def priority(k):
        score=(len(ids)-ids.index(k))*.55
        for p in ctx["board"]["people"]:
            if k not in p["focus"] or _power(p,k)=="inform":
                continue
            prior = _support(scores[p["id"]])
            score += max(-prior,0)*_weight(p,k)*.52
        if ctx.get("synthetic") is True and _hit(SUBJECT[k],answer):
            score+=1.5
        if k=="mandate" and len(rest)>1:
            score-=2
        return score
    target=max(rest,key=priority)
    reason = ("应顾问要求暂存本项。" if skip else
              "仅验证范围获得支持。" if dec["code"]=="local" else
              "本项需上提，先听取其他意见。" if dec["code"]=="escalate" else "保留未决条件，继续审议。")
    return target,"open",reason


# Short fragments of a single fictional board discussion.  A lens contributes
# the choice at stake.  The response act chooses whether to probe it, defer, or
# move on.  These are intentionally *not* used for uploaded material.
@dataclass(frozen=True)
class Motion:
    premise: str
    ask: str
    critical: str
    sponsor: str
    test: str
    consequence: str
    concern: str
    close: str


MOTIONS={
    "scope":Motion(
        "海川的采购和验收已经接上了，望岚的返利还得逐户确认。",
        "为什么这次值得先把海川的标准应付交给南京试？",
        "海川碰到争议还得回工厂。这样一试，怎么判断集中以后真能少走一道弯路？",
        "我愿意先让海川试。望岚核完样本，什么结果会让你调整这个先后？",
        "望岚也上了费控。你更看重上线基础，还是返利能否独立判断？",
        "要是海川的月结反而晚了，哪部分业务还值得留在试点里？",
        "试点顺序取决于哪项业务判断可以真正交出去。费控上线和采购应付能否移交要分开看。",
        "试核、核样本和正式接账是三件事。哪一件可以写成今天的共识？"),
    "system":Motion(
        "原来的入账通路还在，平台这边还列了120万元的估算。",
        "这笔增量投资到底替我们解决哪件原来办不到的事？",
        "如果现有系统就能把各家的未清项合到一起，我们为什么还要花这笔钱？",
        "我支持把月末的差异看全。除了这件事，哪些投入其实可以往后放？",
        "要是先不买，哪一类业务会因为现有通路的缺口交不过去？",
        "同样一批业务，旧通路做到什么程度，你会建议把新增投资拿掉？",
        "先讲原有通路还缺什么，再区分可复用的能力、未批的投资和正式记账权。",
        "复用能力可以先核实。这120万元里，目前还有什么非花不可？"),
    "staffing":Motion(
        "南京按6人试排，月末还要靠两边一起收尾。",
        "把人集中到南京以后，原单位最不能空掉的能力是什么？",
        "假如平时六个人够，月底却得把骨干借回来，我凭什么按六个人定编？",
        "先试排我赞成。如果碰上主岗缺席，哪类工作宁可先不交？",
        "南京能跟踪未清项，最后调不调账还在属地。两边怎样分，才不会各做一遍？",
        "一个月结下来，什么迹象会让你把这六个人的安排改掉？",
        "人手只是测算。关心高峰复核、备岗能否独立接手，以及属地还要做多少。",
        "怎样的月结结果才足以让我们从试排谈到正式编制？"),
    "value":Motion(
        "人效提升30%是远期测算，第一年还没有承诺。",
        "要是南京办得快了，属地却多花时间退补，集团这笔账该怎么算？",
        "如果工资支出一点没少，怎么向管理层解释这次投入仍然值得？",
        "我愿意把释放出来的时间用在经营分析上。我们凭什么认定时间真的腾出来了？",
        "假如月末还得向原单位借人，集团算下来还省不省工夫？",
        "如果工时省下来了，运维和过渡成本却上涨，什么情况值得继续？",
        "分清全公司工时、人效和实际现金支出。测算的时间口径也会改变投资判断。",
        "哪些改善可以先写进试点纪要，哪些还不能进年度预算？"),
    "mandate":Motion(
        "今天审议的是试点验证范围，正式移交和签约都要另报。",
        "试点一旦顺利，管理层最容易把哪件尚未获批的事当成已经同意？",
        "要是月结验证通过，正式授权却还没到，业务放在哪一边才稳妥？",
        "我愿意把验证往前推。我们把哪项成果带回来，才有资格讨论扩围？",
        "假如现在就把试点写进纪要，怎么写才不会让两家公司误以为可以交账？",
        "就算试点效果不错，采购签约为什么还得单独谈？",
        "先划清本次会议能形成的意见。试点、正式移交和合同审批各有边界。",
        "今天可以带走哪一项建议，哪一项仍得另行取得授权？"),
}
_ANGLE={
    ("scope","reuse"):"望岚已经有费控，为什么只核样本？现有能力在哪一段不够用？",
    ("scope","finance"):"海川的争议付款留在工厂。南京接了标准应付，到月底能替工厂省掉哪一段核对？",
    ("scope","business"):"我们把标准采购交出去，最耗人的争议却留下了。工厂为什么还愿意配合试？",
    ("system","finance"):"原来的凭证还在。南京介入以后，月底到底少了哪项重复核对？",
    ("system","control"):"入账状态查不清就暂停。为了守住这条线，我们能承受多长的业务延迟？",
    ("staffing","finance"):"关账和申报还在属地。只把未清项跟踪移到南京，为什么能让两边都少返工？",
    ("staffing","people"):"如果六个人里只有一个人能复核，我该把这算作人手充足，还是岗位还没配齐？",
    ("staffing","business"):"原单位还得关账和申报。人先调到南京，月底的缺口靠什么补？",
    ("value","finance"):"假设中心人效好看了，可工资并没少付。年度净收益里你打算认哪一笔？",
    ("value","reuse"):"人效改善多少才足以抵过后面每年多付的运维费用？",
    ("value","people"):"属地员工临时顶班，真正投入的工时我们算全了吗？",
    ("mandate","reuse"):"如果今天只定核验范围，平台采购暂缓，试点会卡在哪件事上？",
    ("mandate","control"):"试点验证通过到正式批复之间，哪些职责还是原单位的？"
}
_SPEAKER_HINT={
    "reuse":"关注能否复用，尤其担心动了正式业务却没消除重复投入。",
    "finance":"重点是算清两边的实际投入和月末结果。",
    "chair":"关切公司整体得失和可拍板的边界。",
    "control":"关注未获授权时仍不能动的责任。",
    "people":"关注高峰负荷和人员交接后的缺口。",
    "business":"关注交出去以后原单位究竟少做了什么。"
}


def _usable(ctx,topic):
    pages=_page_map(ctx)
    refs=next(t["refs"] for t in ctx["topics"] if t["id"]==topic)
    kinds={p["p"]:p.get("kind","text") for p in ctx["pages"]}
    return (ctx.get("synthetic") is True and topic in DEFAULTS and
            all(kinds.get(r)=="text" for r in refs) and
            all(_match_fact(FACTS[k],pages) and FACTS[k].page in refs for k in DEFAULTS[topic]))


# In document-navigation mode the user provides the agenda and the pages.
# These inquiry directions never license assertions about a company. The
# quote is visible and the question is conditional on that quote alone.
_DIRECTIONS=(
    (r"另[行报议]|提请|[权授]限|授权|审议|签约|[审报]批|决议",
     "这条界线再收紧一点，会耽误哪件事？为什么你建议定在这里？",
     "什么前提还没落实，就不宜把这句话写成决定？"),
    (r"估算|测算|投入|收益|投资|预算|节省|节约|效率|人效|成本|支出|回本|[0-9](?:[%％]|[万亿]元)",
     "这笔账里，哪条假设一变，你就会改建议？",
     "站在公司整体看，哪些投入和代价还没有算进去？"),
    (r"试[行点]|先[做试行]|首[批期]|样本|例外|暂不|分批|扩[围大]|纳入|暂缓|范围",
     "为什么先选这一块？换一批业务，结论还站得住吗？",
     "什么结果会让你把范围再收回来？"),
    (r"保留|职责|岗位|编制|移交|交接|[归交]给|[由交].{0,12}[承担负决保]|分工|属地|集中|归口",
     "为什么把分工划在这里？把决定权再往前移一步，会带来什么风险？",
     "哪项判断最依赖一线经验，换个团队接手会付出什么代价？"),
    (r"系统|平台|新建|改造|复用|切换|信息化|数字化",
     "沿用现有安排，哪件事最难做到？值得为它现在就改吗？",
     "如果先调整分工，哪部分投入还能再等一等？"),
    (r"现状|问题|痛点|不一致|原因|延迟|退回|差异|滞后|损失|反复|争议",
     "这个现象为什么值得优先处理？你们怎么判断真正的原因？",
     "还有什么解释也说得通？它会怎样改变建议？"))
_FOCUS_ASK={
    "people":"从人员安排看，哪项能力最难补上？为什么？",
    "finance":"从公司整本账看，哪项判断最影响我们今天的取舍？",
    "control":"我想把能同意的界线说清楚。到哪一步就得停下来再看？",
    "reuse":"如果尽量沿用现有能力，这项建议会怎么变？",
    "business":"这对一线最直接的影响是什么？换一种做法能不能少些负担？",
    "chair":"为什么把这件事放到现在讨论？哪种情况下你会建议缓一缓？"
}


def _pairs(value):
    compact=re.sub(r"[^a-z0-9\u3400-\u9fff]","",_norm(value))
    return {compact[i:i+2] for i in range(len(compact)-1)}


def _guidance(row,ctx,hist,who):
    # Repeated running titles, page counters and legend fragments are poor
    # evidence. A locator without reliable text is better than a false quote.
    pages=_page_map(ctx)
    refs=row["refs"]
    meta={p["p"]:p for p in ctx["pages"]}
    def parts(page):
        return [v.strip() for v in re.split(r"[。·\n；｜|•]",page) if v.strip()]
    count=Counter()
    for page in pages.values():
        count.update(set(parts(page)))
    def informative(v):
        if len(re.findall(r"[a-zA-Z\u3400-\u9fff]",v))<4:
            return False
        if _hit(r"^(?:目\s*录|附录|仅供|版权所有|机密|尊敬的|谢谢|第.{1,5}页|演示材料|虚构案例|示例方案|合成案例|使用说明|暂无|待补充|尚无资料|注[：:]|page\b|confidential)",v):
            return False
        return True
    agenda=_pairs(row["title"])
    concern=_pairs(who.get("concerns",""))
    goal=_pairs(ctx.get("goal",""))
    recent=hist[-1]["refs"] if hist else []
    def relevance(candidate):
        p,v=candidate
        terms=_pairs(v)
        overlap=min(3,len(agenda & terms))*2+min(2,len(concern & terms))+min(1,len(goal & terms))
        substance=_hit(r"由|先|仍|须|另[报行]|不得|不宜|仅|需|[应拟将可暂若]|为[0-9]|[，：:]|[0-9].{0,2}[%％万亿月人]",v)
        heading=(_norm(v)==_norm(meta[p].get("title","")) and not substance)
        repeated=count[v]>=max(2,len(pages)//2)
        seen=any(_clip(v,46) in h["text"] for h in hist)
        return (not repeated,not heading,substance and len(v)>=8,not seen,p not in recent,overlap,min(len(v),36))
    candidates=[(p,v) for p in refs for v in parts(pages[p]) if informative(v)]
    hint="仅做页文引导。请区分材料原话和拟议的决定，未核实的条件可保留。"
    if not candidates:
        p=refs[len(hist)%len(refs)]
        return f"P{p} 的可读文字不足。请结合原页说说，希望今天定下什么？",[p],hint,[]
    p,v=max(candidates,key=relevance)
    if meta[p].get("kind")=="ocr":
        hint="文字由图像识别，请先核对原页。"+hint
    piece=_clip(v,46)
    lens=_lens(who)
    directions=[(rule,a,b) for rule,a,b in _DIRECTIONS if _hit(rule,piece)]
    def weight(direction):
        rule=direction[0]
        return len(set(re.findall(rule,piece)))+3*int(_hit(rule,row["title"]))+int(_hit(rule,who.get("concerns","")))
    options=max(directions,key=weight)[1:] if directions else ()
    asks=(*options,_FOCUS_ASK[lens],"你希望我们今天定到哪一步？哪部分仍需核实？")
    previous=[h["prompt"]["text"] for h in ctx["turns"]]
    previous.append((ctx.get("prompt") or {}).get("text",""))
    question=next((a for a in asks if not any(a in old for old in previous)),asks[len(hist)%len(asks)])
    quote=[{"p":p,"quote":v[:90]}]
    if hist and piece in hist[-1]["text"]:
        return "我再多问一句。"+question,[p],hint,quote
    return f"P{p} 提到“{piece}”。{question}",[p],hint,quote


def _attention(text: str, p: J, topic: str) -> str:
    # Use only a literal, complete clause in acknowledgments. An imprecise
    # excerpt creates more friction than simply leaving out a quotation.
    candidates=[s for s in _clauses(text) if 5<=len(s)<=18 and
                not _hit(_CASE+"|"+_CONDITION+"|"+_CHANGE+"|"+_HYPE+"|"+_FIX,s)]
    if not candidates:
        return ""
    cue,_=_echo(p,text)
    for part in candidates:
        if part==cue or _hit(_EARS[_lens(p)],part) and _hit(_LIMIT,part):
            return part
    return ""


def _premises(topic,text,pages):
    # The same fixture can support different stakeholder angles. Pick clauses
    # that carry this specific question, including status alongside a number.
    if topic=="scope":
        both="望岚" in text and "海川" in text
        first="sequence" if both else "sample" if "望岚" in text else "pilot"
        keys=[first]
        if _hit("工厂|争议|采购|验收|标准应付",text):
            keys.append("factory")
        if _hit("返利|望岚|费控",text):
            keys.append("rebate")
        if len(keys)==1:
            keys.append("month")
    elif topic=="system":
        first="receipt" if _hit("回执|入账状态",text) else "path" if _hit("通路",text) else "record"
        keys=[first]
        if _hit("120万|投资额|暂估",text):
            keys+=["estimate","cost"]
        keys.append("reuse")
    elif topic=="staffing":
        keys=["six"]
        if _hit("复核|主岗|备岗|缺席",text):
            keys.append("backup")
        if _hit("借|支援",text):
            keys.append("help")
        keys.append("adjust" if _hit("差异|调账|未清项",text) else "local")
    elif topic=="value":
        keys=["ratio","year"] if _hit("30%|首年|承诺",text) else ["hours"]
        keys.append("net" if _hit("净收益|运维|成本",text) else "cash")
    else:
        keys=["limit","separate"]
    evidence=_evidence(keys,pages)
    # Merge only contiguous fragments visible on the page. Do not join
    # unrelated passages with an invented connective.
    merged=[]
    for item in evidence:
        if merged and merged[-1]["p"]==item["p"]:
            page=pages[item["p"]]
            left=page.find(merged[-1]["quote"])
            right=page.find(item["quote"])
            if left>=0 and right>left and right+len(item["quote"])-left<=90:
                merged[-1]={"p":item["p"],"quote":page[left:right+len(item["quote"])]}
                continue
        merged.append(item)
    return merged


def _question(ctx,topic,mode,who,positions,j,s,reason):
    row=next(t for t in ctx["topics"] if t["id"]==topic)
    hist=_history(ctx,topic)
    status=_by_id(positions)[who["id"]]["support"]
    lens=_lens(who)
    refs=row["refs"]
    current=ctx.get("prompt") or {}
    at=ctx.get("answer","")
    if not _usable(ctx,topic):
        past=[x["prompt"] for x in hist]+([current] if current.get("topic")==topic and at else [])
        text,refs,hint,basis=_guidance(row,ctx,past,who)
    else:
        motion=MOTIONS[topic]
        hint=_SPEAKER_HINT[lens]+motion.concern
        if mode=="outstanding":
            outstanding=_open_errors(ctx,topic,j)
            prior=ctx["turns"][outstanding[0]-1]["result"]["judgment"]
            refs=[e["p"] for e in prior["evidence"]] or refs
            text=f"我们先把前面那句话说清楚。第{refs[0]}页和你刚才的说法有出入，纪要里该按哪个口径？"
            hint="可以直接更正原先的陈述，不必撤回后来提出的替代方案。"
        elif mode=="conflict" and j and j.get("evidence"):
            e=j["evidence"][0]
            refs=list(dict.fromkeys(q["p"]for q in j["evidence"]))
            claim=_clip(e["quote"],48)
            text=f"我看到第{e['p']}页写的是“{claim}”。你依据的是后来的决定，还是在提一个新安排？"
            hint="客户在区分原页事实和另有依据的新安排。可以明确撤回、修正或说明材料之外的依据。"
        elif mode=="counter":
            text={"scope":"我更担心试过之后，工厂还得把整笔业务重审一遍。要验证这一点，你会选海川哪类单子？",
                  "system":"我的底线是别为现有能力再付一次钱。你愿意先让原系统跑一个月结看看吗？",
                  "staffing":"我想先保住月底的独立复核。要是备岗还没准备好，先交哪部分合适？",
                  "value":"我想先看集团总投入。你会用什么来区分工时腾出来和现金真省下来？",
                  "mandate":"我希望先把能验证的范围定下来。你建议哪些权利仍留在属地？"}[topic]
            if _requested(ctx) and _ANGLE.get((topic,lens)):
                focus={"finance":"我先看财务这边的结果。","reuse":"得先把复用的可能性说清。",
                       "people":"我更在意峰值时能不能接住。","business":"我关心原单位的负担。",
                       "control":"我担心授权跟不上移交。"}[lens]
                text=focus+_ANGLE[(topic,lens)]
        elif mode=="close":
            text=motion.close
        elif mode=="open":
            base=_ANGLE.get((topic,lens))
            if status<0:
                tail=motion.critical
            elif status>0:
                tail=motion.sponsor
            else:
                tail=base or motion.ask
            prefix=motion.premise if not hist and (not base or status!=0) else ""
            text=prefix+tail
        else:
            if s.get("case"):
                text="这个经验我听明白了。放到我们这里，哪一条前提如果不成立，就不能照搬？"
            elif s.get("refusal"):
                text={"scope":"我愿意换个角度排先后。按你的标准，海川和望岚会有哪一家改变顺序？",
                      "system":"先不投也可以。哪种经营后果出现了，我们才该把这笔投资拿回来谈？",
                      "staffing":"可以先不定编。现在把哪一项能力补上，你才愿意让岗位开始交接？",
                      "value":"既然不把测算当承诺，今年我们可以用什么来判断这件事值不值得做？",
                      "mandate":"把正式授权留到下一次。现在还有哪项准备不会让业务误以为可以交账？"}[topic]
            elif s.get("validation"):
                text=motion.consequence
            elif s.get("thin"):
                text=motion.test
            elif j and j.get("level")=="hold":
                text="这句话我暂时不敢写进纪要。缩到什么范围，出了偏差我们还能按原安排运转？"
            elif s.get("hold") or s.get("fix"):
                text=motion.close
            else:
                text=_ANGLE.get((topic,lens),motion.test)
        seen={e["prompt"]["text"]for e in hist}|{current.get("text")}
        # If a required specialist is holding the agenda open, address that
        # person's actual meeting brief first. Use it only as a question,
        # never turn the briefing into a source of facts about the deck.
        pending=_by_id(positions)[who["id"]].get("issue") in ("reserved","open")
        role_question=who.get("concerns","").strip()
        linked=_pairs(role_question) & _pairs(" ".join(_page_map(ctx).get(n,"") for n in refs))
        linked-={"是否","如果","之后","怎么","需要","我们","什么","一定","能否","可以","如何","不能","应该","还是","还要","只有","仍要","才能","不是","已经","通过","原来","会不","没有","现有"}
        uses_brief=(mode=="check" and j and j["level"]=="pilot" and pending and linked
                    and _power(who,topic) in ("approve","consent")
                    and 8<=len(role_question)<=65 and re.search(r"[?？]$",role_question)
                    and not re.search(r"[0-9%％]|[？?].+[？?]|第.页|[。.!！]",role_question)
                    and not any(role_question in t for t in seen if t))
        if uses_brief:
            text=role_question
            hint="这项提案需要本席的意见。先分清已提出的验证和仍未回答的专业边界。"
            reason="限定提案尚未覆盖本席的专业顾虑，先听取这一方的意见。"
        if text in seen:
            text=next((q for q in (motion.consequence,motion.test,motion.close,motion.ask,motion.critical,
                                    motion.sponsor) if q not in seen),
                      "这项准备还有保留。你希望把哪句话写进这次纪要？")
        if mode=="check" and not uses_brief and j["level"]!="hold" and s.get("meaningful"):
            detail=_attention(at,who,topic)
            if detail and detail not in text and len(text)+len(detail)<54:
                text=f"“{detail}”，这点我听到了。"+text
        if mode=="outstanding":
            basis=prior["evidence"][:3]
        elif mode=="conflict" and j and j.get("evidence"):
            basis=j["evidence"][:3]
        else:
            basis=_premises(topic,text,_page_map(ctx))
        refs=list(dict.fromkeys(e["p"] for e in basis)) or refs
    return {"speaker":who["id"],"topic":topic,"text":text,"refs":refs,
            "hint":hint,"reason":reason,"basis":basis}


def _reaction(ctx,positions,j,s,dec,q):
    a=ctx["prompt"]; origin=a["speaker"]
    k=a["topic"]
    if not _usable(ctx,k):
        return []
    if q["topic"]==k and q["speaker"]==origin:
        return []
    if dec.get("label")=="旧陈述待核":
        msg="新的建议可以单列，原先那项还需要确认。"
    elif j["kind"]=="conflict":
        msg="这项前提先留着，不据此做决定。"
    elif j["kind"]=="correction":
        msg="我按你刚才澄清的说法往下看。"
    elif dec["code"]=="local":
        msg={"scope":"可以先看一个月结，正式交账另外谈。",
             "system":"同意只做对照。先不碰正式账，也不把投入写成已批。",
             "staffing":"同意先试排，暂时不定编。",
             "value":"这笔账可以先算，先别写成已经省下来的钱。",
             "mandate":"验证这一步可以往前走，正式授权另议。"}[k]
    elif dec["code"]=="escalate":
        msg="这件事我们只能提建议。报上去时，把还不能承诺的部分一起带上。"
    elif s["case"]:
        msg="我会借鉴做法，成效还要看我们自己的业务。"
    elif s["ask"] and q["speaker"]!=origin:
        target=_by_id(ctx["board"]["people"])[q["speaker"]]
        msg=f"请{_label(target)}也谈谈。"

    elif s["hold"] or s["clarifying"] and j["kind"]=="pending":
        msg="暂时不承诺的部分，我先单列。"
    elif j["level"]=="hold":
        msg="这句保证超出了今天能确定的范围。"
    elif s["thin"]:
        msg="方向我听到了，取舍还不够清楚。"
    elif q["topic"]!=k:
        msg="这部分还有条件没定，先记下来。"
    elif s["validation"]:
        msg="这个验证办法值得讨论，先把边界说清。"
    else:
        msg="这个区别我听明白了。"
    # Avoid attributing assent to an adviser with actual reservations.
    if dec["code"]=="local" and _readiness(_by_id(positions)[origin])<=0:
        msg="我还想看看这轮验证的结果。"
    replies=[{"id":origin,"text":msg}]
    if ctx.get("respondingTo") or dec["code"]!="local" or q["topic"]==k or (ctx.get("turns") and len(ctx["turns"][-1]["result"]["reactions"])>1):
        return replies
    # A second, short aside is reserved for a connected decision owner
    # clarifying the limits of a pilot. There is no random interruption.
    seats=ctx["board"]["people"]
    sentiment=_by_id(positions)
    for peer in seats:
        pid=peer["id"]
        if pid in (origin,q["speaker"]) or _power(peer,k) not in ("approve","consent"):
            continue
        stance=_support(sentiment[pid])
        if _readiness(sentiment[pid])<=0 or _weight(peer,k)<2:
            continue
        link,_=_affinity(ctx["board"],origin,pid,stance,_support(sentiment[origin]))
        if not link:
            continue
        extra={"scope":"到时把两地工时一起带回来。",
               "system":"长期运维费也别漏了。",
               "staffing":"月底谁能独立复核，也得看。",
               "value":"工资照付的部分可别算成省下来的钱。",
               "mandate":"采购的事还是单独审。"}[k]
        if not (k=="mandate" and "授权" in msg):
            replies.append({"id":pid,"text":extra})
        break
    return replies


def _open_errors(ctx: J, topic: str, current: J) -> list[int]:
    unresolved=set()
    for i,turn in enumerate(ctx["turns"],1):
        prior=turn["result"]["judgment"]
        unresolved.difference_update(prior.get("resolves",[]))
        if prior["kind"]=="conflict" and turn["prompt"]["topic"]==topic:
            unresolved.add(i)
    return sorted(unresolved.difference(current.get("resolves",[])))


def simulate(ctx: J) -> J:
    """A stateless offline turn. The preceding judgments live in ctx['turns']."""
    text=ctx.get("answer","").strip()
    pos=_initial(ctx)
    sig={}
    judgment=None
    reactions=[]
    decision={}
    if text:
        k=ctx["prompt"]["topic"]
        if _usable(ctx,k):
            sig=_signals(text,k,ctx)
            judgment=_judge(text,k,ctx,sig)
            pos=_update(ctx,judgment,sig,pos)
        else:
            action,limit=_proposal_parts(text)
            judgment=_j("pending","仅记录顾问意见及引用页，演示模式无法核验这份材料的业务判断。",
                        [],action,limit)
            sig={"ask":_ask(text)}
        pos=_assess_item(ctx,pos,judgment,sig)
        from .presence import annotate
        annotate(ctx,pos,judgment,False)
        decision=decide(ctx["board"],k,pos,judgment)
        if judgment["kind"]!="conflict" and _open_errors(ctx,k,judgment):
            decision={"label":"旧陈述待核","code":"hold"}
        summary=decision["label"]+" · "+_clip(judgment["reading"],88)+"。"
    else:
        summary="已切换讨论事项，原有立场保留。" if ctx.get("manual") else "先听客户的考虑。当前尚未作出决定。"
    topic,mode,cause=_route(ctx,pos,judgment,sig,decision)
    if mode=="resume":
        pending=ctx["turns"][-1]["result"]["next"]
        prompt={**pending,"reason":cause}
    else:
        from .planning import plan
        prompt=plan(ctx,pos,topic,mode)
        if prompt is None:
            who,why=_speaker(ctx,pos,topic,mode)
            prompt=_question(ctx,topic,mode,who,pos,judgment,sig,cause+why)
        else:
            topic=prompt['topic']
            mode='planned'
    if mode=="close" and judgment:
        prompt["phase"]="wrap"
        if topic==k:
            action=_clip(judgment.get("action",""),43)
            if decision["code"]=="local" and action:
                prompt["text"]="那就先把“"+action+"”记作验证建议。正式实施的事，等验证结果回来再议。"
            elif decision["code"]=="escalate":
                prompt["text"]="今天先形成建议，带上还没谈拢的条件一起往上报。"
            elif decision["code"]=="hold":
                prompt["text"]="这处依据还没对上，先留在纪要里待核。我们可以另约时间确认。"
            else:
                prompt["text"]="这次先谈到这里。还要核实的条件单列出来，下一次再定。"
            prompt["hint"]="可以离场复盘，也可以补充纪要或另提议题。"
    if text:
        reactions=_reaction(ctx,pos,judgment,sig,decision,prompt)
    return {"next":prompt,"judgment":judgment,"reactions":reactions,"positions":pos,"summary":summary}
