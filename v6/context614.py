"""6.14 meeting context around the unchanged 6.13 advisory engine.

Only a committed utterance is an engine turn. The client never sends a draft,
a speaker's words or a claimed change of position. The room resolves references
to the actual exchange, including a separately answered interruption.
"""
from copy import deepcopy

from .choice613 import publish
from .workroom import BOUND


LANES = {"opening": "顾问开场", "main": "主议题", "aside": "先回应插问"}


def validate_thread(prior, turn):
    """Validate links before creating a job; stale tabs cannot answer old bids."""
    if not prior:
        if turn.lane != "opening" or turn.replyTo or turn.asideSeat or turn.heardAside:
            raise ValueError("请先作开场陈述。")
        return
    last = prior[-1]
    if turn.lane == "opening":
        raise ValueError("本场已开场，请继续发言。")
    available = pending(last)
    if turn.lane == "aside":
        if not (available and turn.replyTo == last["seq"] and turn.asideSeat == available["id"]):
            raise ValueError("这条插问已结束或席位不符，请恢复会谈。")
    else:
        targets = {0, last["seq"]}
        if last["lane"] == "aside":
            targets.add(last["replyTo"])
        if turn.replyTo not in targets:
            raise ValueError("发言对象已变化，请恢复会谈。")
        if turn.asideSeat and not (available and turn.asideSeat == available["id"]):
            raise ValueError("请核对当前插问。")


def pending(row):
    return next((v for v in row["reactions"]
                 if v.get("kind") == "interrupt" and v.get("pending")), None)


def interruption(row):
    """An optional second, already verified question. Never rerank the floor.

    Do not repurpose a 6.13 supplement as a question, override a wrap, repeat
    an unanswered aside, or expose a vetoed bid. The queue itself is not speech.
    """
    speaker = row["speaker"]
    if (not speaker or row["reactions"] or row["floor"]["phase"] != "discussion"
            or row["choice"]["closing"] or row["lane"] == "aside"):
        return None
    first = row["assessments"][speaker]
    for seat in row["eligible"]:
        if seat == speaker or row["exclusions"][seat]:
            continue
        bid, check = row["rawBids"][seat], row["assessments"][seat]
        if (bid["行为"] != "质疑"
                or check["推进"] not in ("新障碍", "未回应的条件", "新事实改变取舍")
                or check["理由"].strip() == first["理由"].strip()
                or bid["发言"].strip() == row["text"].strip()):
            continue
        # A second consequence must independently point to a different
        # statement or part of the response, not just a different job title.
        basis = row["basis"][seat]
        if (bid["回应片段"] == row["rawBids"][speaker]["回应片段"]
                and all(link in row["basis"][speaker] for link in basis)):
            continue
        return dict(id=seat, kind="interrupt", pending=True, text=bid["发言"],
                    refs=list(dict.fromkeys(link["p"] for link in basis)),
                    basis=deepcopy(basis))
    return None


def acknowledge(room, previous, heard):
    """Apply only to the uncommitted worker copy. No re-vote on delivery."""
    item = pending(previous)
    if not item:
        return
    previous["reactions"].remove(item)
    if not heard:
        return
    item["pending"] = False
    previous["reactions"].append(item)
    seat = item["id"]
    original = room.log[-1]
    original["reactions"].append(deepcopy(item))
    room.ctx["turns"][-1]["result"]["reactions"].append(deepcopy(item))
    original["votes"][seat]["spoken"] = True
    if room.private[seat] and room.private[seat][-1]["轮次"] == previous["seq"]:
        room.private[seat][-1]["已公开"] = True
    track = room.tracks[original["choice"]["track"]]
    track["public"].append(dict(已谈=item["text"], 动作="质疑"))
    track["asked"] = True


def remark(room, entry):
    key = entry.get("speaker") or entry.get("id")
    return dict(席位=room.offices[key], 原话=entry["text"], 页=entry["refs"])


def envelope(room, setup, prior, turn):
    """Resolve the respondent and attach only what was said aloud."""
    agenda = dict(会议定位=room.ctx["goal"].split(" · ", 1)[0], 审议目标=setup["goal"], 约束=setup["constraint"], 希望形成=setup["outcome"],
                  会议分钟=setup["totalMinutes"], 开场分钟=setup["openingMinutes"],
                  本次授权=BOUND)
    situation = dict(阶段=LANES[turn.lane], 顾问所看页=turn.page)
    previous = None
    if prior:
        previous = deepcopy(prior[-1])
        acknowledge(room, previous, turn.lane == "aside" or turn.heardAside)
        resuming = previous["lane"] == "aside"
        primary = prior[previous["replyTo"] - 1] if resuming else previous
        if primary["speaker"]:
            situation["主发言"] = remark(room, primary)
            situation["主发言轮次"] = primary["seq"]
        for item in primary["reactions"]:
            situation["插问" if item.get("kind") == "interrupt" else "补充"] = remark(room, item)
        if resuming:
            # A main draft has never reached the server. The separately
            # submitted reply, including any qualification, has.
            situation["已回应插问原话"] = previous["answer"]
            if previous["speaker"]:
                situation["插问后的发言"] = remark(room, previous)
            if previous["resume"]["kind"] == "continue":
                room.ctx["prompt"] = deepcopy(room.log[primary["seq"] - 1]["floor"])
                situation["阶段"] = "回到主发言"
            elif previous["resume"]["kind"] == "reframe":
                situation["阶段"] = "接续主发言人的新意见"
            else:
                situation["阶段"] = "原席已结束该项反馈，顾问继续陈述"
        elif turn.lane == "aside":
            item = next(x for x in previous["reactions"] if x["kind"] == "interrupt")
            room.ctx["prompt"] = dict(speaker=item["id"], topic=primary["topic"],
                                      refs=item["refs"], text=item["text"],
                                      basis=item["basis"], basisMethod="seat", phase="discussion")
    return dict(会议约定=agenda, 发言关系=situation), previous


def enrich(packet, phase, context, turn):
    """No change to instructions, output schema, retrieval or decision policy.

    6.13 already includes the current consultant utterance in planning,
    deliberation and review. Only pre-reading would otherwise miss the
    opening. Subsequent turns rely on the normal per-seat memory and
    qualified revisions, so a superseded opening isn't replayed as current.
    """
    fields = dict(context)
    if phase == "read":
        fields["顾问开场原话"] = turn.answer
    return {**packet, "data": {**deepcopy(fields), **packet["data"]}}


def resume(row, primary):
    """Only the original speaker can publicly revise or finish their own point."""
    seat = row["speaker"]
    if (seat and seat == primary["speaker"] and row["floor"]["basis"]
            and row["choice"]["track"] == primary["decision"]["track"]
            and row["event"]["status"] != "更新对象待核"):
        if row["floor"]["phase"] == "wrap":
            return dict(kind="closed", text=row["text"])
        if row["assessments"][seat]["推进"] in ("新障碍", "新事实改变取舍", "未回应的条件", "取舍意见"):
            return dict(kind="reframe", text=row["text"])
    return dict(kind="continue", text="")


def deliver(room, row, prior, turn):
    """Extend the public record with references; never emit a private bid."""
    received = bool(prior and pending(prior[-1]) and (turn.lane == "aside" or turn.heardAside))
    fields = dict(lane=turn.lane, replyTo=turn.replyTo, asideSeat=turn.asideSeat,
                  heardAside=received)
    if turn.lane == "aside":
        fields["resume"] = resume(row, prior[-1])
    row.update(fields)
    room.log[-1].update(deepcopy(fields))
    result = {**publish(row), **fields}
    for item in result["reactions"]:
        item["kind"] = "supplement"
    nxt = interruption(row)
    if nxt:
        result["reactions"].append(nxt)
    # A qualified, unspoken judgment still updates the seat. Prevent a model
    # copying the queued question into its rationale from revealing it early.
    # Omit only that UI field, without altering the engine's vote or memory.
    before = {p["id"]:p for p in prior[-1]["positions"]} if prior else {}
    for p in result["positions"]:
        same = (nxt and nxt["id"] == p["id"] and
                "".join(nxt["text"].split()) in "".join(p["reason"].split()))
        held = not p["assessed"] and before.get(p["id"],{}).get("heldReason")
        if same or held:
            p.update(reason="", heldReason=True)
    return result
