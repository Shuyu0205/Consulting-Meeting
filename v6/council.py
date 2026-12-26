"""Keep today's decision distinct from the last agenda item. No mandatory topic list."""
from .schema import Council, Tracked, Record
from copy import deepcopy
GUIDE="""
依据目标识别今天真能改变决定的顾虑，和下一阶段的实施细节分开。开场 newConcerns 只列关键顾虑，不能照搬议题表。key 用 R1、R2 等稳定编号，owner 用受影响的在席 id，topic 取相关议题，title 说清管理后果，source 引一条原页依据。以后沿用 meeting.concerns，仅为新暴露的实质风险新增。一次回应能处理多项顾虑。
updates 只列本次 answer 带来的变化，开场及手动换题留空。key 匹配顾虑，quote 必须是本次 answer 中连续原话，why 写对决定的影响。state 为 open 值得当场再问，answered 有可信依据，bounded 有可验证的路径和不满足时的处理办法，stalled 决定性前提被拒绝或追问仍无依据、须补证再议。笼统许诺和把风险推至以后都不能解除顾虑。
chair.choice 评估整场。continue 时 target 指向最能改变决定的未决 key，next 承接它。只有关键顾虑均被回应或有条件隔离、有权席位接受限定动作时选 limited。关键前提明确不成立，或针对性追问仍得不到实质依据且换题不能改变决定，选 defer。不要硬走完所有议题，也不要因一次含糊就草率结束。rationale 解释理由；收口时 statement 给决策人一两句自然结语，说明决定、边界或再议条件，next 仅作备选。开场和手动换题只用 continue。不在发言中说内部字段或分值。"""
def prior(ctx):
    track=(ctx.get('prompt')or{}).get('track')
    if not track and ctx['turns']:track=ctx['turns'][-1]['result']['next'].get('track')
    return track or {}

def snapshot(ctx):
    # Keep every speaker, question, advisor utterance, authority outcome and the latest per-seat state.
    # The historical ledger is not copied into each prompt or each answer.
    compact=[]
    for i,t in enumerate(ctx['turns'],1):
        u=t['result'];j=u['judgment']
        compact.append(dict(number=i,prompt={k:t['prompt'][k] for k in ('speaker','topic','text','refs')},
          answer=t['answer'],decision=u['decision'],kind=j['kind'],resolves=j['resolves'],
          evidence=j['evidence'],summary=u['summary'],positions=[{k:s[k] for k in ('id','support','trust','issue','reason')}for s in u['positions']]))
    return dict(turns=compact,meeting=prior(ctx),prompt={k:v for k,v in ctx['prompt'].items() if k!='track'} if ctx.get('prompt') else None)

def arbitrate(ctx,raw,out,*,chair_id=None):
    from .policy import clean,check,grounded,outstanding
    prev=prior(ctx);j=out['judgment'];q=out['next'];chair=raw['chair']
    n=len(ctx['turns'])+bool(j)
    staff={p['id']:p for p in ctx['board']['people']}
    positions={p['id']:p for p in out['positions']}
    pages={p['p']:p for p in ctx['pages']}
    book={i['key']:deepcopy(i)for i in prev.get('concerns',[])}
    for u in raw['newConcerns']:
        if u['key'] in book:continue
        check(u['owner'] in staff and grounded(u['source'],pages) and len(clean(u['source']['quote']))>=4,'顾虑缺少可核实的责任席或依据')
        check(len(book)<24,'本场顾虑过多，请先整理共识')
        book[u['key']]=Tracked.model_validate(u).model_dump()
    check(book,'缺少影响本次决定的顾虑')
    # Settled matters are read-only except after a separately verified change
    # by the owner. Prior snapshots remain intact in the turn transcript.
    for change in raw.get('reopened',[]):
        previous=book[change['key']]
        check(previous['owner']==change['owner'] and previous['state'] in ('answered','bounded')
              and previous['turn']==change['previousTurn'],'重开事项与此前共识不符')
        previous.update(state='open',turn=n,why=change['why'],quote=change['quote'],missed=0)
    led=prev.get('target')
    asked=book.get(led) if j and not ctx.get('respondingTo') else None
    if asked:
        asked['asked']+=1
        speaker=positions[ctx['prompt']['speaker']]
        if speaker['signal'] in ('unanswered','overreach') or j['kind']=='conflict':
            asked['missed']+=1
    if j:
        for u in raw['updates']:
            e=book.get(u['key'])
            if not e:continue
            short=clean(u['quote'])
            cited=len(short)>=2 and short in clean(ctx['answer'])
            state=u['state']
            if not cited and state!='open':continue
            if state in ('answered','bounded'):
                if j['kind']=='conflict' or (e is asked and speaker['signal'] in ('overreach','unanswered')):continue
                if state=='bounded' and not (j['boundary'] and j['action']):continue
                if j['kind']=='pending' and not j['action']:continue
                owner=positions[e['owner']]
                if owner['issue']=='reserved' and owner['signal'] in ('unanswered','overreach'):continue
            e.update(state=state,turn=n,why=u['why'],quote=u['quote'] if cited else '')
        if asked and j['kind']=='conflict':
            asked.update(state='open',turn=n,why=j['reading'],quote='')
    unsettled=[u for u in book.values() if u['state'] in ('open','stalled')]
    wrong=outstanding(ctx['turns'])
    for i in (j or {}).get('resolves',[]):wrong.pop(i,None)
    if j and j['kind']=='conflict':wrong[n]=ctx['prompt']['topic']
    blockers=[u['title'] for u in unsettled]+['发言 '+str(i)+' 的事实冲突未撤回' for i in wrong]
    intent=chair['choice']; mode='continue'
    reason=chair['rationale']
    separate=chair_id is not None
    if not separate:chair_id=ctx['board']['highest']
    if not chair_id:chair_id=next((s['id']for s in staff.values()if 'approve' in s['powers'].values()),q['speaker'])
    authorized=any(staff[chair_id]['powers'][u['topic']]=='approve' for u in book.values())
    if separate:
        authorized=bool(j and staff[chair_id]['powers'][ctx['prompt']['topic']]=='approve')
    supported=bool(j and out['decision']['code'] in ('local','advance'))
    limited=not blockers and authorized and supported and positions[chair_id]['issue']=='ready'
    # A justified no-go needs a material refusal, or a failed attempt at clarification.
    stuck=any(u['state']=='stalled' and u['turn'] and u['quote'] and
              (u['asked']>=2 or (u['missed'] and n>1) or (j and j['level']=='hold' and j['kind']!='conflict')) for u in unsettled)
    missed=sum(u['missed'] for u in unsettled)
    if j and not ctx.get('respondingTo'):
        if intent=='limited' and limited and chair['statement']:mode='limited'
        elif intent=='defer' and (not separate or authorized) and blockers and (stuck or missed>=2) and chair['statement']:mode='defer'
    target=chair['target'] if chair['target'] in book else ''
    if not target or (unsettled and book[target] not in unsettled):
        pool=unsettled or list(book.values())
        target=max(pool,key=lambda u:(u['owner']==q['speaker'],u['topic']==q['topic'],u['source']['p'] in q['refs']))['key']
    if mode=='continue':
        q['phase']='discussion'
        if intent!='continue':reason='仍需确认'+('、'.join(blockers[:2]) if blockers else '有权席位对这一限定安排的意见')
    else:
        # Keep the closing speaker's own statement and cite the relevant verified sources.
        pool=(unsettled or sorted(book.values(),key=lambda v:-v['turn']))
        refs={u['source']['p']:u['source']for u in reversed(pool)}
        basis=list(reversed(list(refs.values())))[:3]
        q.update(speaker=chair_id,text=chair['statement'],phase='wrap',hint=reason,reason=reason,basis=basis,refs=[b['p']for b in basis],topic=ctx['prompt']['topic'])
        out['reactions']=[]
        target=''
    label={'limited':'建议限定验证','defer':'暂缓，补证后再议','continue':'继续商议'}[mode]
    q['track']=Record(concerns=list(book.values()),target=target,mode=mode,reason=reason,blockers=blockers,label=label,proposed=intent).model_dump()
