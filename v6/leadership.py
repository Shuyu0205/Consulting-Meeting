"""Opt-in independent business-owner deliberation for advisory planning meetings."""
from copy import deepcopy
from typing import Literal

from pydantic import Field

from experiments.floor_pair import Brief, verified
from .hybrid import Hybrid, Check as BaseCheck, Review, View, packet


class Mandate(Brief):
    inclination: str
    sacrifice: str
    reconsider: str


class Perspective(View):
    interest: str
    stance: str
    consequence: str
    intent: Literal["respond", "argue", "explore", "reconsider", "settle", "listen"]
    question: str = Field(alias="speech")


class Check(BaseCheck):
    contribution: Literal["judgment", "exchange", "resolution", "exam", "editing", "empty", "silent"]
    decisionEffect: str
    wholePlan: bool


class Assessment(Review):
    checks: list[Check]


READ = """你是 self 指定的本企业管理者，带着本职责任参加规划沟通会，只提意见。独立通读各页，找出企业目前为什么有这场讨论。concern 写你在经营中最想保护或改变的结果，criterion 写材料给出的约束及其准确适用对象，links 从不同页逐字摘两三条依据。不要把目标当现状，不把一项门槛套在另一项选择上。
形成会前立场。inclination 写站在自己的岗位上目前倾向怎么做，sacrifice 写愿接受的代价或放弃的机会，reconsider 写什么变化会令本人重新考虑。初始支持度针对整体，允许对局部有不同看法。愿望仅属本席，不能虚构内部经历、决定或既定承诺。每项一句短话。"""

AGENDA = """只负责把当前谈话交还给最有理由接话的人。顾问刚才请大家判断什么、改变了哪项选择、哪些限制还在？逐项分清原文、建议、撤回和未证实之处。choice 写对本企业的实际取舍，说明此时是否已经没有分歧。lead 按谁对这一后果最有经营利害选一席，why 说明缘由。不要拟台词、规定问题或推断个人态度。没有新分歧时也可请最相关的一席回应或收束。
updates 按原有管理条件追溯旧 key，仅列受影响事项。新证据或实质改口用 material，撤回用 withdrawn，矛盾用 conflict，实质答复用 answered。quote 逐字摘本轮原话。分别标 open 待回应、resolved 已获回应、reserved 保留、todo 留待会后。原条件已解决不代表新后果已清楚。不要把私下想法当成现场发言。"""

VOICE = """你是 self 所指的企业管理者，用自己的身份参加这场只收反馈的顶层规划会。你对企业结果负有实际责任。会前你已形成自己的倾向，现在顾问刚讲完。先听懂他在请你判断什么。用 interest、stance、consequence 各记一句很短的个人意见，分别写你在意的经营结果、现在你主张怎样处理、这会带来什么取舍。结合 own 里自己原先的立场和顾问的变化，保留、改变或收回看法都可以。不替别人表态。
speech 才是当场说出口的话。像在跟熟悉业务的同事和顾问说话，用一两句日常中文讲一个意思。可以直接回答顾问、指出你不同意的方向、提出自己的经营考虑、改变态度，或认可已有解释到此为止。倾向明确时说出你的主张和一条业务理由。若确实需要对方帮你判断，就谈哪个分歧会改变你想怎么做，听他怎么看。允许没有问号。不要把资料核算、操作步骤、编改报告当成现场任务，也不要每次都设两项让别人选。无需逐段复述前情、报页码、表演身份、制造争论或凑齐话术。
只收意见，无权批准、否决或安排执行。材料目标、本人的设想和顾问解释各有出处。注意哪些条件只适用于某一个选择。已经答清的事情不再索要，旧前提改变后可以谈新的影响。ask 仅在真要听对方回答时用，comment 是有实际内容的意见，close 可带明确保留收束本席，listen 则 speech 留空。loss 简述少了这句话什么经营判断会被遗漏，或为何可以收住。
subject 和 condition 记讨论对象和影响判断的条件，prior 记对应旧编号或空。links 从页内逐字短引一至三条，answerQuote 连续逐字摘本轮顾问原话。issue 只说局部意见，trust 单指对顾问的信任，direction 只在整体方向改变时调整。changeReason 仅记变化依据。"""

AUDIT = """独立核对每个候选。先看实际上会听到的 speech，不让内部解释代替一句话本身。写 decisionEffect 还原这位负责人此刻在为企业争取什么、改变什么或明确结束什么。若只能还原为考顾问、当场报数算账或布置改稿，认定 exam 或 editing。写了自己的判断也要看最终到底求什么；把作业改成陈述句也不合格。数字可以作为真实经营决策的依据。空泛、照读、假分歧选 empty。允许简短的认可、明确的保留或自然结束。确有经营主张选 judgment，必要的经营讨论选 exchange，已有判断得到回应后收束选 resolution。仅这三者可进入 ranking。按实际改变管理选择的价值排序，selection 说明取舍。
source 核对材料真正支持的命题、范围和对象。current 核对顾问当下说法及限制，authority 只允许反馈。units 按顺序逐字切分覆盖整段 speech，不漏标点。逐项核对每个事实含义，含问题暗含的前提，勿把它藏在意见或假设中。page 用 source 页号及该页连续引文，consultant 用 0 和当轮连续原话，history 用轮号及连续原话。纯意见 advice 或显式假设 conditional 用 0 和空引文，无据 unsupported。仅含义成立才标 entailed 真。scope 忠实 faithful，清楚另提的新主张 disclosed_option，无据扩大 expanded。收束不能偷偷加要求。
stateBasis 判断态度变化本身是否有新依据。wholePlan 只有对总体方向的变化有独立证据才为真，局部异议不能推出总体转向。validUpdates 只填有效的旧项编号。
按实际作用核对 act。ask 只有新判断 new、实质变化 changed 或未答的关键条件 essential 才能问。matches 旧编号或空。已答和换词重复用 repeat。comment 的具体意见用 feedback，close 本席收束用 close。其余不合格用 invalid。omission 写如不说遗漏的判断，why 说明核验依据。前项已结但新后果未定时分别判断。每项一句短话，不续写台词。"""


def corroboration(view, check, pages):
    """Only recover exact evidence seen by the seat and the separate verifier.

    The seat's citations remain mandatory and must be valid on their own.
    Duplicate excerpts can be coalesced only if an attested contiguous quote
    contains them. Never infer a citation or silently swap page numbers.
    """
    raw = view["links"]
    if not (1 <= len(raw) <= 3 and verified(raw, pages)):
        return None
    if not all(check[key] for key in ("source", "current", "authority")):
        return None
    if check["scope"] == "expanded":
        return None
    fragments = [x for x in check["units"] if x["basis"] == "page"]
    supplied = [{"p": x["source"], "quote": x["quote"]} for x in fragments]
    if not {s["p"] for s in supplied}.difference(s["p"] for s in raw):
        return None
    if any(not x["entailed"] for x in fragments) or not verified(supplied, pages):
        return None
    # A third page can fit inside the normal budget without dropping evidence.
    candidates = raw + supplied
    items = []
    for s in candidates:
        if s not in items and not any(
            x["p"] == s["p"] and s["quote"] != x["quote"] and
            s["quote"] in x["quote"] for x in candidates
        ):
            items.append(s)
    return items if len(items) <= 3 else None


class Leadership(Hybrid):
    version = "6.10"
    view_type = Perspective
    review_type = Assessment

    def reading(self, k):
        return packet(READ, super().reading(k)["data"], Mandate)

    def initialize(self, briefs):
        normalized = {k: Mandate.model_validate(v).model_dump() for k, v in briefs.items()}
        super().initialize({k: {f: v[f] for f in Brief.model_fields} for k, v in normalized.items()})
        for k, v in normalized.items():
            self.ctx["memory"][k]["brief"] = deepcopy(v)

    def start_move(self, turn):
        q = super().start_move(turn)
        q["instructions"] = AGENDA
        return q

    def personal(self, k, triggers):
        data = super().personal(k, triggers)["data"]
        # Give the seat the affected issues, not an agenda author's proposed opinion.
        data["revisit"] = [t["key"] for t in triggers[k] if t["key"]]
        q = packet(VOICE, data, Perspective)
        schema = q["schema"]
        fields = schema["properties"]
        first = ("interest", "stance", "consequence", "intent", "speech")
        schema["properties"] = {x: fields[x] for x in dict.fromkeys((*first, *fields))}
        schema["required"] = list(schema["properties"])
        return q

    def inspect(self, move, views):
        candidates = {}
        for k, v in views.items():
            item = dict(v)
            item["speech"] = item.pop("question")
            candidates[k] = item
        q = super().inspect(move, candidates)
        q["instructions"] = AUDIT
        return q

    def speech_filter(self, view, check):
        form = check["contribution"]
        if form not in {"judgment", "exchange", "resolution"}:
            return form
        if not check["decisionEffect"].strip() or not view["stance"].strip():
            return "no-business-view"
        return ""

    def positions(self, forum, views, votes, checks, move, triggers, applied):
        proposals = deepcopy(views)
        for k, v in proposals.items():
            if not checks[k]["wholePlan"]:
                v["direction"] = "keep"
        result = super().positions(forum, proposals, votes, checks, move, triggers, applied)
        for k, v in views.items():
            vote = votes[k]
            vote["proposed"]["direction"] = v["direction"]
            vote["localOnly"] = not checks[k]["wholePlan"] and v["direction"] != "keep"
            if vote["assessed"] and checks[k]["source"] and checks[k]["current"] and checks[k]["authority"]:
                self.ctx["memory"][k]["prior"].update(
                    {f: v[f] for f in ("interest", "stance", "consequence")})
        return result


    def commit(self, move, triggers, views, review):
        expanded = deepcopy(views)
        supplements = {}
        for check in review["checks"]:
            k = check["seat"]
            links = corroboration(views[k], check, self.ctx["pages"])
            if links is not None:
                expanded[k]["links"] = links
                supplements[k] = dict(original=views[k]["links"], joint=links)
        result = super().commit(move, triggers, expanded, review)
        if supplements:
            result["evidenceMerge"] = supplements
            self.log[-1]["evidenceMerge"] = deepcopy(supplements)
        return result
