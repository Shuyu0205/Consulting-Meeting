"""Advisory planning sessions. No provider, fixture, UI or persistence policy here.

The host supplies an explicitly authorised callable (phase, office, envelope).
An agenda coordinator owns no personal view. Only a seat can originate a
statement. Only a checked, selected statement can enter the public history.
"""
from copy import deepcopy
from typing import Literal

from experiments.floor_pair import Replay, Record, Span, envelope, verified
from .schema import TopicKey


class Update(Record):
    key: str
    impact: Literal["same", "material", "withdrawn", "answered", "conflict"]
    status: Literal["open", "resolved", "reserved", "todo"]
    quote: str
    why: str


class Move(Record):
    subject: str
    claim: str
    limits: str
    choice: str
    event: Literal["proposal", "revision", "correction", "new_fact", "reply", "reservation"]
    lead: str
    why: str
    updates: list[Update]


class View(Record):
    topic: TopicKey
    subject: str
    condition: str
    prior: str
    issue: Literal["ready", "open", "reserved"]
    direction: Literal["raise", "keep", "lower"]
    trust: Literal["gain", "same", "loss"]
    answerQuote: str
    changeReason: str
    links: list[Span]
    act: Literal["ask", "comment", "close", "listen"]
    loss: str
    question: str


class Unit(Record):
    text: str
    basis: Literal["page", "consultant", "history", "conditional", "advice", "unsupported"]
    source: int
    quote: str
    entailed: bool


class Check(Record):
    units: list[Unit]
    scope: Literal["faithful", "disclosed_option", "expanded"]
    seat: str
    source: bool
    current: bool
    authority: bool
    stateBasis: bool
    kind: Literal["new", "changed", "essential", "repeat", "feedback", "close", "invalid"]
    matches: str
    omission: str
    why: str


class Review(Record):
    checks: list[Check]
    validUpdates: list[str]
    ranking: list[str]
    selection: str


PLAN = """只做顶层规划会的议题记录与分流，不代替任何领导判断。分开原文、顾问最新主张及限制、撤回部分、仍保留的主张和顾问请领导判断的取舍。基于当下需要的专业判断指定一位 lead，why 给具体理由。
按待回答的管理条件识别此前每一事项，不按用字、页码或发言人。updates 只列真正受影响的旧 key，quote 逐字摘本轮连续短语。新证据或改口改变原顾虑的判断基础用 material，收回越界承诺用 withdrawn，答复实质补足条件用 answered，矛盾用 conflict。仅背景相同不触发复议。区分已答 resolved、已明确保留 reserved、留作修订 todo、仍待当场回应 open。未提到的保留原状。私下意见不当作已经说过。每个解释限一句。"""

VOICE = """你是 self 对应的一位负责管理的领导，现场听顶层规划专项汇报。只收修订意见，不能作决定、授权、宣布执行或替他席表态。按本人职责给出独立判断，不追求轮换。
先核实 pages 和顾问最新原话，分开提议、原案、既成事实及待证前提。关注当前具体选择带来的管理后果，顾问改口后只追尚有实质影响的部分。回看 history 和已提条件，同一个期待答案换个假设仍可能是同一问题。原有风险已提出而无新判断，就确认保留、修订要求或结束意见，不把旧问题包装成改稿要求。不要追问已撤回的承诺。若新的关键条件会改变选择且尚未回答，直接追到这个缺口，不能用泛泛建议提前收场。
question 是唯一现场发言。以自然口吻讲一个有依据的判断或问一个问题，约六十字。ask 用于确需现场回答，comment 给反馈仍有讨论空间；意见已足时 close 明确本席认可或保留的边界及修订落点，允许带待办结束；没有观点则 listen 并留空。loss 用一句说明若不说会漏掉什么具体管理判断。subject 和 condition 概括对象及决定取舍的条件，prior 填对应旧事项编号或空。links 逐字摘一至三条支持事实前提的原页连续短语，标页序。answerQuote 逐字摘本轮顾问的连续关键原话。
issue 是对当前这一项的看法。direction 只衡量整体规划支持，trust 只衡量对顾问判断的信任。实质新依据、过度承诺或纠正才有理由改变。changeReason 简述变化或不变的理由。"""

CHECK = """你是独立核验员，无权生成台词、代表领导或替他们评分。核对每项候选的发言、立场与所引材料。以完整原页、顾问原话、已公开历史为准，不采信未经验证的解读。source 逐项检查引文实质支持当前命题、对象、时间、范围、数量和因果，不能因字面可定位就通过。current 要求准确跟随最新主张与限定，纠偏后不能把撤回部分当现行承诺。authority 仅能反馈，不得批准或替他席表态。stateBasis 核实其独立态度变化是否有新依据。validUpdates 只收逐字有据且语义正确的旧事项更新。
逐一比较所求答案和管理后果。即使换了说法、动因、说话人或要求写进文稿，同一担忧再问仍是 repeat，不能列入 ranking。matches 填对应旧编号或空。全新关键问题用 new，新证据令旧选择出现不同后果用 changed，前轮未答且本轮明确揭示阻碍判断的缺口用 essential。omission 必须指出不发言漏掉什么、改变哪项取舍。没有真正问题时可用 feedback 确认具体修订意见、close 结束本席反馈；确认旧事项留待修改不等于追问。已无新增风险时优先具体收口。空话、无依据、越权或静默用 invalid。只将通过的席位按遗漏后果的重要性排序，不能按顺序、词汇差异或地位选择。selection 说清首选比备选多解决什么，不得编写新发言。每项一句。
分别核对每段完整发言。units 的 text 按顺序逐字覆盖原话（包括问句的前提），不得略过可能出错的半句。先把事实部分与意见、条件假设切开。每项只能认一个出处：page 以 source 指页序，consultant 用 0，history 用已发生的轮序，quote 是相应连续原话。纯假设 conditional、纯建议 advice 均用 0 及空引文，无据用 unsupported。只有命题本身有依据才填 entailed 真。提问里预设已经成立的事实也必须有依据，不能归为意见或假设。scope 表示适用范围忠实、明确另提且确有未解取舍、或无据扩大。收口不得引入未讨论的新要求，不能把适用甲的条件顺带用在乙。"""


def quote_ok(text, quote):
    return bool(quote.strip()) and quote in text


def packet(instruction, data, schema):
    return envelope(instruction, deepcopy(data), schema.model_json_schema())


def check_map(items, keys):
    out = {row["seat"]: row for row in items}
    if set(out) != set(keys) or len(out) != len(items):
        raise ValueError("Review must cover each seat once")
    return out


def premises(view, check, answer, pages, history):
    """Check coverage and provenance separately from the judge's semantic decision."""
    if check["scope"] == "expanded" or (view["act"] == "close" and check["scope"] != "faithful"):
        return "scope"
    units = check["units"]
    if not units or "".join(u["text"] for u in units) != view["question"]:
        return "coverage"
    cited = {x["p"] for x in view["links"]}
    for unit in units:
        kind, n, quote = unit["basis"], unit["source"], unit["quote"]
        if not unit["text"].strip() or not unit["entailed"] or kind == "unsupported":
            return "unsupported-premise"
        if kind == "page" and n in cited and 1 <= n <= len(pages):
            text = pages[n-1]["text"]
        elif kind == "consultant" and n == 0:
            text = answer
        elif kind == "history" and 1 <= n <= len(history):
            entry = history[n-1]
            if not any(quote_ok(t, quote) for t in (entry["text"], entry["answer"])):
                return "history"
            continue
        elif kind in ("conditional", "advice") and n == 0 and not quote:
            continue
        else:
            return "provenance"
        if not quote_ok(text, quote):
            return "unit-quote"
    return ""


def select(view, check, ledger, answer, pages, dependencies=(), history=()):
    """Mechanical evidence checks and an independent semantic veto both apply."""
    links = view["links"]
    if (not 1 <= len(links) <= 3 or any(not 1 <= x["p"] <= len(pages) for x in links)
            or not verified(links, pages)):
        return "unlocated"
    if not quote_ok(answer, view["answerQuote"]):
        return "unsupported-answer"
    for field in ("source", "current", "authority"):
        if not check[field]:
            return field
    kind = check["kind"]
    if kind in ("invalid", "repeat"):
        return kind
    if not view["question"].strip() or view["act"] == "listen":
        return "silent"
    if not check["why"].strip() or not view["condition"].strip() or not view["subject"].strip():
        return "missing-basis"
    defect = premises(view, check, answer, pages, history)
    if defect:
        return defect
    asks = view["act"] == "ask"
    if asks != (kind in ("new", "changed", "essential")):
        return "speech-act"
    if (view["act"] == "close") != (kind == "close"):
        return "closure"
    prior = check["matches"]
    if prior and prior not in ledger:
        return "unknown-reference"
    if asks:
        if not check["omission"].strip() or not view["loss"].strip():
            return "no-increment"
        if kind == "new" and prior and ledger[prior]["public"]:
            return "already-raised"
        if kind in ("changed", "essential") and not prior:
            return "missing-predecessor"
        if kind in ("changed", "essential") and ledger[prior]["status"] != "open" and prior not in dependencies:
            return "already-handled"
    return ""


class Hybrid(Replay):
    """One session in one isolated host. Reject partial updates on failure."""

    view_type = View
    review_type = Review

    def speech_filter(self, view, check):
        return ""

    def __init__(self, setup):
        super().__init__(setup)
        self.ledger = {}
        self.log = []

    async def read_all(self, infer):
        async def read_one(k):
            return await infer("read", k, self.reading(k))
        values = await self.forum().parallel(read_one, self.offices)
        self.initialize(values)
        if not all(x["verified"] for x in self.ctx["memory"].values()):
            raise ValueError("Unverified pre-reading")
        return values

    def start_move(self, turn):
        self.begin(turn, False)
        del self.public["final"]
        self.public["ledger"] = self.entries()
        self.profiles = {p.id: dict(title=p.title, interests=p.interests, rights="advise")
                         for p in self.setup.board.people}
        q = packet(PLAN, dict(**self.public, responsibilities=self.profiles,
                              unspoken=self.entries(hidden=True)), Move)
        q["schema"]["properties"]["lead"]["enum"] = list(self.offices)
        if self.ledger:
            q["schema"]["$defs"]["Update"]["properties"]["key"]["enum"] = list(self.ledger)
        return q

    def entries(self, hidden=False):
        return [{k: v[k] for k in ("key", "subject", "condition", "owner", "status", "latest")}
                for v in self.ledger.values() if v["public"] != hidden]

    def identity(self, text):
        # A transport may annotate an ID with its exact registered title.
        text = text.strip()
        if text in self.offices:
            return text
        matched = [k for k, v in self.offices.items() if text in
                   (v, f"{k}（{v}）", f"{k}({v})", f"{v}（{k}）", f"{v}({k})")]
        if len(matched) != 1:
            raise ValueError("Ambiguous office")
        return matched[0]

    def assign(self, move):
        people = self.offices
        lead = move["lead"]
        if lead not in people or not move["why"].strip():
            raise ValueError("No responsible seat")
        triggers = {k: [] for k in people}
        triggers[lead].append(dict(key="", why=move["why"]))
        seen = set()
        for update in move["updates"]:
            key = update["key"]
            if key in seen or key not in self.ledger:
                raise ValueError("Untraceable update")
            seen.add(key)
            if (update["impact"] != "same" and update["why"].strip()
                    and quote_ok(self.ctx["answer"], update["quote"])):
                for k in self.ledger[key]["owners"]:
                    triggers[k].append(dict(key=key, why=update["why"]))
        return triggers

    def personal(self, k, triggers):
        data = self.opinion(k)["data"]
        data["revisit"] = triggers[k]
        data["privateIssues"] = [r for r in self.entries(hidden=True) if r["owner"] == k]
        return packet(VOICE, data, View)

    def inspect(self, move, views):
        q = packet(CHECK, dict(**self.public, move=move, candidates=views, profiles=self.profiles,
                               unspoken=self.entries(hidden=True)), self.review_type)
        # IDs are foreign keys. A free-text rationale in an ID slot silently loses a correction.
        schema = q["schema"]
        schema["$defs"]["Check"]["properties"]["seat"]["enum"] = list(views)
        schema["properties"]["ranking"]["items"]["enum"] = list(views)
        updates = [u["key"] for u in move["updates"]]
        if updates:
            schema["properties"]["validUpdates"]["items"]["enum"] = updates
        keys = [v["key"] for v in q["data"]["ledger"] + q["data"]["unspoken"]]
        if keys:
            schema["$defs"]["Check"]["properties"]["matches"]["enum"] = ["", *keys]
        return q

    def reconcile(self, move, review):
        applied = []
        for u in move["updates"]:
            key = u["key"]
            row = self.ledger[key]
            if (key not in review["validUpdates"] or u["impact"] == "same"
                    or not quote_ok(self.ctx["answer"], u["quote"]) or not u["why"].strip()):
                continue
            row["events"].append(dict(turn=len(self.history) + 1, **u))
            row.update(status=u["status"], latest=u["why"])
            applied.append(key)
        return applied

    def positions(self, forum, views, votes, checks, move, triggers, applied):
        after = []
        for k in self.offices:
            old = forum.previous[k]
            prev = {f: old.get(f, default) for f, default in
                    [("support", 0), ("trust", 0), ("issue", "outside"), ("reason", "")]}
            pos = dict(id=k, **prev, signal="unchanged", assent="not_requested", answerQuote="",
                       trustReason=old.get("trustReason", ""), cue="听取说明")
            v = views.get(k)
            if v:
                # Vetoed claims and unconfirmed effects never earn a state change.
                relevant = k == move["lead"] or any(t["key"] in applied for t in triggers[k])
                basis = (relevant and checks[k]["stateBasis"] and all(checks[k][x] for x in
                         ("source", "current", "authority")) and v["changeReason"].strip()
                         and verified(v["links"], forum.pages)
                         and 1 <= len(v["links"]) <= 3
                         and quote_ok(self.ctx["answer"], v["answerQuote"]))
                if basis:
                    past = self.ctx["memory"][k]
                    seen = past.setdefault("seen", [])
                    fresh = v["answerQuote"] not in seen
                    delta = {"loss": -1, "same": 0, "gain": 1}[v["trust"]] if fresh else 0
                    direction = {"lower": -1, "keep": 0, "raise": 1}[v["direction"]] if fresh else 0
                    # Attitude on this proposal is not a grant and need not move project support.
                    signal = {1: "grounded", 0: "unchanged", -1: "overreach"}[delta]
                    if delta == 0 and direction:
                        signal = "limited"
                    pos.update(issue=v["issue"], reason=v["changeReason"], signal=signal,
                               answerQuote=v["answerQuote"], trustReason=v["changeReason"],
                               trust=max(-2, min(2, prev["trust"] + delta)),
                               support=max(-2, min(2, prev["support"] + direction)),
                               cue={"ready": "认可边界", "reserved": "仍有保留", "open": "等补充"}[v["issue"]])
                    if not fresh:
                        pos["trustReason"] = "同一依据不重复调整"
                    seen.append(v["answerQuote"])
                    past["prior"] = {f: v[f] for f in ("subject", "condition", "issue", "changeReason")}
                elif (relevant and checks[k]["stateBasis"] and checks[k]["authority"]
                      and v["trust"] == "gain" and prev["trust"] < 0 and v["changeReason"].strip()
                      and 1 <= len(v["links"]) <= 3 and verified(v["links"], forum.pages)
                      and quote_ok(self.ctx["answer"], v["answerQuote"])
                      and v["answerQuote"] not in self.ctx["memory"][k].get("seen", [])):
                    # A rejected speech cannot support the proposal. A separately attested
                    # retraction can still repair a loss of trust, at most to neutral.
                    for update in move["updates"]:
                        key = update["key"]
                        if (key in applied and k in self.ledger[key]["owners"]
                                and update["impact"] == "withdrawn"
                                and update["quote"] in v["answerQuote"]):
                            pos.update(trust=prev["trust"] + 1, answerQuote=update["quote"],
                                       signal="limited", cue="核对更正", reason=update["why"],
                                       trustReason="已撤回此前主张，仅修复信任，不改变方案立场。")
                            self.ctx["memory"][k].setdefault("seen", []).append(v["answerQuote"])
                            break
            votes[k] = dict(before=prev, proposed=({f: v[f] for f in ("direction", "trust", "issue")}
                            if v else None), after=deepcopy(pos), assessed=bool(pos["answerQuote"]))
            after.append(pos)
        return after

    def remember_issues(self, views, reasons, checks, chosen, move, dependencies):
        # Keep losing contributions private. No invented statements in the shared minutes.
        for k, v in views.items():
            if reasons[k]:
                continue
            check = checks[k]
            key = check["matches"]
            visible = k == chosen
            prior = self.ledger.get(key)
            kind = check["kind"]
            # A settled predecessor and an unresolved consequence are distinct.
            child = kind == "changed" or (kind == "essential" and key in dependencies)
            if prior and visible and not child:
                if k not in prior["owners"]:
                    prior["owners"].append(k)
                prior["public"] = True
                prior["links"] = deepcopy(v["links"])
                prior["events"].append(dict(turn=len(self.history)+1, speaker=k, basis=v["condition"]))
            if prior and not child and check["kind"] in ("essential", "feedback", "close"):
                if visible and check["kind"] in ("feedback", "close") and prior["status"] == "open":
                    prior["status"] = "reserved" if v["issue"] == "reserved" else "todo"
                continue
            new = "C" + str(len(self.ledger) + 1)
            status = "open" if v["act"] == "ask" else {
                "reserved": "reserved", "ready": "resolved", "open": "todo"}[v["issue"]]
            self.ledger[new] = dict(key=new, subject=v["subject"], condition=v["condition"],
                                    owner=k, owners=[k], turn=len(self.history)+1, public=visible,
                                    limits=move["limits"], status=status, latest=v["condition"],
                                    links=deepcopy(v["links"]), predecessor=key, events=[])

    def commit(self, move, triggers, views, review):
        checks = check_map(review["checks"], views)
        ordered = review["ranking"]
        if not set(ordered) <= set(views) or len(set(ordered)) != len(ordered):
            raise ValueError("Invalid selection record")
        forum = self.forum()
        applied = self.reconcile(move, review)
        dependencies = {u["key"] for u in move["updates"] if u["key"] in applied
                        and u["impact"] in ("material", "conflict")}
        reasons = {k: select(v, checks[k], self.ledger, self.ctx["answer"], forum.pages,
                             dependencies, self.history) or self.speech_filter(v, checks[k])
                   for k, v in views.items()}
        for k in views:
            if k != move["lead"] and not any(t["key"] in applied for t in triggers[k]):
                reasons[k] = "unconfirmed-revisit"
            elif not reasons[k] and k not in ordered:
                reasons[k] = "not-endorsed"
        eligible = [s for s in ordered if not reasons[s]]
        chosen = eligible[0] if eligible and review["selection"].strip() else None
        votes = {}
        state_checks = deepcopy(checks)
        for k, v in views.items():
            if (checks[k]["kind"] == "invalid" or
                    premises(v, checks[k], self.ctx["answer"], forum.pages, self.history)):
                state_checks[k]["source"] = False
        pos = self.positions(forum, views, votes, state_checks, move, triggers, applied)
        self.remember_issues(views, reasons, checks, chosen, move, dependencies)
        if chosen:
            v = views[chosen]
            floor = forum.question(chosen, dict(v, thought=v["condition"], reason=v["loss"]))
            floor.update(basisMethod="seat", phase="wrap" if v["act"] == "close" else "discussion")
        else:
            floor = dict(speaker=None, topic="scope", refs=[], basis=[], text="", reason="",
                         phase="record", basisMethod="record")
        start = self.ctx["prompt"] or dict(speaker=None, text="", refs=[], topic=floor["topic"],
                                            basisMethod="record")
        self.ctx["turns"].append(dict(prompt=start, answer=self.ctx["answer"],
                                      result=dict(positions=pos, next=floor, reactions=[])))
        shared = dict(answer=self.ctx["answer"], speaker=chosen, text=floor["text"], refs=floor["refs"])
        self.history.append(shared)
        self.ctx.update(prompt=floor, answer="")
        row = dict(**shared, floor=floor, positions=pos, triggers=triggers, move=move, votes=votes,
                   ledger=deepcopy(self.ledger), applied=applied, views=views, review=review,
                   exclusions=reasons, eligible=eligible, permission="feedback_only",
                   selection=dict(recommended=ordered[0] if ordered else None, selected=chosen,
                                  vetoes={k: v for k, v in reasons.items() if v},
                                  reason=checks[chosen]["why"] if chosen else ""),
                   untouched=[k for k, causes in triggers.items() if not causes])
        self.log.append(row)
        return deepcopy(row)

    async def advance(self, turn, infer):
        """All model work is outside the committed session until verification."""
        draft = deepcopy(self)
        proposed = await infer("plan", "", draft.start_move(turn))
        move = Move.model_validate(proposed).model_dump()
        move["lead"] = draft.identity(move["lead"])
        # A topic classification at opening cannot be an update to a prior issue.
        ignored = []
        if not draft.ledger and not draft.history and move["updates"] and all(
                item["key"] in draft.topics for item in move["updates"]):
            ignored = move["updates"]
            move["updates"] = []
        triggers = draft.assign(move)

        async def consider(k):
            result = await infer("seat", k, draft.personal(k, triggers))
            return draft.view_type.model_validate(result).model_dump()

        views = await draft.forum().parallel(consider, {k for k, v in triggers.items() if v})
        raw = await infer("check", "", draft.inspect(move, views))
        review = draft.review_type.model_validate(raw).model_dump()
        for check in review["checks"]:
            check["seat"] = draft.identity(check["seat"])
        review["ranking"] = [draft.identity(k) for k in review["ranking"]]
        row = draft.commit(move, triggers, views, review)
        if ignored:
            row["ignoredTopicUpdates"] = ignored
            draft.log[-1]["ignoredTopicUpdates"] = deepcopy(ignored)
        self.__dict__.update(draft.__dict__)
        return row
