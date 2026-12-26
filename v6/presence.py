"""A seat's trust in the consultant is distinct from permission and proposal readiness."""
import re
import unicodedata

def normalized(s):
    return re.sub(r'[\W_]+','',unicodedata.normalize('NFKC',s).casefold())

def history(turns,n,person):
    if not n:return dict(person,trust=0)
    return next(x for x in turns[n-1]['result']['positions'] if x['id']==person['id'])

def annotate(ctx,positions,j,remote):
    turns=ctx['turns']
    seats={p['id']:p for p in ctx['board']['people']}
    prompt=ctx.get('prompt') or {}
    topic=prompt.get('topic')
    repeated=any(t['prompt']['topic']==topic and normalized(t['answer'])==normalized(ctx.get('answer',''))
                 for t in turns)
    for row in positions:
        who=row['id']
        person=seats[who]
        last=history(turns,len(turns),person)
        before=last.get('trust',0)
        level=before
        why=last.get('trustReason') or '还在听取依据'
        lead=who==prompt.get('speaker')
        cue='听取说明' if not lead else '等你接话'
        signal=row.get('signal','unchanged') if remote else 'unchanged'
        if not j or repeated:
            row['support']=last['support']
            signal='unchanged'
            if repeated:
                why='沿用上次判断，未增加新依据'
                cue='等你补充' if lead else '继续听'
        elif remote and row.get('issue')=='outside':
            row['support']=last['support']
            signal='unchanged'
        elif j['kind']=='correction' and j['resolves']:
            # Undo only the actual loss on each withdrawn statement. This
            # preserves intervening reservations and works across agenda items.
            for i in sorted(j['resolves']):
                old=history(turns,i-1,person).get('trust',0)
                after=history(turns,i,person).get('trust',0)
                level+=max(0,old-after)
            if level>before:
                why='已撤回有误陈述，按更正后的口径再议'
                cue='改下记录'
                signal='limited'
            elif lead:
                cue='核对改动'
                why='已记录更正，其他条件仍须分别核实'
        elif row.get('issue')!='outside' and person['powers'][topic]!='inform':
            focus=topic in person['focus']
            delta=row['support']-last['support']
            if j['kind']=='conflict':
                # Fact reliance follows responsibility, independent of enthusiasm for the project.
                owns=person['powers'][topic]=='consent' or (focus and person['influence'][topic]==3)
                objects=row.get('issue') in ('open','reserved') and bool(row.get('answerQuote'))
                at_risk=lead or (owns and objects) or (signal=='overreach' and objects)
                signal='overreach' if at_risk else 'unchanged'
                row['support']=min(row['support'],last['support'])
            elif j['level']=='hold' and signal in ('grounded','limited') and not j['action']:
                signal='unchanged'
            elif not remote:
                if lead and row.get('signal')=='unanswered':signal='unanswered'
                elif row.get('issue')=='ready' and (focus or lead) and j['evidence']:
                    signal='grounded'
                elif delta>0 and (focus or lead):
                    signal='limited'
            if signal=='unanswered' and not lead and not (person['powers'][topic]=='consent' and row['issue']=='reserved' and row.get('answerQuote')):
                signal='unchanged'
            if signal in ('overreach','unanswered'):
                row['support']=min(row['support'],last['support'])
            if remote and signal in ('grounded','limited'):
                cited=normalized(row.get('answerQuote',''))
                credited=any(cited and cited==normalized(history(turns,n,person).get('answerQuote',''))
                             for n in range(1,len(turns)+1) if turns[n-1]['prompt']['topic']==topic)
                if credited or not (lead or focus or delta or person['powers'][topic]=='consent'):
                    signal='unchanged'
            if signal=='grounded' and not (j['evidence'] or j['action'] and j['boundary']):
                signal='unchanged'
            if signal=='limited' and not (j['action'] or j['boundary']):
                signal='unchanged'
            if signal=='overreach':
                level-=1
                cue='翻回原页'
                why=(row['reason'] if row.get('answerQuote') else j['reading'])[:120]
            elif signal=='unanswered':
                level-=1
                cue='停笔等回应'
                why=row['reason'][:120] if remote else '还没听到取舍依据。'+person['concerns'][:56]
            elif signal=='grounded':
                level+=1
                cue='记下依据'
                if row['issue']=='ready':
                    cue='轻轻点头' if lead else ('圈出条件' if person['powers'][topic]=='consent' else '记下范围')
                why=row['reason'][:92]
            elif signal=='limited':
                level=max(level,min(1,level+1))
                cue='记下条件'
                why=row['reason'][:92]
            elif row['issue']=='reserved':
                cue='对照材料'
                why='保留意见，信任未变。'+row['reason'][:96]
            elif lead:
                cue='等你补充'
        row.update(trust=max(-2,min(2,level)),cue=cue,trustReason=why,signal=signal)
