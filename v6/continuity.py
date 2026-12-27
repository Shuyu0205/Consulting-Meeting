"""Public floor state for planning conversations.

The source for a correction or qualification is always the speaker's own
turn. No inferred subject, quote match or page number is a decision. Nothing
from a private seat memo is carried into another participant's context.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Exchange:
    number: int
    office: str | None
    intervention: str
    cited: tuple[int, ...]
    consultant: str


def _exchange(n, floor, answer):
    if not floor or floor.get("basisMethod") == "record":
        return Exchange(n, None, "", (), answer)
    return Exchange(n, floor["speaker"], floor["text"], tuple(floor["refs"]), answer)


@dataclass(frozen=True)
class Thread:
    prior: tuple[Exchange, ...]
    now: Exchange
    visible: int | None
    manual: str | None
    goal: str

    @classmethod
    def read(cls, ctx):
        prior = tuple(_exchange(i, row["prompt"], row["answer"])
                      for i, row in enumerate(ctx["turns"], 1))
        now = _exchange(len(prior) + 1, ctx.get("prompt"), ctx.get("answer", ""))
        return cls(prior, now, ctx.get("activePage"), ctx.get("manual"), ctx["goal"])

    def pointers(self):
        """Point into the existing public history. Do not duplicate a long transcript."""
        return {
            "currentTurn": self.now.number,
            "lastAnswerTurn": self.prior[-1].number if self.prior else None,
            "priorInterventionPages": list(self.now.cited),
            "pageInView": self.visible,
            "requestedTopic": self.manual,
        }


THREAD = """
floorState 给出时序和原页位置。发言前分清：
一、prompt 是刚才在席者的话。history 中最后的顾问发言可能已被本次 answer 局部收回。按先后还原代词对应的具体单位、主体、时期和比较对象。
二、用最新原话核对提议、排除项、附带条件和仍然保留的旧主张。与 pages 所述原案分开。翻页、同页列举和议题分类都不足以认定换题。
三、站在本席立场，判断这一改变对同一个管理选择的影响。thought 概括当前对象、主张及限定，reason 说明本席仍需判断什么。若同意或反对，发言应听得出针对哪一层；不能把否定范围弄反或把反馈变成批准。
四、顾问主动转换对象可以直接接话。若由本席另起议题，先在发言中交代上一项暂留或结束的理由，再说明为何现在接着谈这一项。不为轮换而换题。"""


def passages(pages, thread, proposal, limit=2):
    """Supply candidate rows with provenance. Never select an agenda item by overlap.

    Keep the original wording within each line. Search beyond the page in
    view if a named subject occurs elsewhere. Headings and repeated footers
    get little weight. Neither the chosen slide nor a mention is proof.
    """
    from collections import Counter
    import math
    import re

    def grams(text):
        return {s[i:i+k] for s in re.findall(r'[\w]+', text.casefold())
                for k in (2, 3, 4) for i in range(len(s)-k+1)}

    corpus = {p["p"]: p["text"] for p in pages if p["kind"] == "text" and p["text"]}
    frequency = Counter(g for text in corpus.values() for g in grams(text))
    latest = grams(thread.now.consultant)
    current = grams(proposal)
    last = grams(thread.prior[-1].consultant) if thread.prior else set()
    weights = {g: math.log((len(corpus)+1)/n) * (len(g)-1)
               * ((g in latest) + (g in current) + .25*(g in last))
               for g,n in frequency.items() if g in latest or g in current or g in last}
    rows = {}
    for p, text in corpus.items():
        lines = []
        for row in re.split(r' · |\n', text):
            row = row.strip()
            while len(row) > 120:
                stop = max(row.rfind(mark, 45, 115) for mark in '。；， ')
                cut = stop+1 if stop >= 0 else 110
                lines.append(row[:cut])
                row = row[cut:]
            if len(row) >= 4:
                lines.append(row)
        for i, line in enumerate(lines):
            mass = sum(weights.get(g, 0) for g in grams(line))
            rows[(p,i)] = (line, mass / max(1, len(line)/25)**.5)

    if not rows:
        return []
    def rank(k):
        return rows[k][1] * (2 if k[0] == thread.visible else 1)

    # A neighbouring row might belong to a different unit. Give the floor
    # only lines with their own evidence for the current proposal. Quoting
    # two lines from one page does not establish a relationship either.
    order = sorted(rows, key=rank, reverse=True)
    first = order[0]
    relevant = [k for k in order if k[0] == first[0] and rank(k)>0]
    if not relevant:
        relevant = [k for k in order if k[0] == thread.visible]
    chosen = []
    for k in relevant:
        if len(chosen) >= limit:
            break
        line = rows[k][0]
        if not any(r['quote'] == line for r in chosen):
            chosen.append(dict(p=k[0], quote=line))
    return chosen


# A local host may supply a reader and an independent, single-seat speaker.
# No provider selection, server address, credential, or fallback lives here.
PARSE = """你在整理会中发言。只还原最新提议，用旧话解开代词。把单位或岗位与各自的主张配对。局部纠正只覆盖改动的那部分，不能丢掉仍保留的限制。分清拟做、明确不做和暂不承诺。每项简明。概括最新主张中尚需领导判断的具体取舍，再选最有直接职责的专业主管与议题。"""
RESPOND = """你在听公司顶层规划汇报。请直接和顾问说话，围绕他刚改变的具体主张，讲明自己赞同或质疑的理由，或追问影响这项判断的一个问题。点明对应单位和事项。保留他的条件，不扩大、不反转。文件是原建议，不能当成既有决定。若你另起议题，先交代前一项为何结束或保留。仅收意见，不作决策。用第一人称自然发言，约60字，只输出现场发言，不介绍身份。"""


def respond(thread, people, positions, topics, pages, infer):
    """Propose speech only, for a registered offline feedback session.

    infer(seat, instruction, input, fields) is host-owned. A schema requests
    structured reading. With fields=None the chosen office speaks freely.
    Prior questions remain in the reading step, not as examples to imitate.
    """
    from .briefing import lens, LENSES

    available = {t["title"]: t["id"] for t in topics}
    voters = [p for p in people if any(p["powers"][t] != "inform" for t in available.values())]
    seats = {p["title"]: p for p in voters}
    if len(seats) != len(voters):
        seats = {p["title"] + " " + p["id"]: p for p in voters}
    if not seats or not available or len(available) != len(topics):
        raise ValueError("No unambiguous seat or topic")
    history = "\n".join(f'顾问第{x.number}次：{x.consultant}' for x in thread.prior[-2:])
    current = f'顾问最新原话：{thread.now.consultant}'
    offices = "；".join(k + " " + p["interests"] for k, p in seats.items())
    data = (f'会议定位：{thread.goal}\n参会职责：{offices}\n旧话：{history}\n'
            f'刚才的发言：{thread.now.intervention}\n{current}')
    reading = infer(None, PARSE, data, {
        "当前业务对象": None, "最新提议": None, "限定或排除": None,
        "需要权衡的事": None, "接话": list(seats), "议题": list(available),
    })
    seat = seats[reading["接话"]]
    topic = available[reading["议题"]]
    if seat["powers"][topic] == "inform":
        raise ValueError("Office may not intervene on this topic")

    # The interpretation is a hypothesis about the public utterance. The
    # seat can dissent. Include the exact prior and present words separately.
    scope = "，".join(reading[k] for k in ("当前业务对象", "最新提议", "限定或排除"))
    choice = reading["需要权衡的事"]
    links = passages(pages, thread, scope)
    if not links:
        raise ValueError("No visible source")
    excerpt = "\n".join(r["quote"] for r in links)
    stance = next(p["support"] for p in positions if p["id"] == seat["id"])
    last = thread.prior[-1].consultant if thread.prior else ""
    context = (f'你是{seat["title"]}。{seat["boundary"]} {LENSES[lens(seat)]}\n'
               f'项目支持倾向（-2至2）：{stance}。\n原稿摘录：{excerpt}\n'
               f'顾问上一次发言：{last}\n讨论对象和限定的初读：{scope}\n'
               f'需要独立判断：{choice}\n请以原话为准。{current}')
    text = infer(seat["id"], RESPOND, context, None).strip()
    if not text:
        raise ValueError("No intervention")
    return dict(speaker=seat["id"], topic=topic, text=text, basis=links,
                refs=list(dict.fromkeys(row["p"] for row in links)),
                reason=choice, hint=choice, phase="discussion")
