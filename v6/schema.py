"""Public data contract. Meeting history belongs to this browser tab, never the web server."""
import re
from typing import Annotated, Literal
from pydantic import BaseModel, Field, ConfigDict, model_validator, StringConstraints

Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)]
Key = Annotated[str, StringConstraints(pattern=r'^[a-zA-Z0-9_-]{1,48}$')]
PageNo = Annotated[int, Field(ge=1,le=180)]
Support = Annotated[int, Field(ge=-2,le=2)]
TopicKey = Literal["scope","system","staffing","value","mandate"]
Power = Literal["approve","consent","advise","inform"]
IDS = ("scope","system","staffing","value","mandate")

class Shape(BaseModel):
    model_config = ConfigDict(extra='ignore',str_strip_whitespace=True,strict=True)

class Model(Shape):
    provider: Literal["demo","openai","compatible"]
    model: str = Field(default='', max_length=100)
    base: str = Field(default='', max_length=260)
    credential: str = Field(default='',max_length=50)

class Person(Shape):
    id:Key
    name:str=Field(min_length=1,max_length=44)
    title:str=Field(min_length=1,max_length=70)
    background:Text=''
    interests:Text=''
    concerns:Text=Field(min_length=1)
    boundary:Text=''
    support:Support
    focus:list[TopicKey]=Field(min_length=1,max_length=5)
    powers:dict[TopicKey,Power]
    influence:dict[TopicKey,Annotated[int,Field(ge=1,le=3)]]

class Relationship(Shape):
    from_:Key=Field(alias='from')
    to:Key
    type:str=Field(max_length=48)
    note:Text=''

class Board(Shape):
    people:list[Person]=Field(min_length=2,max_length=8)
    highest:str=Field(max_length=48)
    relations:list[Relationship]=Field(max_length=56)
    @model_validator(mode='after')
    def sound(self):
        names={p.id for p in self.people}
        if not (len(names)==len(self.people) and not names.intersection({'__proto__','constructor','prototype'})):raise ValueError("invalid meeting structure")
        if not (not self.highest or self.highest in names):raise ValueError("invalid meeting structure")
        for p in self.people:
            if not (set(p.powers)==set(p.influence)==set(IDS)):raise ValueError("invalid meeting structure")
        for link in self.relations:
            if not (link.from_!=link.to and {link.from_,link.to}<=names):raise ValueError("invalid meeting structure")
        return self

class TableSpan(Shape):
    start:int=Field(ge=0,le=9000)
    rows:int=Field(ge=2,le=1500)
    columns:int=Field(ge=2,le=1500)


class Page(Shape):
    tables:list[TableSpan]=Field(default_factory=list,max_length=20)
    p:PageNo
    text:str=Field(max_length=9000)
    title:str=Field(default='',max_length=160)
    kind:Literal['text','ocr','hidden','none']='text'

class Topic(Shape):
    id:TopicKey
    title:str=Field(min_length=1,max_length=65)
    refs:list[PageNo]=Field(min_length=1,max_length=6)

class Note(Shape):
    at:int=Field(ge=0,le=30)
    p:PageNo
    intent:str=Field(max_length=24)
    text:Text=Field(min_length=1)

class Quote(Shape):
    p:PageNo
    quote:Text=Field(min_length=1)

class Prompt(Shape):
    speaker:Key
    topic:TopicKey
    text:Text=Field(min_length=1)
    refs:list[PageNo]=Field(min_length=1,max_length=6)
    hint:Text
    reason:Text
    phase:Literal["discussion","wrap"]="discussion"
    basis:list[Quote]=Field(default_factory=list,max_length=6)

class Judgment(Shape):
    kind:Literal['supported','proposal','pending','conflict','correction']
    reading:Text=Field(min_length=1)
    evidence:list[Quote]=Field(max_length=6)
    action:Text
    boundary:Text
    level:Literal['hold','verify','pilot','proceed']
    resolves:list[int]=Field(max_length=30)

class Position(Shape):
    id:Key
    support:Support
    reason:Text=Field(min_length=1)
    answerQuote:Text=""
    signal:Literal["grounded","limited","unanswered","overreach","unchanged"]="unchanged"
    # Separate the sponsor's overall position from readiness on the current proposal.
    issue:Literal["ready","reserved","open","outside","unassessed"]="unassessed"

class Reaction(Shape):
    id:Key
    text:Text=Field(min_length=1)

class Result(Shape):
    next:Prompt
    judgment:Judgment|None
    reactions:list[Reaction]=Field(max_length=2)
    positions:list[Position]=Field(min_length=2,max_length=8)
    summary:Text=Field(min_length=1)

class Concern(Shape):
    key:Key
    owner:Key
    topic:TopicKey
    title:Text
    source:Quote

class Finding(Shape):
    key:Key
    state:Literal['open','answered','bounded','stalled']
    quote:Text
    why:Text

class Chair(Shape):
    choice:Literal['continue','limited','defer']
    target:str
    rationale:Text
    statement:Text

class Council(Result):
    newConcerns:list[Concern]
    updates:list[Finding]
    chair:Chair

class Tracked(Concern):
    state:Literal['open','answered','bounded','stalled']='open'
    quote:Text=''
    why:Text=''
    turn:int=0
    asked:int=0
    missed:int=0

class Record(Shape):
    concerns:list[Tracked]=Field(max_length=24)
    target:str=''
    mode:Literal['continue','limited','defer']
    reason:Text
    blockers:list[Text]=Field(default_factory=list,max_length=30)
    label:Text
    proposed:Text=''

class Provenance(Shape):
    origin:Literal['material','advisor','position','hypothesis']
    premise:Text
    turn:int
    excerpt:Text


class Claim(Shape):
    source:Text
    key:Text
    status:Text
    claim:Text
    note:Text
    evidence:list[Quote]=Field(max_length=6)


class Changed(Shape):
    key:Key
    owner:Key
    previousTurn:int
    before:Text
    quote:Text
    why:Text
    cause:Text


class RecordedPrompt(Prompt):
    basisMethod:Literal['','seat','check','mandate','local','record']=''
    premise:Provenance|None=None
    track:Record|None=None

class Decision(Shape):
    code:Literal['hold','verify','local','advance','escalate']
    label:Text
    why:Text

class RecordedPosition(Position):
    assent:Literal['trial','no','not_requested']='not_requested'
    trust:Support=0
    trustReason:Text=''
    cue:Text=''

class Previous(Result):
    claims:list[Claim]=Field(default_factory=list,max_length=12)
    reopened:list[Changed]=Field(default_factory=list,max_length=24)
    next:RecordedPrompt
    positions:list[RecordedPosition]=Field(min_length=2,max_length=8)
    decision:Decision

class Entry(Shape):
    prompt:RecordedPrompt
    answer:Text=Field(min_length=1)
    result:Previous
    manual:bool
    mode:Literal["reply","clarify"]="reply"
    respondingTo:bool=False

class Readout(Shape):
    """A seat's first reading, kept separate from the public record."""
    thesis:Text=Field(min_length=1,max_length=450)
    topic:TopicKey
    concern:Text=Field(min_length=1,max_length=300)
    criterion:Text=Field(min_length=1,max_length=300)
    importance:Literal["blocking","material","watch"]
    links:list[Quote]=Field(min_length=1,max_length=6)
    question:Text=Field(min_length=1,max_length=240)

class Origin(Shape):
    provider:Literal["openai","compatible"]
    base:str=Field(max_length=260)
    requested:str=Field(max_length=100)
    actual:str=Field(max_length=140)
    live:bool

class Memo(Shape):
    seat:Key
    fingerprint:str=Field(max_length=64)
    brief:Readout
    origin:Origin
    last:Origin
    thought:Text
    updated:int=Field(ge=0,le=30)
    readAfter:int=Field(default=0,ge=0,le=30)
    positionReason:Text=''
    moves:list[Text]=Field(default_factory=list,max_length=30)

class Context(Shape):
    activePage:PageNo|None=None
    # Missing purpose is reserved for the 6.3 wire contract.
    purpose:Literal["","planning","design"]=""
    handoff:bool=False
    seatModels:dict[Key,Model]=Field(default_factory=dict,max_length=8)
    memory:dict[Key,Memo]=Field(default_factory=dict,max_length=8)
    board:Board
    topics:list[Topic]=Field(min_length=5,max_length=5)
    discussion:list[TopicKey]=Field(default_factory=lambda:list(IDS),min_length=1,max_length=5)
    goal:str=Field(min_length=1,max_length=420)
    pages:list[Page]=Field(min_length=1,max_length=180)
    turns:list[Entry]=Field(max_length=30)
    prompt:RecordedPrompt|None=None
    answer:Text=''
    intent:Literal["reply","clarify"]="reply"
    respondingTo:bool=False
    manual:Literal['','scope','system','staffing','value','mandate']=''
    notes:list[Note]=Field(default_factory=list,max_length=90)
    engine:Model
    permissions:bool=False
    sessionId:str=Field(default='',max_length=100)
    releaseToken:str=Field(default='',max_length=100)
    deckSeal:str=Field(default='',max_length=140)
    pinned:str=Field(default='',max_length=140)
    @model_validator(mode='after')
    def consistent(self):
        count=len(self.pages)
        if self.activePage and self.activePage>count:raise ValueError("outside deck")
        if len(set(self.discussion))!=len(self.discussion):raise ValueError("duplicate focus")
        seats={p.id for p in self.board.people}
        if set(self.seatModels)-seats or set(self.memory)-seats:raise ValueError("seat mismatch")
        if self.seatModels and (self.engine.provider=="demo" or any(x.provider=="demo" for x in self.seatModels.values())):
            raise ValueError("invalid seat provider")
        if (self.seatModels or self.memory) and not self.purpose:raise ValueError("meeting purpose missing")
        if any(k!=v.seat for k,v in self.memory.items()):raise ValueError("memo owner mismatch")
        if not (all(x.p==i+1 for i,x in enumerate(self.pages))):raise ValueError("invalid meeting structure")
        if not (all(not x.text for x in self.pages if x.kind=='hidden')):raise ValueError("invalid meeting structure")
        if not (set(t.id for t in self.topics)==set(IDS)):raise ValueError("invalid meeting structure")
        if not (all(0<p<=count and self.pages[p-1].text for t in self.topics for p in t.refs)):raise ValueError("invalid meeting structure")
        if not (all(n.p<=count and n.at<=len(self.turns) for n in self.notes)):raise ValueError("invalid meeting structure")
        prompts=[t.prompt for t in self.turns]+([self.prompt] if self.prompt else [])
        for p in prompts:
            if not (p.speaker in seats and all(1<=n<=count and self.pages[n-1].text for n in p.refs)):raise ValueError("invalid meeting structure")
        if not (not(self.manual and self.answer)):raise ValueError("invalid meeting structure")
        if not (not self.answer or self.prompt):raise ValueError("invalid meeting structure")
        for t in self.turns:
            if not (t.result.judgment and {p.id for p in t.result.positions}==seats):raise ValueError("invalid meeting structure")
            if not (all(x.id in seats for x in t.result.reactions)):raise ValueError("invalid meeting structure")
            if not (t.result.next.speaker in seats):raise ValueError("invalid meeting structure")
        if self.respondingTo:
            if not (self.prompt and self.turns):raise ValueError("invalid meeting structure")
            if not (self.turns[-1].prompt.topic==self.prompt.topic):raise ValueError("invalid meeting structure")
            if not (any(v.id==self.prompt.speaker and v.text==self.prompt.text for v in self.turns[-1].result.reactions)):raise ValueError("invalid meeting structure")
        return self

class Review(Shape):
    topic:TopicKey
    recommendation:Text=Field(min_length=1)
    nextStep:Text=Field(min_length=1)
    edit:Text=Field(min_length=1)
    evidence:Quote
    turns:list[int]=Field(min_length=1,max_length=30)

class Viewpoint(Shape):
    id:Key
    opinion:Text=Field(min_length=1)
    talk:Text=Field(min_length=1)
    turns:list[int]=Field(min_length=1,max_length=30)

class Report(Shape):
    headline:Text=Field(min_length=1)
    memo:Text=Field(min_length=1)
    risk:Text=Field(min_length=1)
    reviews:list[Review]=Field(min_length=1,max_length=5)
    viewpoints:list[Viewpoint]=Field(min_length=2,max_length=8)


# Normalized structured generation contract. Never use free-form dictionaries
# for model output. Roles proposed by an external model require human review.
class Mandate(Shape):
    topic:TopicKey
    power:Power
    influence:int=Field(ge=1,le=3)

class SuggestedSeat(Shape):
    id:Key
    name:str=Field(min_length=1,max_length=24)
    title:str=Field(min_length=1,max_length=40)
    background:str=Field(min_length=1,max_length=160)
    interests:str=Field(min_length=1,max_length=160)
    concerns:str=Field(min_length=1,max_length=160)
    boundary:str=Field(min_length=1,max_length=160)
    support:Support
    focus:list[TopicKey]=Field(min_length=1,max_length=5)
    mandates:list[Mandate]=Field(min_length=5,max_length=5)
    evidence:Quote
    rationale:str=Field(min_length=1,max_length=150)

class SuggestedLink(Shape):
    source:Key
    target:Key
    relation:Literal["协同","汇报","制衡","依赖"]
    note:str=Field(min_length=1,max_length=120)

class RolePlan(Shape):
    people:list[SuggestedSeat]=Field(min_length=2,max_length=8)
    highest:str=Field(max_length=48)
    relations:list[SuggestedLink]=Field(max_length=20)
