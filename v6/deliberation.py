"""Local, advisory-only executive meeting. One private dossier per seat.
The same host/Forum is used for reading, concurrent judgments and the public floor.
"""
from copy import deepcopy
from itertools import permutations

from .leadership import Leadership

SPEECH_LIMIT = 103


def choices(*values):
    return {"type": "string", "enum": list(values)}

def obj(**fields):
    return dict(type='object', properties={k: v or dict(type='string',maxLength=76) for k, v in fields.items()},
                additionalProperties=False, required=list(fields))

def packet(instruction, data, schema):
    return dict(instructions=instruction, data=data, schema=schema)

def fact_map(pages):
    """Point to the complete sentence, including conditions and time qualifiers."""
    out = {}
    for p in pages:
        s = p["text"]
        start = 0
        for i, ch in enumerate(s):
            if ch in "。！？\n" or i == len(s)-1:
                line = s[start:i+1].strip()
                start = i+1
                if line:
                    out[str(len(out)+1)] = dict(p=p["p"], quote=line)
    return out

def cited(sources, *ids):
    return [deepcopy(sources[i]) for i in dict.fromkeys(ids)]

def handles(sources):
    """Constrain the pointer to an actual extract rather than a guessed number."""
    lookup = {}
    for i, src in sources.items():
        full = src["quote"]
        prefix = full[:14]
        if prefix in lookup:
            prefix = full + " (" + i + ")"
        lookup[prefix] = i
    return lookup


def prelude(ctx, k):
    person = next(p for p in ctx["board"]["people"] if p["id"] == k)
    return f"{person['title']}。{person['interests']} 职责边界：{person['boundary']}"

def prepare(pages, ctx, k):
    facts = fact_map(pages)
    ref = choices(*facts)
    return packet("你是本企业的"+prelude(ctx,k)+"\n读全案。只从本职选两条最有关系的不同页原句编号。各用短句记录你进会时的经营主张、坚持它的条件、还须权衡的选择。简明具体。",
                  {f"原句{i} P{s['p']}":s['quote'] for i,s in facts.items()},
                  obj(依据=ref,关联=ref,主张=None,底线=None,待议=None))

class Deliberation(Leadership):
    version = "6.11"

    def __init__(self, setup):
        super().__init__(setup)
        if len(self.offices) not in getattr(self, "seat_counts", (3,)):
            raise ValueError("This candidate requires a three-person sandbox")
        self.sources = fact_map(self.pages)
        self.conditions = []
        self.private = {}
        self.current = None

    def reading(self, k):
        q=prepare(self.pages,self.ctx,k)
        # Maintain the exact pre-reading contract for the previous blind sessions.
        for field in ("主张","底线","待议"):
            q["schema"]["properties"][field].pop("maxLength",None)
        return q

    def initialize(self, briefs):
        records = {}
        for k,b in briefs.items():
            refs = cited(self.sources,b["依据"],b["关联"])
            records[k] = dict(concern=b["待议"],criterion=b["底线"],links=refs,
                              inclination=b["主张"],sacrifice="",reconsider=b["底线"])
        super().initialize(records)
        self.private = {i:[] for i in self.offices}


    def initial_views(self):
        return {k: dict(focus=m["brief"]["inclination"], boundary=m["brief"]["criterion"],
                     open=m["brief"]["concern"], links=m["brief"]["links"])
                for k,m in self.ctx["memory"].items()}

    def shared(self):
        return {f"P{p['p']}":p["text"] for p in self.pages}

    def transcript(self):
        return [[t['answer'], self.offices.get(t['speaker'],""), t['text']] for t in self.history]

    def listen(self):
        """Identify the object and bind the advisor's full sentences before deciding who speaks."""
        answer=self.ctx["answer"]
        self.now=fact_map([dict(p=1,text=answer)])
        if not self.now:
            raise ValueError('empty consultant turn')
        ref=choices(*self.now)
        return packet("只记录顾问刚说了什么，不替领导作判断。管理选择写一句短语；分别选顾问最后发言中主张和限制所在的句号编号，来自同一句就重复。性质和时间指本轮主张而非历史。区分方案目标、顾问提议、事实和撤回。判断新信息改变了哪一项旧议题。按当前需要的专业判断排序岗位编号，只有意见价值相当时才参考。",
              dict(岗位=self.offices,上次议题=[{i:e[i] for i in ("key","subject","condition","status")} for e in self.ledger.values() if e["public"]],
                   上次顾问=self.history[-1]['answer'] if self.history else '',
                   顾问原句={i:x["quote"] for i,x in self.now.items()}),
              obj(管理选择=dict(type="string",maxLength=25),主张句=ref,限定句=ref,性质=choices("既有事实","规划目标","有条件提议","新主张","更正","撤回","待证"),
                  时间=choices("现状","将来","未定","分阶段"),
                  关联议题=choices("新议题",*(i for i,v in self.ledger.items() if v["public"])),
                  旧议=choices("初议","延续","替代","补足","另议"),
                  本轮核心=choices("经营成效","范围与阶段","既有能力","人力安排","整体取舍"),
                  顾问本次提供的依据=choices("沿用","新证据","主动纠偏","无据承诺","无法核实"),
                  顾问发言的影响=choices("仅局部","整体方向"),
                  专业顺序=choices(*('|'.join(seq) for seq in permutations(self.offices)))))

    def personal_case(self,k):
        me = self.ctx["memory"][k]["brief"]
        ref = choices(*handles(self.sources))
        data = self.shared()
        data.update(会前初步倾向=me["inclination"], 你的考虑=me["criterion"],
                    此前公开发言=self.transcript(),你上次的判断=self.private[k][-1:] or [],
                    顾问当面跟你说=self.ctx["answer"])
        return packet("你是公司"+prelude(self.ctx,k)+"\n大家在听顶层规划汇报，只提意见。你和顾问面对面。先记下本职取舍，不超过二十字。再直接对他说你最想说的一句话，四十字左右。用你自己的口气，不回顾顾问说过什么，不列清单。允许不同意、听完就接受，确实卡住取舍才追问。保留原条件，不编事实或代表公司拍板。引文请从最支持你判断的两句原文摘取。局部保留不等于质疑全案。",
            data,obj(我的理由=dict(type="string",maxLength=35),发言=dict(type="string",maxLength=SPEECH_LIMIT),我对这项建议=choices("认可","保留","待解","无关"),
                    对顾问的信任=choices("不变","下降","恢复","增强"),
                    对规划整体支持=choices("不变","更支持","更质疑"),
                    发言意图=choices("回应","异议","补充","追问","收束","听取"),
                    依据摘录=ref,关联摘录=ref))

    def normalize(self,raw):
        source=handles(self.sources)
        v=dict(发言=raw["发言"],单项=raw["我对这项建议"],本职取舍=raw["我的理由"],
               信任=raw["对顾问的信任"],全案=raw["对规划整体支持"],行为=raw["发言意图"],
               依据=source[raw["依据摘录"]],关联=source[raw["关联摘录"]])
        return v

    def vet(self,k,v):
        """An isolated verifier sees one proposed intervention, never rival private opinions."""
        data=self.shared()
        data.update(已公开=self.transcript(),顾问原话=self.ctx["answer"],
                    待审发言=[self.offices[k],v["发言"]],
                    这位领导引用的原文=[s["quote"] for s in cited(self.sources,v["依据"],v["关联"])])
        return packet("只审这句领导发言。对应原页、顾问最新原话，保留时间和条件。领导可以指出矛盾、另提建议或接受，但无权宣布执行。目标未必能实现，若才成立不能说成必然。辨别具体贡献和硬错；改稿、算题和重复追问没有推进。先用一句短话说明发言改变了什么。",
            data,obj(经营作用=dict(type="string",maxLength=36),
                     事实前提=choices("原文或顾问有据","另提选项","条件被删","时态不符","对象错误","目标当承诺","失实"),
                     权限=choices("只提意见","代为决定"),
                     对本次选择=choices("直接给出取舍","揭示关键缺口","补充条件","有依据地结束","重复或无关","布置作业"),
                     从本岗位出发=choices("是","否")))

    async def advance(self,turn,infer):
        work=deepcopy(self)
        work.begin(turn,False)
        work.plan=await infer("plan","",work.listen())
        async def speak(k):
            return work.normalize(await infer("seat",k,work.personal_case(k)))
        views=await work.forum().parallel(speak,work.offices)
        async def check(k):
            return await infer("check",k,work.vet(k,views[k]))
        judgments=await work.forum().parallel(check,work.offices)
        review=work.weigh(judgments,views)
        row=work.resolve(views,review)
        self.__dict__.update(work.__dict__)
        return row

    def weigh(self, judgments, views):
        plan=self.plan
        focus=plan["本轮核心"]
        topic={"经营成效":"value","范围与阶段":"scope","既有能力":"system","人力安排":"staffing","整体取舍":"mandate"}[focus]
        audit=dict(顾问依据=plan["顾问本次提供的依据"],影响=plan["顾问发言的影响"],
                   raw=judgments,topic=topic)
        contribution={"直接给出取舍":("实质取舍",3),"揭示关键缺口":("关键缺口",3),
                      "补充条件":("补足边界",2),"有依据地结束":("有据收束",3),
                      "重复或无关":("没有推进",0),"布置作业":("没有推进",0)}
        weight={}
        for who,judgment in judgments.items():
            person=self.forum().people[who]
            kind,impact=contribution[judgment["对本次选择"]]
            check=judgment["事实前提"]
            error="未体现岗位判断" if judgment["从本岗位出发"]!='是' else "无"
            if judgment["权限"]!="只提意见":error="越权"
            check={"原文或顾问有据":"按原意","另提选项":"明确另提建议"}.get(check,check)
            audit[who]=dict(前提=check,硬伤=error,贡献=kind)
            # No participation quota. Resolve equal value by the configured subject responsibility.
            weight[who]=(impact,person["influence"][topic],int(topic in person["focus"]),
                         -plan["专业顺序"].split("|").index(who))
        audit["weight"]={k:list(w) for k,w in weight.items()}
        eligible=[k for k in views if not screen(audit[k],views[k])]
        rank=sorted(eligible,key=weight.get,reverse=True)
        best=rank[0] if rank else None
        audit.update(优先=best,次选=rank[1] if len(rank)>1 else None,排序=rank,
                     依据=(focus+' · '+audit[best]['贡献']+'。'+judgments[best]['经营作用'] if best else '无通过核验的意见'))
        return audit

    def resolve(self, views, audit):
        if set(views)!=set(self.offices):
            raise ValueError('Incomplete consultations')
        forum=self.forum()
        seq=len(self.history)+1
        answer=self.ctx["answer"]
        plan=self.plan
        previous=plan["关联议题"]
        anchors=cited(self.now,plan["主张句"],plan["限定句"])
        event=dict(turn=seq,claim=plan["管理选择"],limit=self.now[plan['限定句']]['quote'],
                   modality=plan["性质"],time=plan["时间"],relation=plan["旧议"],
                   said=answer,prior=previous,anchors=anchors)
        reasons, basis, eligible={},{},[]
        for k,v in views.items():
            rejected=screen(audit[k],v)
            basis[k]=cited(self.sources,v["依据"],v["关联"])
            if not basis[k] or not all(b['quote'] in self.pages[b['p']-1]['text'] for b in basis[k]):
                rejected="引文不符"
            reasons[k]=rejected
            if not rejected:eligible.append(k)
        order=audit["排序"]
        chosen=next((k for k in order if k in eligible),None)
        votes={}
        for k,v in views.items():
            old=forum.previous[k]
            prev=dict(trust=old["trust"],support=old["support"],issue=old.get('issue','outside'),reason=old.get('reason',''))
            pos=dict(id=k,**prev,assent='not_requested',answerQuote="",trustReason=old.get("trustReason",""),
                     cue="沿用判断",signal="unchanged")
            sound=not reasons[k] and v['单项']!='无关' and v['本职取舍'].strip()!=''
            if sound:
                issue={"认可":"ready","保留":"reserved","待解":"open"}[v["单项"]]
                distinct=all(item["answer"]!=answer for item in self.history)
                trust,support=adjust(prev,v,audit,distinct)
                pos.update(issue=issue,reason=v["本职取舍"],answerQuote=answer,trust=trust,support=support,
                     cue={"认可":"认可该项","保留":"仍有保留","待解":"需再讨论"}[v["单项"]],
                     trustReason=audit["顾问依据"] if trust!=prev["trust"] else pos["trustReason"],
                     signal="overreach" if trust<prev["trust"] else "grounded" if trust>prev["trust"] else "unchanged")
                self.private[k].append(dict(本职判断=v["本职取舍"],意见=v['单项'],发言已公开=chosen==k,
                                            全案=support,信任=trust))
            if not sound and chosen==k:
                pos.update(cue="仅表达意见")
            votes[k]=dict(before=prev,proposed={f:v[f] for f in ('单项','信任','全案')},after=pos,
                          assessed=sound,spoken=chosen==k)
        pos=[a['after'] for a in votes.values()]
        key='C'+str(seq)
        old=self.ledger.get(previous)
        if chosen:
            v=views[chosen]
            floor=forum.question(chosen,dict(links=basis[chosen],question=v["发言"],reason=audit['依据'],
                                         thought=v['本职取舍'],topic=audit["topic"]))
            close=audit[chosen]['贡献']=='有据收束' and v['行为']!='追问'
            floor.update(basisMethod='seat',phase="wrap" if close else 'discussion')
            if old and plan["旧议"] in ("替代","补足","延续"):
                old.update(public=False,successor=key)
                old["events"].append(event)
            # The public record and next turn use the complete current proposal.
            # A plan label is diagnostic only. It may describe a superseded proposal.
            self.ledger[key]=dict(key=key,subject=answer,condition=floor["text"],owner=chosen,
                status="reserved" if v["单项"]=="保留" else "resolved" if close and v["单项"]=="认可" else
                "open" if v["行为"]=="追问" or v['单项']=='待解' else "todo",
                links=basis[chosen],public=True,events=[event],speech=v["发言"])
            self.current=key
        else:
            floor=dict(speaker=None,text="",topic='scope',refs=[],basis=[],phase='record',basisMethod='record')
        if not chosen and old and plan["旧议"]=="替代" and plan["性质"] in ("撤回","更正"):
            # Withdrawn inputs cease to be active even if every leader was vetoed.
            old["events"].append(event)
            old.update(public=False,withdrawnAt=seq)
        self.conditions.append(event)
        self.ctx["turns"].append(dict(prompt=self.ctx["prompt"] or dict(speaker=None,text="",refs=[],topic=floor["topic"]),
                                   answer=answer,result=dict(positions=pos,next=floor,reactions=[])))
        self.ctx.update(prompt=floor,answer="")
        shared=dict(answer=answer,speaker=chosen,text=floor['text'],refs=floor['refs'])
        self.history.append(shared)
        row=dict(**shared,permission="feedback_only",floor=floor,positions=pos,votes=votes,views=views,basis=basis,
                 triggers={k:["本次征询三席独立复议"] for k in views},review=audit,ledger=deepcopy(self.ledger),
                 plan=plan,event=event,exclusions=reasons,eligible=eligible,selection=dict(recommended=audit['优先'],
                     selected=chosen,reason=(audit['依据'] if chosen==audit['优先'] else
                       "原推荐未过核验，备选贡献为"+audit[chosen]['贡献'] if chosen else "没有通过且可确定的发言")))
        self.log.append(deepcopy(row))
        return row

def screen(check,v):
    # A length-bound fragment is not a complete intervention. Never add our own
    # ending. A separate, complete, checked candidate may still take the floor.
    text=v["发言"].strip()
    if len(v["发言"]) >= SPEECH_LIMIT and not text.rstrip('”’」』"）)').endswith(tuple("。！？.!?")):
        return "发言疑似截断"
    if not v['发言'].strip() or v['行为']=='听取':
        return "仅旁听"
    if check["前提"] not in ("按原意","明确另提建议"):
        return check["前提"]
    if check["硬伤"]!="无":
        return check["硬伤"]
    if check["贡献"]=="没有推进":
        return "没有推进"
    if not v["本职取舍"].strip():
        return "无本席依据"
    return ""

def adjust(prev,v,audit,distinct):
    trust, support=prev["trust"],prev["support"]
    if not distinct:return trust,support
    basis=audit['顾问依据']
    if basis=='无据承诺' and v['信任']=='下降':trust=max(-2,trust-1)
    elif basis=='主动纠偏' and trust<0 and v["信任"] in ("恢复","增强"):trust+=1
    elif basis=='新证据' and v['信任']=='增强':trust=min(2,trust+1)
    if audit['影响']=='整体方向':
        if v['全案']=='更支持' and basis=='新证据' and v['单项']=='认可':support=min(2,support+1)
        if v['全案']=='更质疑' and basis in ('新证据','无据承诺') and v['单项']=='保留':
            support=max(-2,support-1)
    return trust,support
