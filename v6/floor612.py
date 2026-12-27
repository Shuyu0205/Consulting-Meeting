"""A floor allocator with no access to job titles, board influence or support.

There is no model behind this function. All assessments refer to a frozen
intervention. A seat may have a sound private judgment but no new public point.
"""
from dataclasses import dataclass, asdict
from hashlib import sha256
import json

@dataclass(frozen=True)
class Offer:
    seat: str
    speech: str
    issue: str                   # open | reserved | ready | outside
    act: str                     # ask | comment | close | listen
    fit: str                     # direct | related | unknown | off
    effect: str                  # choice | obstacle | condition | close | none
    purchase: str                # what changes if this point is heard
    gate: str = ""               # upstream exclusion is never silently undone
    ownership: str = "unknown"   # responsible | contributor | unknown
    evidence: tuple = ()
    ref: str = ""                # object/alternative this opinion is about
    addition: bool = False       # explicitly verified as complementary
    new_basis: bool = False      # established new application of an old view

def veto(offer, past):
    if offer.gate:
        return offer.gate
    if offer.act == "listen" or not offer.speech.strip():
        return "仅旁听"
    if offer.issue == "outside" or offer.fit == "off":
        return "与本席判断或当前取舍无关"
    if not offer.evidence:
        return "没有可定位依据"
    if offer.effect == "none" or not offer.purchase.strip():
        return "未说明新增的决策价值"
    # A literal replay cannot in itself explain a changed application. A fresh
    # link to the new object must be independently attested. Similarity isn't a veto.
    if offer.speech.strip() in past and not (offer.new_basis and offer.ref):
        return "复述先前公开原话，未核实新的适用对象"
    return ""

def rank(offer):
    # A supported end to THIS choice is just as valuable as a fresh challenge.
    return ({"direct":2,"related":1,"unknown":0}[offer.fit],
            {"choice":2,"obstacle":2,"close":2,"condition":1}[offer.effect],
            int(offer.ownership=="responsible"))

def allocate(offers, past=(), *, ticket="", supplement=False):
    """Exact business ties are disclosed. A per-room blind lot breaks them.
    Offline reports should include *all* winners of an unresolved tie."""
    past = {t.strip() for t in past if t}
    keyed = {c.seat:c for c in offers}
    if not keyed or len(keyed)!=len(offers):
        raise ValueError("missing or duplicate seat")
    exclusions = {k:veto(c,past) for k,c in keyed.items()}
    scores = {k:list(rank(c)) for k,c in keyed.items() if not exclusions[k]}
    def tie(k):
        return sha256(json.dumps([ticket,k],separators=(',',':')).encode()).digest()
    order = sorted(scores,key=lambda k:(scores[k],tie(k)),reverse=True)
    tied = [k for k in order if scores[k]==scores[order[0]]] if order else []
    chosen = keyed[order[0]] if order else None
    extra = None
    if chosen and supplement and chosen.act!="close":
        for k in order[1:]:
            c=keyed[k]
            if (c.addition and c.act=="comment" and c.ref and c.ref!=chosen.ref
                and c.speech.strip()!=chosen.speech.strip() and c.purchase!=chosen.purchase
                and set(c.evidence).difference(chosen.evidence)):
                extra=k
                break
    reason = ("本席选择听取，未新增反馈。" if all(v=="仅旁听" for v in exclusions.values())
              else "暂无可确认意见。保留本轮顾问发言，未形成共识。")
    if chosen:
        reason = chosen.purchase
        if len(tied)>1:
            reason+="（贡献并列，席位盲抽）"
    return dict(selected=chosen.seat if chosen else None,extra=extra,
                reason=reason,eligible=order,tied=tied if len(tied)>1 else [],
                scores=scores,exclusions=exclusions,offers=[asdict(c) for c in offers],
                ticket=ticket)
