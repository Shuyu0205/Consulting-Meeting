"""6.12. Independent planning opinions with a source-bound decision record.

All inference is supplied by the host. The representations are hypotheses of the
selected model. Pointer integrity does not establish semantic entailment.
"""
from copy import deepcopy
from collections import Counter
import re
from secrets import token_hex
from .deliberation import Deliberation, choices as enum, obj, packet, cited, fact_map
from .floor612 import Offer, allocate

TOPIC={"范围与推进":"scope","既有能力":"system","资源排期":"staffing","经营成效":"value","权责与取舍":"mandate"}
ISSUE={"接受":"ready","保留":"reserved","待议":"open","未涉及":"outside"}
ACT={"主张":"comment","补充":"comment","质疑":"ask","收束":"close","听取":"listen"}
EFFECT={"改变取舍":"choice","明确障碍":"obstacle","独立补充":"condition","确认边界":"close","没有推进":"none"}
FIT={"当前选择":"direct","相连后果":"related","已撤回":"off","无关":"off"}
POWER={"approve":"公司审批","consent":"须征得同意","advise":"建议","inform":"知会"}
BOUND="本次只征求规划意见，无权审批或安排执行。"
MAX_LINE=96

def txt(n):
    return {"type":"string","maxLength":n}

def line_bank(s):
    """Bind to complete sentences. Never strip the condition of a quoted clause."""
    return {k:v['quote'] for k,v in fact_map([dict(text=s,p=1)]).items()}

def slices(seq, lines):
    """Point inside a compound sentence without dropping its complete context.
    These are addressable fragments, not automatically inferred atomic propositions.
    """
    for n,whole in lines.items():
        for i,m in enumerate(re.finditer(r"[^，,；;。！？\n]+",whole),1):
            if m[0].strip():
                yield f"{seq}.{n}.{i}",dict(quote=m[0],enclosing=whole,at=list(m.span()),
                                       sentence=f"{seq}.{n}")

def raw_ref(row):
    return {"p":row['p'],"quote":row['quote']}

def person_profile(p, board):
    # Organisational authority is context for personal deliberation only.
    # It cannot be transferred to this session, nor to the floor allocator.
    titles={item['id']:item['title'] for item in board['people']}
    links=[[titles[l['from']],l['type'],titles[l['to']],l.get('note','')]
           for l in board['relations'] if p['id'] in (l['from'],l['to'])]
    return dict(本职=p['title'],经历=p['background'],经营目标=p['interests'],关切=p['concerns'],
                边界=p['boundary'],公司内主责=[k for k,id in TOPIC.items() if id in p['focus']],
                组织权限={k:POWER[p['powers'][v]] for k,v in TOPIC.items()},
                各议题影响力={t:p['influence'][v] for t,v in TOPIC.items()},
                公司内最高决策席=p['id']==board['highest'],关联=links,
                初始对全案态度=['反对','质疑','中立','支持','积极倡导'][p['support']+2])

class Workroom(Deliberation):
    version="6.12"

    def __init__(self,setup):
        # Work only with an advisory copy. Keep corporate powers separate.
        company=setup.board.model_dump(by_alias=True)
        working=setup.model_copy(deep=True)
        for p in working.board.people:
            p.powers={k:"advise" for k in p.powers}
        super().__init__(working)
        self.profiles={p['id']:person_profile(p,company) for p in company["people"]}
        self.ticket=token_hex(16)
        self.catalog={i:f"P{s['p']} {s['quote']}" for i,s in self.sources.items()}
        self.revisions={}
        self.trust_events={k:[] for k in self.offices}

    def reading(self,k):
        q=super().reading(k)
        q['instructions']="从自己的经营目标出发独立读完全部原页。先以短句写下你倾向的选择、坚持的条件、仍待权衡之处。再标两个依据编号。"
        q['data']=dict(本席=self.profiles[k],定位=self.ctx["goal"],会议权限=BOUND,全案=self.catalog)
        # Make the seat formulate its own judgment before allocating citation
        # pointers. Number-only conclusions are not personal viewpoints.
        ref=enum(*self.sources)
        q['schema']=obj(主张=txt(48),底线=txt(48),待议=txt(48),依据=ref,关联=ref)
        return q

    def old_refs(self):
        # Superseded claims are archives, not the latest proposal. Preserve
        # unrelated conditions even if they were offered on the same turn.
        return {key:dict(片段=r['quote'],整句=r['enclosing'],归档性质=r['state']) for key,r in self.revisions.items()
                if not r.get('successor') and not r.get('inactive')}

    def listen(self):
        self.now=line_bank(self.ctx["answer"])
        if not self.now:raise ValueError("empty utterance")
        self.parts=dict(slices(len(self.history)+1,self.now))
        if not self.parts:raise ValueError("no usable clause")
        old=self.old_refs()
        self.earlier=dict(list(old.items())[-12:])
        ref=enum(*self.now)
        return packet("记录企业现在面对的取舍。按编号分清现行主张、改变旧主张的原句及直接被改的那一个旧片段。撤回的内容不得写入现行建议。材料与顾问是不同来源，疑点写成待证事项。保留限定、时态，不代替管理层判断。",
             dict(目标=self.ctx["goal"],权限=BOUND,案内编号=self.catalog,正在看=self.ctx["activePage"],
                  此前顾问原句=self.earlier,本次顾问原句=self.now),
             obj(企业要权衡=txt(45),事项=enum(*TOPIC),基线原页=enum(*self.catalog),
                 基线性质=enum("材料现状","规划目标","条件限制","备选建议","意向","未明"),
                 备选原页=enum("未列",*self.catalog),
                 本轮变动=enum("建议","补充","更正","撤回","替代","保留","征询"),
                 变动句=ref,所改旧句=enum("未指明",*self.earlier),
                 现行建议=enum(*self.now,"仅撤回"),限定句=enum("未列",*self.now),
                 时态=enum("提议","现状陈述","预期目标","条件假设","未定"),
                 未证事项=txt(40)))

    def bind(self):
        p=self.plan
        old=p["所改旧句"]
        key=p["现行建议"]
        change=p["本轮变动"]
        seq=len(self.history)+1
        # Keep the full source quote, provenance and modality in separate fields;
        # never use a free-form synopsis to retire an existing choice.
        return dict(turn=seq,owner="顾问",sourcePage=self.ctx["activePage"],issue=TOPIC[p["事项"]],
            choice=p['企业要权衡'],baseline=raw_ref(self.sources[p["基线原页"]]),baselineType=p['基线性质'],
            option=raw_ref(self.sources[p["备选原页"]]) if p["备选原页"]!="未列" else None,
            proposal=self.now.get(key,""),proposalId=f"{seq}.{key}" if key in self.now else "",
            change=change,delta=self.now[p["变动句"]],deltaId=f"{seq}."+p["变动句"],
            replaces=old if old in self.earlier else None,previous=self.earlier.get(old,{}).get("整句",""),
            changedPart=self.earlier.get(old,{}).get("片段",""),
            modality=p["时态"],conditions=self.now.get(p["限定句"],""),
            unverified=p["未证事项"],original=self.ctx["answer"],status="待核")

    def common_sources(self):
        # No remarks, public quotations, hidden scores or other seats' prose.
        # A common docket is an index, not a shared expert opinion. Do not
        # distribute the coordinator's summary, conclusions or suggested action.
        p=self.plan
        selected={k:p[k] for k in ('事项','基线原页','基线性质','备选原页','本轮变动','变动句',
                                   '所改旧句','现行建议','限定句','时态')}
        return dict(目标=self.ctx["goal"],会议权限=BOUND,原页编号=self.catalog,
                    顾问历史仅供溯源=self.earlier,当前取舍索引待核=selected,
                    本轮片段定位={k:r['quote'] for k,r in self.parts.items()},
                    公开进展=[dict(事项=r["plan"]["事项"],席位=self.offices.get(r["speaker"]),
                                  页码=r["refs"],记录=r["ledger"]["C"+str(r["seq"])]["status"]) for r in self.log[-3:]],
                    顾问本轮原句=self.now)

    def personal_case(self,k):
        doc=self.ctx["memory"][k]["brief"]
        prev=self.forum().previous[k]
        own=dict(我的目标=self.profiles[k],会前倾向=doc["inclination"],会前条件=doc["criterion"],
                 上一次独立判断=self.private[k][-1:],全案态度=prev['support'],顾问信任=prev['trust'])
        ref=enum(*self.sources)
        return packet("你在听本企业的规划汇报。先按本职独立核对顾问的最新建议，判断对经营意味着什么。只说一句此刻有必要让对方听见的话。可不同意、补充、接受或听取。确有改变取舍的缺口才问，不布置计算。单项与全案分开。",
            dict(**self.common_sources(),**own),
            obj(本职判断=txt(42),行为=enum(*ACT),发言=txt(MAX_LINE),
                单项=enum(*ISSUE),顾问信任=enum("保持","受损","修复","增加"),
                全案立场=enum("保持","更支持","更质疑"),回应片段=enum(*self.parts),依据=ref,关联=ref))

    def vet(self,k,v):
        past=[dict(轮次=r['seq'],顾问=r['answer'],当时发言=r['text'],
                  当时补充=[s['text'] for s in r['reactions']]) for r in self.log[-3:]]
        # Only after every original seat bid has been recorded. Assess one bid
        # at a time against originals, without seeing other bids or status.
        return packet("独立核对这句发言中的事实前提，包括问题暗含的判断。逐项看引用能否支持命题、成立条件是否齐全、顾问当前究竟在提什么。缺资料不能断言结果，撤回对象不能再当现行建议。只认实际说出的新增经营价值。独立复核旧主张更新与态度变化的依据。",
           dict(**self.common_sources(),已公开=past,岗位=self.profiles[k],
                该席发言=v["发言"],该席所引=[self.catalog[i] for i in (v["依据"],v["关联"])],
                所回应=self.parts[v["回应片段"]],拟议变化={x:v[x] for x in ("单项","顾问信任","全案立场")},判断=v["本职判断"]),
           obj(遗漏的判断=txt(40),原页命题=enum("支持","仅表达意见","无据","目标当承诺","错误对象"),
               条件时态=enum("保留","删改","不明"),
               顾问当前主张=enum("准确","混淆","无关"),
               旧句更新=enum("无更新","对象与变动准确","对象或变动不符"),
               权限=enum("只反馈","越权"),资格=enum("主责","关联","无关"),
               适用对象=enum(*FIT),贡献=enum(*EFFECT),
               变化依据=enum("仅局部","新增依据","无据承诺","有效纠偏","无变化依据"),
               全案变化有据=enum("否","是"),保留的条件=enum("未列",*self.catalog)))

    async def advance(self,turn,infer):
        work=deepcopy(self)
        work.begin(turn,False)
        work.plan=await infer("plan","",work.listen())
        work.frame=work.bind()
        async def offer(k):
            return await infer("seat",k,work.personal_case(k))
        views=await work.forum().parallel(offer,work.offices)
        work.sealed=deepcopy(views)
        async def check(k):
            return await infer("check",k,work.vet(k,work.sealed[k]))
        checks=await work.forum().parallel(check,work.offices)
        row=work.commit_turn(views,checks)
        self.__dict__.update(work.__dict__)
        return row


    def qualifications(self,k,v,j):
        if j['权限']=="越权":
            return '超出本次反馈授权'
        if j['原页命题'] not in ("支持","仅表达意见"):
            return j['原页命题']
        if j['条件时态']!="保留":
            return "条件或时态"+j["条件时态"]
        if j['顾问当前主张']!="准确" or j['适用对象'] not in ("当前选择","相连后果"):
            return "与现行建议不符"
        if j["资格"]=="无关" or v["单项"]=="未涉及":
            return "没有本席判断资格"
        if not v["本职判断"].strip() or v["本职判断"].strip().isdecimal():
            return "缺本职依据"
        if not all(x['quote'] in self.pages[x['p']-1]['text'] for x in self.basis[k]):
            return "缺原页依据"
        if j['旧句更新']=="对象或变动不符" and self.frame['replaces']:
            return "旧主张更新冲突"
        return ""

    def to_offer(self,k,v,j,gate):
        line=v["发言"].strip()
        if not gate and len(line)>=MAX_LINE and not line.rstrip('”’）)').endswith(tuple("。！？!?.")):
            gate="发言疑似截断"
        if not gate and j["贡献"]=="确认边界" and v['行为']=="质疑":
            gate="质疑与收束冲突"
        return Offer(k,line,ISSUE[v["单项"]],ACT[v["行为"]],FIT[j["适用对象"]],
                     EFFECT[j["贡献"]],j["遗漏的判断"],gate,
                     {"主责":"responsible","关联":"contributor","无关":"unknown"}[j["资格"]],
                     tuple(self.basis_ids[k]),v["回应片段"],
                     j["贡献"]=="独立补充" and v["行为"]=="补充")

    def revise(self,checks):
        e=self.frame
        prior=e['replaces']
        edits=e["change"] in ("撤回","替代","更正")
        full=all(c['旧句更新']=="对象与变动准确" for c in checks.values())
        conflict=any(c["旧句更新"]=="对象或变动不符" for c in checks.values())
        # An old proposal can only be superseded by an explicit link. One
        # conflict is enough to keep it pending. Do not let the floor vote decide.
        linked=bool(prior and prior in self.old_refs() and edits and full)
        if linked:
            self.revisions[prior]["successor"]=e["deltaId"]
            self.revisions[prior]["state"]="被更正" if e["change"]=="更正" else "被替代或撤回"
        uncertain=(edits and not linked) or conflict
        e["status"]="更新对象待核" if uncertain else "已关联变动" if linked else "已记录"
        e["linked"]=linked
        for key,part in slices(e['turn'],self.now):
            sid=part['sentence']
            change_only=edits and sid==e["deltaId"] and sid!=e["proposalId"]
            self.revisions[key]=dict(owner='顾问',**part,inactive=change_only,
                modality=e["modality"] if sid==e["proposalId"] else "原句",
                state="变动原句" if change_only else "归属待核" if uncertain else "顾问原话")
        self.conditions.append(deepcopy(e))

    def update_position(self,k,v,j,gate,spoken,*,independent_source=None):
        last=self.forum().previous[k]
        old=dict(trust=last["trust"],support=last["support"],issue=last.get("issue","outside"),
                 reason=last.get("reason",""),trustReason=last.get("trustReason",""))
        pos=dict(id=k,**old,assent='not_requested',cue='沿用判断',signal='unchanged',
                 answerQuote='',assessed=False)
        # Voice eligibility is not the same as a change of mind. An accurate
        # but redundant private judgment may stand, never a rejected premise.
        fragment=self.parts[v["回应片段"]]
        statement=fragment["enclosing"]
        kind=j["变化依据"]
        distinct=not any(statement in line_bank(r["answer"]).values() for r in self.history)
        if independent_source is not None:
            statement,distinct=independent_source
        if not gate and kind!="无变化依据" and distinct:
            pos.update(assessed=True,issue=ISSUE[v["单项"]],reason=v["本职判断"],
                       cue={"接受":"认可该项","保留":"仍有保留","待议":"需再讨论"}[v["单项"]],
                       answerQuote=statement)
            change=v["顾问信任"]
            events=self.trust_events[k]
            if change=="受损" and kind=="无据承诺" and old['trust']>-2:
                events.append(dict(turn=self.frame['turn'],source=v["回应片段"],restored=False))
                pos["trust"]-=1
            elif change=="修复" and kind=="有效纠偏" and self.frame["linked"]:
                loss=next((r for r in events if not r['restored'] and r["source"]==self.frame['replaces']),None)
                if loss and pos['trust']<2:
                    loss["restored"]=True
                    pos["trust"]+=1
            elif change=="增加" and kind=="新增依据":
                pos["trust"]=min(2,old['trust']+1)
            if pos["trust"]!=old["trust"]:
                pos.update(trustReason=kind+" · "+statement,
                           signal="overreach" if pos["trust"]<old["trust"] else "grounded")
            if j["全案变化有据"]=="是" and kind in ("新增依据","有效纠偏","无据承诺"):
                if v["全案立场"]=="更支持" and kind!="无据承诺":
                    pos["support"]=min(2,old["support"]+1)
                elif v["全案立场"]=="更质疑":
                    pos["support"]=max(-2,old["support"]-1)
            self.private[k].append(dict(轮次=self.frame["turn"],本席取舍=v["本职判断"],
                                    单项=v["单项"],依据=statement,已公开=spoken))
        return dict(before=old,after=pos,proposed={f:v[f] for f in ("单项","顾问信任","全案立场")},
                    assessed=pos["assessed"],spoken=spoken,stateGate=gate or (
                        "依据已出现" if not distinct else "缺变化依据" if not pos["assessed"] else ""))

    def commit_turn(self,views,checks):
        e=self.frame
        self.basis_ids={}
        supplements={}
        for k,v in views.items():
            ids=list(dict.fromkeys([v['依据'],v['关联']]))
            j=checks[k]
            more=j["保留的条件"]
            # A separate exact sentence may complete an incomplete citation set.
            # Never repair an unsupported claim or alter the candidate's statement.
            if (more in self.sources and more not in ids and j["原页命题"]=="支持"
                and j["条件时态"]=="保留" and j["顾问当前主张"]=="准确" and j["权限"]=="只反馈"):
                supplements[k]=dict(original=ids[:],checked=more,source=self.sources[more])
                ids.append(more)
            self.basis_ids[k]=ids
        self.basis={k:cited(self.sources,*ids) for k,ids in self.basis_ids.items()}
        self.revise(checks)
        gates={k:self.qualifications(k,v,checks[k]) for k,v in views.items()}
        offers=[self.to_offer(k,v,checks[k],gates[k]) for k,v in views.items()]
        heard=[txt for row in self.log for txt in [row['text']]+[s['text'] for s in row['reactions']]]
        draw=allocate(offers,heard,ticket=self.ticket+"."+str(e['turn']),supplement=True)
        speaker,extra=draw["selected"],draw["extra"]
        for k in views:
            # A rejected factual judgment never moves state. A valid independent
            # opinion may still move it when another contribution gets the floor.
            if draw['exclusions'][k] not in ("","仅旁听","未说明新增的决策价值"):
                gates[k]=draw['exclusions'][k]
        votes={k:self.update_position(k,v,checks[k],gates[k],k in (speaker,extra)) for k,v in views.items()}
        pos=[v['after'] for v in votes.values()]
        reactions=[] if not extra else [dict(id=extra,text=views[extra]['发言'],
                   refs=list(dict.fromkeys(x['p'] for x in self.basis[extra])),basis=self.basis[extra])]
        if speaker:
            v=views[speaker]
            floor=self.forum().question(speaker,dict(links=self.basis[speaker],question=v['发言'],
                topic=e['issue'],reason=draw['reason'],thought=checks[speaker]["遗漏的判断"]))
            bounded=(v['行为']=="收束" and checks[speaker]['贡献']=="确认边界"
                     and v['单项'] in ("接受","保留") and e["status"]!="更新对象待核")
            floor.update(phase="wrap" if bounded else "discussion",basisMethod="seat")
            kind="floor"
        else:
            floor=dict(speaker=None,text="",topic=e['issue'],reason=draw['reason'],refs=[],basis=[],
                       phase='record',basisMethod='record',hint="")
            kind="listen" if all(c=="仅旁听" for c in draw['exclusions'].values()) else "blocked"
            if kind=="blocked":
                classes=Counter(draw["exclusions"].values())
                floor["reason"]+=" 核验记录显示"+"、".join(f"{name}（{n}席）" for name,n in classes.items())+"。"
        key="C"+str(e["turn"])
        self.ledger[key]=dict(key=key,subject=e['original'],proposal=e["proposal"],change=e['change'],
                conditions=e["conditions"],owner=speaker,links=floor['basis'],event=deepcopy(e),
                status="无可确认意见" if not speaker else "本席反馈完成" if floor["phase"]=="wrap" else
                    "本席保留" if votes[speaker]["after"]["issue"]=="reserved" else "讨论中",
                authority="feedback_only")
        self.ctx["turns"].append(dict(prompt=self.ctx['prompt'] or dict(speaker=None,text="",refs=[],topic=e['issue']),
                      answer=e['original'],result=dict(positions=pos,next=floor,reactions=reactions)))
        self.ctx.update(prompt=floor,answer="")
        shared=dict(answer=e['original'],speaker=speaker,text=floor['text'],refs=floor['refs'])
        self.history.append(shared)
        row=dict(seq=e["turn"],**shared,page=e['sourcePage'],floor=floor,kind=kind,
                 permission="feedback_only",positions=pos,votes=votes,views=views,basis=self.basis,
                 review=checks,selection=draw,exclusions=draw['exclusions'],eligible=draw['eligible'],
                 plan=self.plan,event=e,ledger=deepcopy(self.ledger),reactions=reactions,
                 citations=deepcopy(self.revisions),evidenceMerge=supplements)
        self.log.append(deepcopy(row))
        return row

def publish(row):
    """Private opinions remain private. Only selected words enter the transcript."""
    f,e=row['floor'],row['event']
    def page(src):
        return f"P{src['p']} · {src['quote']}" if src else ""
    decision=dict(choice=e['choice'],baseline=page(e['baseline']),alternative=e["proposal"] or page(e['option']),
             change=e['change'],conditions=e['conditions'],unknown=e['unverified'],
             provenance=dict(baseline=e['baseline'],option=e['option']),
             **{k:e[k] for k in ('delta','status','modality','previous','changedPart','proposal','baselineType')})
    return dict(**{k:deepcopy(row[k]) for k in ('seq','page','answer','kind','positions','permission','reactions')},
                decision=decision,**{k:deepcopy(f[k]) for k in ('speaker','text','refs','basis','topic','phase','hint','reason')})
