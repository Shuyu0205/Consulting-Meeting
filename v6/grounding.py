"""Link claims to their origin before a voice, an opinion or a commitment is adopted.

The deterministic fact index addresses known document structures. An independent
semantic observation from a seat is attributable, not a certified fact. Nothing
here initiates a model call or reads private notes from a different seat.
"""
from __future__ import annotations

import re
from typing import Literal
from pydantic import Field
from .schema import Shape, Quote, Text, Readout, Provenance as Basis
from .policy import check, clean, grounded, outstanding
from .presence import normalized
from .evidence_types import Evidence as FactBook


class Reading(Readout):
    basisCheck:Basis|None=None


class Objection(Shape):
    answerQuote:Text
    why:Text
    evidence:list[Quote]=Field(min_length=1,max_length=6)


class Reconsider(Shape):
    key:Text
    before:Text
    now:Text
    reason:Text
    cause:Literal['contradiction','new_fact','revision']


BRIEF="""先用原文核问题中最关键的命题。basisCheck 写明 premise 的成立条件；origin=material 须有同一业务、场景行、指标列的 links，advisor 是顾问提议（turn 和 excerpt 给出顾问轮次和原话，本轮编号为历史长度加一），position 是你自己的主张，hypothesis 是尚未证实的风险，后两者用条件语气或明确表态。非顾问来源填 0 和空串。可见页文才是证据，checks 只作复算提示。对比基准、分母、例外、跨期和假设不能混用。两个片段都能定位，仍应先确认它们共同支持同一决定。没有发言时 basisCheck 可为 null。"""
HEARING="""history 中每条 text 属于 speaker，answer 永远是顾问的话。只有本人当场的 text 或本人署名的 heard 才能说“我刚刚提出”。各自查验 answer。遇到硬伤就用自己的话说清正确前提，接着谈这是否改变你的安排。别拿纠错考对方，若有实质建议可用陈述直接推进。objection 通常为 null，仅同场景确凿硬伤才摘 answerQuote 和相反的原页 evidence，why 写清口径，别把新建议、条件句、反问或口头已改正的说法报错。对 memory.settled 已认可条件只读。只有新事实改变了判断、顾问明确修订或前后实质矛盾，才填 reconsider（原 key、当时原话 before、本轮原话 now、原因 reason 和 cause），否则 null。修订方案本身不失信。revisit 和 findings 仍只能写 pending 的 key。ask 是顾问向你澄清的意图，不等于回避。"""


def uniq(rows, limit=6):
    out=[]
    seen=set()
    for r in rows:
        k=(r['p'],clean(r['quote']))
        if k in seen:continue
        seen.add(k)
        out.append(r)
        if len(out)==limit: break
    return out


def join_links(primary, other, limit=3):
    """Prefer direct citations; do not silently lose a second row on the same page."""
    chosen=uniq(primary)
    pages=list(dict.fromkeys(e['p'] for e in chosen))[:limit]
    for e in other:
        if len(pages)>=limit:break
        if e['p'] not in pages:
            pages.append(e['p'])
            chosen.append(e)
    return [e for e in chosen if e['p'] in pages][:6]


def balanced(links):
    # A seat cites up to three pages. The fact index can append paired
    # rows from the same pages. Never lose the counterfactual row.
    anchors={r['p']:r for r in reversed(links)}
    chosen=[anchors[p]for p in dict.fromkeys(e['p'] for e in links)]
    return uniq(chosen+links,6)


def topical(ctx, v, links):
    # Only retag a repaired claim when the chosen label no longer covers
    # any primary source and exactly one agenda item spans them all.
    ids={e['p'] for e in links}
    topics={t['id']:set(t['refs']) for t in ctx['topics']
            if t['id'] in ctx['discussion']}
    if not ids or topics.get(v['topic'],set()) & ids:return
    options=[k for k,p in topics.items() if ids<=p]
    if len(options)==1:v['topic']=options[0]


def direct(rows, pages):
    return uniq([r for r in rows if r['p'] in pages and pages[r['p']]['kind']=='text'
                 and 4<=len(clean(r['quote']))<=200 and grounded(r,pages)])


def said(quote, text):
    return len(clean(quote))>=2 and clean(quote) in clean(text)


def ledger(ctx):
    return [v['answer']for v in ctx['turns']]+([ctx['answer']] if ctx['answer'] else [])


def fresh(s, t):
    a,b=normalized(s),normalized(t)
    return bool(a and b and a!=b and not (a in b and len(b)-len(a)<=1))


def evidence_note(audit):
    return audit.get('note') or '这个前提还不能从当前材料推出。'


def changed_terms(before,after,title,cause):
    """A seat must point to a changed condition, not just a different sentence.
    Resolve direction within the relevant clause to avoid cross-topic negation."""
    def pairs(t):
        z=normalized(t)
        return {z[i:i+2] for i in range(len(z)-1)}
    prior=pairs(before)
    object_words=pairs(title)
    if normalized(after)==normalized(before):return False
    for s in re.split('[。！？；]',after):
        common=prior & pairs(s)
        target=object_words & pairs(s)
        if not common or not target and len(common)<3:continue
        if re.search('仍(?:然)?(?:保留|维持|包含|不变|沿用)|继续(?:保留|沿用)|不改变|维持原|照旧|没有变化',s):
            continue
        if re.search('撤回|我改|推翻|收回|反过来|取消|改为|改成|拿掉|剔除|不再|排除|停止|新增|推迟|另计|删除',s):
            return True
        old_values=set(re.findall(r'\d+(?:\.\d+)?(?:个?月|天|周|元|笔|人|小时|分钟|%)',before))
        changed=set(re.findall(r'\d+(?:\.\d+)?(?:个?月|天|周|元|笔|人|小时|分钟|%)',s))-old_values
        if changed and (old_values or cause=='new_fact'):return True
        if cause=='new_fact' and re.search('新增|刚|现已|核实|发现|证实|修订|调整',s):return True
        if cause=='contradiction':
            if re.search('只能|仅从|一律|只从|一概|不纳入|只算|不算|无须|不需要|肯定|必然|才算|一定',s):return True
            if re.search('不|未|没|无',s) and not re.search('不|未|没|无',before):return True
    return False


class Grounding:
    def __init__(self,ctx,pages):
        self.ctx=ctx
        self.pages=pages
        self.book=FactBook(pages)
        self.context=(ctx.get('prompt') or {}).get('text','')
        self.answer=ctx['answer']
        self.audit=self.book.audit(self.answer,role='answer',context=self.context) if self.answer else {}
        self.fixes=[]
        self.blocked=False
        self.fault=''
        self.claims=[]
        self.reopened=[]
        self.hold=False

    def hints(self,text,pages):
        ids={p['p'] for p in pages}
        return [item for item in self.book.guide(text,limit=5) if set(item['refs'])<=ids]

    def speech(self,v,*,initial=False):
        """Called only after page membership of every model citation is verified."""
        q=v['question']
        if not q:return
        meta=v.get('basisCheck')
        if meta and meta['origin']=='advisor':
            seq=meta['turn']
            speech=ledger(self.ctx)
            if not (0<seq<=len(speech) and said(meta['excerpt'],speech[seq-1])):
                # Never ascribe a suggestion to somebody who did not make it.
                if not initial:
                    v.update(intervention='yield',question='',aside='',decisive=False)
                    v['basisCheck']=None
                    return
                check(False,'会前阅读不能引用尚未发生的顾问发言')
        a=self.book.audit(q,v['links'],role='question',context=self.answer)
        if meta and meta['origin']=='material':
            assertion=self.book.audit(meta['premise'],v['links'],role='question')
            if assertion['conflict'] or (not a['issues'] and assertion['issues']):
                a=assertion
        links=direct(a['evidence'],self.pages)
        if a['conflict']:
            repair=a.get('repair','')
            if not repair or not links or self.book.audit(repair,links,role='question')['conflict']:
                if initial:
                    check(False,'会前提问所据前提与原页不一致，请核对相关场景')
                v.update(intervention='yield',question='',aside='',decisive=False,basisCheck=None)
                return
            # A grounded alternative belongs to this concern, not an extra ballot.
            v['question']=repair
            if initial:
                v['thesis']=evidence_note(a)[:449]
                v['concern']=repair[:299]
                v['criterion']=evidence_note(a)[:299]
            else:
                v['thought']=evidence_note(a)
            v['basisCheck']=dict(origin='hypothesis',turn=0,excerpt='',premise=evidence_note(a))
            self.fixes.append(dict(before=q,after=repair,why=evidence_note(a)))
        if links:
            v['links']=balanced(join_links(links,v['links']))
            if a['conflict']:topical(self.ctx,v,links)
        if meta and not a['conflict']:
            if meta['origin']=='material' and not direct(v['links'],self.pages):
                check(False,'图片识别只能用来核对，不能直接作事实前提')
            if meta['origin']!='advisor':meta.update(excerpt='',turn=0)

    def attribution(self,v,seat):
        """The consultant's answer is never a prior statement by a leader."""
        def clean_history(text):
            pattern=r'(^|[。！？])((?:我|我们)(?:收回|撤回|更正|改口|刚才|之前|上一轮|前面|上轮|先前)[^。！？，,；]{1,110})([。！？，,；]|$)'
            def fragment(m):
                piece=m[2]
                if not re.search(r'上一轮|上轮|上回|刚才|之前|前面|先前|说法|判断|意见|表态|建议',piece):
                    return m[0]
                history=self.ctx['turns']
                if re.search('上一轮|上轮|上回|刚才',piece):history=history[-1:]
                own=[t['prompt']['text'] for t in history if t['prompt']['speaker']==seat]
                own.extend(r['text'] for t in history for r in t['result']['reactions'] if r['id']==seat)
                # First-person attribution needs a matching public utterance,
                # not a private thought, assumed group view, or another seat.
                if any(any(normalized(piece)[i:i+4] in normalized(line)
                           for i in range(len(normalized(piece))-3))for line in own):return m[0]
                return m[1]
            return re.sub(pattern,fragment,text).lstrip('，,。')
        for f in ('question','aside','reason','thought','changeReason'):
            if v.get(f):
                v[f]=clean_history(v[f])
                if not v[f] and f in ('reason','thought'):v[f]='本席先保留意见。'
        if v.get('conclusion'):
            v['conclusion']['statement']=clean_history(v['conclusion']['statement'])

    def examine_vote(self,v):
        """Check the leader's own basis before granting any change of stance.

        A misreading by a leader cannot count against the advisor. A quotation
        of a disputed statement, or a retraction, is not an endorsement of it.
        """
        if self.audit.get('conflict'):return
        j=v.get('judgment')
        texts=[v.get(f,'')for f in ('changeReason','reason','thought')]
        texts.extend(u.get('why','') for u in v.get('findings',[]))
        if j and j['kind'] in ('supported','proposal'):
            texts.append(j['reading'])
        for explanation in texts:
            if not explanation:continue
            text=re.sub('“[^”]*”|「[^」]*」','',explanation)
            if re.search('说法有误|已撤回|误以为|应纠正|不是事实|缺乏依据|口径有误|更正了|我质疑|我不同意|不能推出|没有证据',text):
                continue
            assessment=self.book.audit(text,role='decision')
            if not assessment['conflict']:continue
            refs=direct(assessment['evidence'],self.pages)
            if not refs:continue
            why='本席先核对判断依据。'+evidence_note(assessment)
            v.update(direction='keep',signal='unchanged',issue='open',assent='not_requested',
                     reason=why,thought=why,findings=[],changeReason='',objection=None,
                     reconsider=None,aside='',decisive=False)
            if v.get('conclusion'):
                v['conclusion'].update(choice='continue',statement='',rationale=why)
            if j and j['kind']!='correction':
                j.update(kind='pending',resolves=[],reading=why,evidence=refs,level='verify',action='',boundary='')
            break

    def change(self,v,settled,seat):
        change=v.get('reconsider')
        if not change:return
        u=next((e for e in settled if e['key']==change['key'] and e['owner']==seat),None)
        # A correction of a still-open issue is not a reopening. Never let
        # the optional model annotation mutate someone else's ledger or
        # invalidate a separately supported answer on an open item.
        if not (u and change['reason'] and u['turn'] and u['quote']):
            v['reconsider']=None
            return
        old=self.ctx['turns'][u['turn']-1]['answer']
        if not (said(change['before'],old) and said(change['now'],self.answer)
                and fresh(old,self.answer) and fresh(change['before'],change['now'])):
            v['reconsider']=None
            return
        if not (said(change['before'],u['quote']) or said(u['quote'],change['before'])):
            v['reconsider']=None
            return
        if not changed_terms(change['before'],change['now'],u['title'],change['cause']):
            v['reconsider']=None
            return
        self.reopened.append(dict(key=u['key'],owner=seat,state='open',previousTurn=u['turn'],
                                  quote=change['now'],before=change['before'],cause=change['cause'],
                                  why=change['reason']))
        v['assent']='no'
        if v['issue']=='ready':v['issue']='open'

    def validate_objection(self,v,subset):
        item=v.get('objection')
        if item:
            valid=direct(item['evidence'],subset)
            if not (valid and item['why'] and said(item['answerQuote'],self.answer)):
                v['objection']=None
            else:item['evidence']=valid

    def align(self, opinions, speaker):
        """Run before accepting any change of posture. No majority vote on arithmetic."""
        j=opinions[speaker]['judgment']
        turn=self.ctx['turns']
        old=outstanding(turn)
        a=self.audit
        refs=direct(a.get('evidence',[]),self.pages)
        self.claims=[dict(source=a.get('source','unknown'),status=i['status'],key=i['key'],
                          note=i['note'],claim=i.get('claim',''),evidence=direct(i.get('evidence',[]),self.pages))
                     for i in a.get('issues',[])][:12]
        issues={i['status'] for i in self.claims}
        self.reopened.sort(key=lambda r:r['key'])
        if a.get('conflict'):
            self.reliance(opinions)
        self.reopened.sort(key=lambda r:r['key'])
        cited=[(k,x['objection']) for k,x in opinions.items() if x.get('objection')]
        # Withdrawals are matched to the old business condition, not the current speaker.
        fixed=[]
        for n in old:
            t=turn[n-1]
            previous=self.book.audit(t['answer'],role='answer',context=t['prompt']['text'])
            if previous['conflict']:
                if not a.get('conflict') and self.book.corrects(t['answer'],self.answer,context=t['prompt']['text']):
                    fixed.append(n)
            elif n in j['resolves'] and j['kind']=='correction' and fresh(t['answer'],self.answer):
                fixed.append(n)
        if refs:j['evidence']=join_links(refs,j['evidence'],6)
        if j['kind']=='supported' and a.get('source') in ('proposal','hypothesis'):
            if a['source']=='proposal':
                j.update(kind='proposal')
            else:
                j.update(kind='pending',level='verify',reading='这是对前提的假设，仍须验证。'+j['reading'][:320])
        broken=next((x for x in self.reopened if x['cause']=='contradiction'),None)
        if a.get('conflict') and refs:
            self.fault=evidence_note(a)
            j.update(kind='conflict' if 'conflict' in issues else 'pending',resolves=[],reading=self.fault,level='hold',action='',boundary='',evidence=refs)
        elif broken:
            origin=self.ctx['turns'][broken['previousTurn']-1]['prompt']['basis']
            self.fault='前后口径待统一。'+broken['why']
            j.update(kind='pending',resolves=[],reading=self.fault,level='hold',action='',boundary='',
                     evidence=join_links(origin,j['evidence'],6))
        elif fixed and not a.get('conflict'):
            j.update(kind='correction',resolves=fixed)
            if not j['evidence']:
                j['evidence']=turn[fixed[0]-1]['result']['judgment']['evidence']
        elif j['resolves'] and set(j['resolves'])<=set(old):
            # An attempted blanket retraction isn't a factual repair.
            j.update(kind='pending',resolves=[],level='verify',reading='此前争议的条件仍需对应原页核实。')
        elif cited and j['kind']!='conflict':
            # One professional dissent can pause a claim. It cannot prove it false by vote.
            _,ob=cited[0]
            self.fault='有待核对的依据。'+ob['why']
            j.update(kind='pending',resolves=[],reading=self.fault,level='verify',
                     evidence=join_links(ob['evidence'],j['evidence'],6))
        if j['kind']=='conflict':self.fault=j['reading']
        self.blocked=bool(self.fault)
        self.hold=self.blocked or bool(set(old)-set(j['resolves']))
        if self.blocked:
            lead=opinions[speaker]
            challenge=lead.get('question','')
            original=lead.get('objection')
            for k,v in opinions.items():
                # A failure can stop a motion without erasing a colleague's
                # independent proposal for solving the underlying problem.
                remark=(v.get('aside') or v.get('question','')).strip()
                if v.get('aside')!=remark:v['asideLinks']=[]
                if (not v.get('objection') or k==speaker or len(remark)>84
                    or '?' in remark or '？' in remark or not remark
                    or not ({x['p']for x in v['objection']['evidence']} & {x['p']for x in j['evidence']})
                    or self.book.audit(remark,role='question')['conflict']):
                    remark=''
                disputed=(v.get('objection') or {}).get('answerQuote','')
                objects=k==speaker or disputed or v['signal']=='overreach'
                v.update(findings=[],direction='keep',changeReason='',assent='no' if objects and v.get('assent')=='no' else 'not_requested',aside=remark,
                         intervention='yield',question='',decisive=False,revisit='')
                if v.get('conclusion'):
                    v['conclusion'].update(choice='continue',statement='',rationale=self.fault)
                if not objects:
                    v.update(issue='outside',signal='unchanged',answerQuote='',reason='本句的前提还在核对，暂不改变原判断。')
                    continue
                if v['issue']!='outside' or k==speaker:
                    thought=(v.get('objection') or {}).get('why') or self.fault
                    # Preserve a seat's defensible view of the *choice*
                    # alongside the verified error. Never retain an assent
                    # derived from the error, or change the shared transcript.
                    view=v.get('reason','') if v['issue'] in ('open','reserved') else ''
                    if (view and v.get('assent')!='trial' and
                        not self.book.audit(view,role='decision')['conflict']):
                        display=view
                    else:
                        display=thought
                    v.update(issue='reserved',reason=display,thought=thought,
                             signal='overreach' if j['kind']=='conflict' and (k==speaker or disputed or v['signal']=='overreach') else 'unchanged',
                             answerQuote=disputed or self.answer[:160])
            lead=opinions[speaker]
            # The disputed claim is still on the floor. Do not pivot to an unrelated issue.
            follow=a.get('repair') or (self.fault.rstrip('。')+'。这次按哪一种继续谈？')
            if broken and not a.get('conflict'):
                follow='前面说的是“'+broken['before'][:48]+'”，现在提到“'+broken['quote'][:48]+'”。这条建议是要改吗？'
            if (challenge and original and not broken
                and {e['p'] for e in original['evidence']} & {e['p'] for e in j['evidence']}
                and not self.book.audit(challenge,role='question')['conflict']):
                follow=challenge
            if follow!=challenge:
                self.fixes.append(dict(before=challenge,after=follow,why=self.fault))
            lead.update(question=follow,topic=self.ctx['prompt']['topic'],intervention='pursue',
                        links=balanced(j['evidence'] or self.ctx['prompt']['basis']),
                        basisCheck=dict(origin='hypothesis',premise=self.fault[:420],turn=0,excerpt=''))
            if a.get('conflict') and refs:topical(self.ctx,lead,refs)
        return j


    def reverses(self,u):
        if changed_terms(u['quote'],self.answer,u['title'],'contradiction'):return True
        # Full populations cannot be replaced with an admitted subset.
        def cohort(t):
            return re.search(r'原始申请|原申请|完整性|全体|全量|在厂|停收|未受理|未接收',t)
        return (cohort(u['title']) and cohort(u['quote']) and
                re.search(r'(?:只|就|仅)(?:从|取|用|算|看|统计|以).{0,12}(?:接收|受理|接进|入池)',self.answer)
                and not re.search('不能只|不应只|不要只|并非只|如果|假如',self.answer))

    def reliance(self,opinions):
        # An explicit counterexample can invalidate the *premise* on which
        # an old concern was settled even if the relevant model missed it.
        from .council import prior
        for u in prior(self.ctx).get('concerns',[]):
            if u['state'] not in ('answered','bounded') or u['owner'] not in opinions:continue
            if not u['quote'] or any(r['key']==u['key'] for r in self.reopened):continue
            if not self.reverses(u):continue
            source=self.pages.get(u['source']['p'],{})
            touched=source.get('p') in self.audit['refs']
            if not touched:continue
            self.reopened.append(dict(owner=u['owner'],key=u['key'],state='open',cause='contradiction',
                                     quote=self.answer[:180],before=u['quote'],previousTurn=u['turn'],
                                     why='本次陈述改变了上次判断的依据。'+evidence_note(self.audit)))

    def inspect_decision(self,v,subset):
        """Audit even a short aside or chair statement before it can end a meeting."""
        if v.get('aside') and self.book.audit(v['aside'],role='question')['conflict']:
            v['aside']=''
        proposal=v.get('conclusion')
        if not proposal:return
        a=self.book.audit(proposal['statement']+'。'+proposal['rationale'],role='decision',
                          context=self.answer)
        if a['conflict']:
            proposal.update(choice='continue',statement='',rationale=evidence_note(a))
            v.update(assent='no',issue='open',direction='keep',reason=evidence_note(a))
            proof=direct(a['evidence'],self.pages)
            if a['repair'] and proof:
                v.update(question=a['repair'],links=proof[:3],intervention='pursue',
                         decisive=True,revisit='',basisCheck=None)

    def offline(self,out):
        q,j=out['next'],out.get('judgment')
        a=self.book.audit(q['text'],role='question')
        if a['conflict'] and a['repair']:
            refs=direct(a['evidence'],self.pages)
            q.update(text=a['repair'],reason=evidence_note(a),hint=evidence_note(a),
                     refs=list(dict.fromkeys(x['p'] for x in refs)),basis=refs,phase='discussion')
        if not j:return
        a=self.audit
        if not (a['conflict'] or a['issues'] or outstanding(self.ctx['turns'])):return
        speaker=self.ctx['prompt']['speaker']
        v={speaker:dict(judgment=j,issue='open',signal='unchanged')}
        self.align(v,speaker)
        if self.blocked:
            q.update(text=v[speaker]['question'],reason=j['reading'],hint=j['reading'],
                     topic=self.ctx['prompt']['topic'],speaker=speaker,phase='discussion')
            if j['evidence']:
                q.update(refs=list(dict.fromkeys(e['p'] for e in j['evidence'])),basis=j['evidence'])
            out['summary']=j['reading']
            out['reactions']=[]
            for z in out['positions']:
                z.update(issue='open',signal='unchanged',reason=j['reading'])
        elif j['kind']=='correction' and j['resolves']:
            q.update(phase='discussion',text='原先那处口径已经改过了。按修正后的条件，原来的建议还成立吗？',
                     reason=j['reading'],hint=j['reading'])
            out['summary']=j['reading']

    def review(self,draft,turns):
        retired={n for t in turns for n in t['result']['judgment']['resolves']}
        for r in draft['reviews']:
            active=[n for n in r['turns'] if n not in retired]
            # Do not reintroduce a discarded assertion as an actionable item.
            if not active:
                r.update(recommendation='该轮主张已更正，以后续口径为准。',edit='删除被更正的表述，注明适用的业务条件。',
                         nextStep='使用更正后的口径重核影响范围。')
            for key in ('edit','recommendation','nextStep'):
                a=self.book.audit(r[key],role='decision')
                if a['conflict']:
                    r[key]='请按原页修订。'+evidence_note(a)
                    refs=direct(a['evidence'],self.pages)
                    if refs:r['evidence']=refs[0]
