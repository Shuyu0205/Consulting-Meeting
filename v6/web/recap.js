import {inlinePages,cellAddress,originLine} from './pages.js';
import {actual,purposeTitle} from './route.js';
import {esc as h,icon as ic,btn as b,pp,evimg,person,pad,stance,power,levels,labels,download} from './ui.js';
import {roomPortrait,roomIdentity} from './room.js';
import {trust,moved,movement,seatIssue,supportGuide,supportBasis} from './presence.js';

const role=(s,id)=>person(s.board,id);
const named=(s,id)=>role(s,id)?.name||'待核角色';
const tt=(s,id)=>s.topics.find(t=>t.id===id)?.title||'本次议题';
const onPage=(refs,print=false)=>print?[...new Set(refs)].map(n=>`<a class="ref" href="#source-${n}">P${n}</a>`).join(' '):pp(refs,'zoom');
const prose=(k,v)=>v?`<div class="pairline"><b>${h(k)}</b><p>${h(v)}</p></div>`:'';
function repairs(s){
 const done=new Map();
 s.turns.forEach((u,i)=>u.result.judgment.resolves.forEach(n=>done.set(n,i+1)));
 return done
}
const attribution=(s,q)=>q.basisMethod==='record'?'本地会谈记录':named(s,q.speaker);
export function historyLines(s,reverse=false,open=false,print=false){
 const fixed=repairs(s);
 const lines=s.turns.map((u,i)=>{
  const j=u.result.judgment,ask=u.prompt,seq=i+1,previous=i?s.turns[i-1].prompt:null;
  const kind=ask.basisMethod==='record'?'顾问主动汇报':u.respondingTo?'顾问接话':u.manual?'顾问换题':!previous?'自动开场':previous.topic!==ask.topic?'自动转场':previous.speaker!==ask.speaker?'自动接话':'继续追问';
  const past=(i?s.turns[i-1].result:s.opening).positions;
  const why=u.result.positions.map(z=>{
   const before=past.find(p=>p.id===z.id),old=before.support;
   const credibility=Number.isInteger(z.trust)?` · ${trust(before)===trust(z)?'':trust(before)+' → '}${trust(z)}`:'';
   const detail=(z.trustReason&&z.trustReason!==z.reason&&before.trust!==z.trust?'　'+h(z.trustReason):'')+(z.answerQuote?'　回应原话「'+h(z.answerQuote)+'」':'');
   return `<p><b>${h(named(s,z.id))}</b>　${old!==z.support?levels[old+2]+' → ':''}${levels[z.support+2]}${credibility}${z.assent==='trial'?' · 本人同意限定验证':z.assent==='no'?' · 本人未同意启动':''}${z.issue&&z.issue!=='unassessed'?' · '+(seatIssue(u.result,z)||'对这一事项'+h(itemView[z.issue])):''}　${h(z.reason)}${detail}</p>`
  }).join('');
  const resolved=fixed.has(seq);
  const hearing=u.result.calls?.find(c=>c.kind==='reply'&&c.seat===ask.speaker)?.engine||u.result.engine;
  return `<div class="entry">
   <div class="entry-label"><strong>${pad(seq)}　${h(tt(s,ask.topic))}</strong><span>${kind}${hearing&&ask.basisMethod!=='record'?' · '+h(attribution(s,ask))+' 评议 · '+h(actual(hearing)):''}${u.mode==='clarify'?' · 澄清':''} · ${onPage(ask.refs,print)}</span></div>
   <p class="speakerline"><b>${h(attribution(s,ask))}</b>　${h(ask.text)}</p>
   <p class="verbatim">${h(u.answer)}</p>
   ${u.result.reactions.map(z=>`<p class="reaction"><b>${h(named(s,z.id))}</b>　${h(z.text)}</p>`).join('')}
   <details ${open||print?'open':''}><summary>${resolved?'已更正 · 见发言 '+fixed.get(seq):labels[j.kind]}　·　当时${h(u.result.decision.label)}</summary>
   ${prose('发言缘由',ask.reason)}${prose('前提',originLine(ask))}${(ask.basis||[]).map(e=>`<blockquote>原页定位　${onPage([e.p],print)}　${h(cellAddress(s.deck,e))}　${h(e.quote)}</blockquote>`).join('')}${prose('判断',j.reading)}
   ${j.evidence.map(e=>`<blockquote>${onPage([e.p],print)}　${h(cellAddress(s.deck,e))}　${h(e.quote)}</blockquote>`).join('')}
   ${prose('建议',j.action)}${prose('边界',j.boundary)}${(u.result.claims||[]).map(c=>prose(({confirmed:'核对一致',conflict:'原页冲突',hypothesis:'假设待证',unsupported:'材料未说明'})[c.status]||'核对',c.note)).join('')}
   ${(u.result.reopened||[]).map(c=>prose(named(s,c.owner)+' 重新讨论', '发言 '+c.previousTurn+'「'+c.before+'」→「'+c.quote+'」。'+c.why)).join('')}
   ${prose('本次更正',j.resolves.length?'发言 '+j.resolves.join('、'):'')}
   ${prose('决策依据',u.result.decision.why)}
   <div class="why-list">${why}</div>
   ${(u.result.reactions||[]).map(r=>prose(named(s,r.id)+' 补充',r.text)+(r.basis?onPage(r.basis.map(b=>b.p),print):'')).join('')}
   ${prose('接下来',attribution(s,u.result.next)+'　'+u.result.next.text)}
   </details>
  </div>`
 });
 return lines.length?(reverse?lines.reverse():lines).join(''):'<p class="empty">目前处于开场，还没有顾问发言。</p>'
}

// Cross-check a revision against the actual pages discussed on this
// item. The editor's selected passage does not stand in for other metrics.
// Quotes are copied from the meeting; no new conclusion is inferred here.
function companions(row){
 const pool=new Map();
 for(const turn of row.all){
  for(const e of [...(turn.prompt.basis||[]),...turn.result.judgment.evidence,
      ...(turn.result.next.basis||[]).filter(()=>turn.result.next.phase==='wrap')]){
   if(!e.quote||e.quote===row.quote?.quote)continue;
   const old=pool.get(e.p);
   const hasMetric=q=>[...q.matchAll(/\d+(?:\.\d+)?\s*(小时|分钟|元|单|次|%)/g)]
     .some(m=>row.edit.replace(/\s/g,'').includes(m[0].replace(/\s/g,'')));
   if(!old||hasMetric(e.quote)&&!hasMetric(old.quote))pool.set(e.p,e)
  }
 }
 return [...pool.values()].sort((a,b)=>a.p-b.p)
}

function cases(s){
 const done=repairs(s),keys=[...new Set(s.turns.map(t=>t.prompt.topic))];
 return keys.map(k=>{
  const all=s.turns.map((u,i)=>({...u,seq:i+1})).filter(u=>u.prompt.topic===k);
  const latest=all.at(-1),j=latest.result.judgment,decision=latest.result.decision;
  const held=all.filter(u=>!done.has(u.seq)&&(u.result.judgment.kind==='conflict'||(u.result.judgment.kind==='pending'&&u.result.claims?.some(c=>c.status==='unsupported'))));
  const active=all.filter(u=>!done.has(u.seq));
  const related=active.filter(u=>u.result.judgment.kind!=='conflict'&&u.result.judgment.action).at(-1);
  const ref=s.report?.analysis?.reviews.find(a=>a.topic===k);
  const revision=groundedRevision(s,k,active,ref,latest);
  if(!active.length&&done.has(latest.seq)){
   const fix=s.turns[done.get(latest.seq)-1];
   const proof=j.evidence[0];
   if(proof)Object.assign(revision,{quote:proof,page:proof.p});
   revision.edit='删除已撤回的说法，按发言 '+done.get(latest.seq)+' 的更正复核相关说明。';
   revision.talk=fix.result.judgment.reading;
  }
  const stale=done.has(latest.seq);
  const status=held.length?'事实待核':stale?'已更正，待复议':decision.label;
  const action=related?.result.judgment.action||'';
  const limit=j.boundary||related?.result.judgment.boundary||'';
  return {k,key:tt(s,k),all,latest,held,stale,seq:latest.seq,decision,status,...revision,
   note:stale?'此处陈述在发言 '+done.get(latest.seq)+' 已撤回，原判断仅保留在历史中。':ref?.recommendation||j.reading,
   action:stale?'':action,limit:stale||limit===action?'':limit,
   can:!held.length&&!stale&&['local','advance'].includes(decision.code)}
 })
}
function readingPages(s){
 return Object.values(s.current?.memory||{}).flatMap(m=>m.brief?.links||[]).map(x=>x.p).filter(n=>Number.isInteger(n)&&s.deck.pages[n-1]?.text);
}
function initialReading(s,p,print){
 const memo=s.current?.memory?.[p.id],brief=memo?.brief;
 if(!brief)return '';
 const calls=s.modelRecord.filter(c=>c.seat===p.id);
 const read=new Set(calls.filter(c=>['read','digest'].includes(c.kind)).flatMap(c=>c.pages||[]));
 const replies=calls.filter(c=>c.kind==='reply').length;
 const models=[...new Set(calls.map(actual))];
 return `<details class="reading-appendix" ${print?'open':''}><summary>本席研读${read.size?' '+read.size+' 页':''} · 会中判断 ${replies} 次</summary>
 ${prose('会前判断',brief.thesis)}${prose('关注点',brief.concern)}${prose('改变立场的条件',brief.criterion)}
 ${brief.links.map(l=>`<p class="fine">${onPage([l.p],print)}　${h(l.quote)}</p>`).join('')}
 <p class="fine">${h(models.join('、')||actual(memo.origin))}</p></details>`
}
function participant(s,p,i,print){
 const memory=s.current?.memory?.[p.id],change=supportBasis(s,p.id);
 const lines=s.turns.map((u,j)=>({seq:j+1,...u.result.positions.find(v=>v.id===p.id)})),last=lines.at(-1);
 const initial=s.opening.positions.find(z=>z.id===p.id),fixed=repairs(s);
 const before=x=>lines[x.seq-2]||initial;
 const moves=lines.filter(x=>moved(before(x),x));
 const voiced=memory?lines.filter(x=>x.seq>(memory.readAfter||0)&&x.issue&&x.issue!=='outside'&&x.issue!=='unassessed'):[];
 const recent=voiced.at(-1);
 const v=s.report.analysis?.viewpoints.find(a=>a.id===p.id&&a.turns.length&&!a.turns.some(n=>fixed.has(n)));
 const spoke=s.opening.next.basisMethod!=='record'&&s.opening.next.speaker===p.id||s.switches.some(t=>t.to.speaker===p.id)||
  s.turns.some(t=>t.prompt.basisMethod!=='record'&&t.prompt.speaker===p.id||t.result.next.basisMethod!=='record'&&t.result.next.speaker===p.id||t.result.reactions.some(r=>r.id===p.id));
 const weight=x=>{
 const t=s.turns[x.seq-1],k=t.prompt.topic;
 if(fixed.has(x.seq))return -1;
 return (p.focus.includes(k)?4:0)+p.influence[k]+(p.powers[k]==='consent'?2:0)+(t.prompt.basisMethod!=='record'&&t.prompt.speaker===p.id?1:0)+(['reserved','open'].includes(x.issue)?1:0)+(moves.includes(x)?1:0)
 };
 const current=lines.filter((x,i)=>!s.turns.slice(i+1).some(t=>t.prompt.topic===s.turns[i].prompt.topic));
 const evidence=[...current].reverse().sort((a,b)=>weight(b)-weight(a))[0],turn=s.turns[evidence.seq-1];
 const specific=turn.result.reactions.find(m=>m.id===p.id)?.text;
 const key=turn.prompt.topic;
 const closing=turn===s.turns.at(-1)&&turn.result.next.phase==='wrap'&&turn.result.next.speaker===p.id?turn.result.next.text:'';
 const historical=memory?(!recent?'本场未就具体建议表态':fixed.has(recent.seq)?'发言 '+recent.seq+' 已更正，待重议':
  '最近表态 · 发言 '+recent.seq+(last.seq===recent.seq?'':'　·　末轮'+(seatIssue(s.turns.at(-1).result,last)||'未表态'))):'';
 const seatOpinion=memory?(!recent?'':fixed.has(recent.seq)?'更正后尚未重新确认意见。':recent.seq===memory.updated?(v?.opinion||memory.thought):recent.reason):'';
 const opinion=memory?seatOpinion:v?.opinion||(weight(evidence)<0?'早前的陈述已撤回，仍须确认意见。':closing||(turn.result.judgment.resolves.length?evidence.reason:specific||evidence.reason));
 const trustBasis=(!memory||last.issue!=='outside')&&last.trustReason&&last.trustReason!==opinion&&last.trustReason!==p.concerns?last.trustReason:'';
 const initialConcern=[opinion,trustBasis].some(text=>text.includes(p.concerns))?'':p.concerns;
 return `<div class="perspective"><div class="identity">${roomPortrait(i,last)}<strong>${h(p.name)}</strong><span>${h(roomIdentity(p)[1]||"")}</span></div>
 <div class="stances">方案立场　${p.support!==last.support?stance(p.support)+' → ':''}${stance(last.support)}</div>
 ${change?prose('立场变化 · 发言 '+change.seq,change.reason):''}
 ${prose('授权边界',p.boundary||'未另列边界，以各项议题权限为准。')}
 ${Number.isInteger(last.trust)?`<div class="review-trust" data-id="${h(p.id)}" data-trust="${h(last.trust)}"><b>对顾问的信任　${trust(last)}</b>
 ${trustBasis?`<span>${h(trustBasis)}</span>`:''}</div>`:''}
 <div class="fine">${memory?h(historical):(spoke?'会中有模拟发言':'未直接发言，按会前档案推演')+' · '+(v?'依据发言 '+v.turns.join('、'):h(tt(s,key))+' · 发言 '+evidence.seq)}</div>
 ${memory&&!recent?prose('会前关注',memory.brief.concern):opinion===closing?prose('收场发言',opinion):opinion===p.concerns?prose('会前顾虑',opinion):`<p>${h(opinion)}</p>`}
 ${memory?prose('下次沟通',memory.brief.criterion):v?prose('下次沟通',v.talk):prose('会前顾虑',initialConcern)}
 ${moves.length?`<details ${print?'open':''}><summary>立场与信任的变化 · ${moves.length} 次</summary>${moves.map(x=>{
  const a=before(x),receipt=s.turns[x.seq-1].result.memory?.[p.id];
  const reason=[a.support!==x.support?(receipt?.positionReason||x.reason):'',a.trust!==x.trust?x.trustReason:''].filter(Boolean);
  return `<p class="fine"><b>发言 ${x.seq}${fixed.has(x.seq)?' · 已更正，见发言 '+fixed.get(x.seq):''}</b><br><span class="review-shift">${movement(a,x)}</span><br>${h([...new Set(reason)].join(' ')||x.reason)}${x.answerQuote&&a.support!==x.support?'　原话「'+h(x.answerQuote)+'」':''}</p>`
 }).join('')}</details>`:''}
 ${initialReading(s,p,print)}
 </div>`
}
function engineDetails(x){
 const t=x.tokens||{};
 const time=Number.isFinite(x.elapsedMs)?(x.elapsedMs/1000).toFixed(1)+' 秒':'';
 const counts=Number.isInteger(t.input)&&Number.isInteger(t.output)?
  '输入 '+t.input+' / 输出 '+t.output+' token'+(Number.isInteger(t.reasoning)?'（含推理 '+t.reasoning+'）':''):'';
 return [x.requested+' → '+x.actual,x.base,time,counts].filter(Boolean).join(' · ')
}
function itinerary(s){
 const seatCalls=s.modelRecord.filter(x=>x.seat);
 if(seatCalls.length){
  const total=new Set(seatCalls.filter(c=>c.kind==='read').map(c=>c.seat));
  const route=[...new Set(seatCalls.map(actual))];
  return `<div class="model-route">${total.size} 席独立研读　·　会中按议题参与　·　${h(route.join('、'))}</div>`
 }
 const route=[];
 for(const call of s.modelRecord||[]){
  const name=actual(call);
  if(name!==route.at(-1))route.push(name)
 }
 return route.length>1?'<div class="model-route">本场切换　'+h(route.join('　→　'))+'</div>':'';
}
function floorPages(s){
 return [...(s.current?.next?.refs||[]),...s.turns.flatMap(t=>(t.result.reactions||[]).flatMap(r=>(r.basis||[]).map(b=>b.p)))];
}
function report(s,print=false){
 const rows=cases(s),held=rows.flatMap(x=>x.held),ready=rows.filter(x=>x.can),a=s.report.analysis;
 const manual=s.switches.length,auto=s.turns.filter(u=>u.result.next.topic!==u.prompt.topic).length;
 const picked=s.turns.filter(u=>u.respondingTo).length;
 const accepted=s.turns.filter((u,i)=>i&&!u.manual&&!u.respondingTo&&s.turns[i-1].prompt.topic!==u.prompt.topic).length;
 const scope=s.deck.synthetic?'合成案例':'上传方案';
 const mode=s.report.engine.live?s.report.engine.actual:(s.deck.synthetic?'本地引导 · 未调用 GPT':'本地引导 · 只记录意见，不核定专业结论');
 const headline=(held.length?'有 '+held.length+' 处陈述需要回到方案核对':a?.headline|| (ready.length?ready.length===rows.length?'可按讨论范围推进，正式授权另议':'可推进 '+ready.length+' 项限定验证，'+rows.filter(x=>!x.can).map(r=>r.key).slice(0,2).join('、')+(rows.length-ready.length>2?'等':'')+'仍待确认':rows.some(x=>x.decision.code==='escalate')?'本场可以形成建议，批准仍需上提':'先把未决条件带回项目组'));
 const risk=held.length?blocker(s,rows):a?.risk||blocker(s,rows);
 const memo=a?.memo||(s.current?.next?.track&&s.current.next.phase==='wrap'?s.current.next.text:'')||'讨论了 '+rows.length+' 个议题，留下 '+s.notes.length+' 条顾问核注。'+(ready.length?'推进范围限于下列审议意见。':'没有形成可直接执行的正式授权。');
 const finalFloor=s.current?.next||s.turns.at(-1)?.result?.next;
 const track=finalFloor?.track;
 const shown=new Set(rows.map(r=>r.k));
 const unspoken=s.topics.filter(t=>!shown.has(t.id)&&(!s.discussion||s.discussion.includes(t.id)));
 const superseded=repairs(s);
 const sourceNos=[...new Set([...floorPages(s),...readingPages(s),...(track?.concerns||[]).map(v=>v.source.p),...s.notes.flatMap(n=>[n.p,...(n.opened||[])]),...s.turns.flatMap(t=>[...t.prompt.refs,...t.result.judgment.evidence.map(e=>e.p)]),...rows.map(r=>r.page)])].sort((a,b)=>a-b);
 return `<div class="recap">
 <div class="recap-hero"><div class="sup">你离场后　/　会谈复盘　·　模拟评议</div><h1>${h(headline)}</h1>
 <p>${h(memo)}</p><div class="metadata">${h(s.deck.name)}　　 ${scope} · 复盘由 ${h(mode)} 整理</div></div>
 <p class="fine disclosure">立场、信任、发言与权责均为模拟，不构成实际授权。自动提出换题 ${auto} 次，实际接续 ${accepted} 次。顾问主动换题 ${manual} 次，接续补充 ${picked} 次。${s.draft.trim()?'未提交的草稿未进入会议记录。':''}</p>
 ${itinerary(s)}
 <section><div class="sup">${h(purposeTitle(s))}　/　会谈目标</div><p class="goalout">${h(s.goal)}</p>
 ${risk?`<aside>${prose('优先处理',risk)}</aside>`:''}
 ${track?`<h2>会议结论　·　${h(track.mode==='continue'?'顾问提前结束，尚无收口意见':track.label)}</h2>
 ${prose(track.mode==='continue'?'离场时未接续的发言':'收口原话',attribution(s,finalFloor)+'　'+finalFloor.text)}
 ${(finalFloor.basis||[]).map(e=>`<blockquote>${onPage([e.p],print)}　${h(cellAddress(s.deck,e))}　${h(e.quote)}</blockquote>`).join('')}
 ${prose('判断理由',track.reason)}
 ${track.concerns.map(v=>`<div class="decision"><div class="between"><h3>${h(s.board.people.find(p=>p.id===v.owner)?.name)}　${h(v.title)}</h3>${onPage([v.source.p],print)}</div>
 ${prose(({open:'待回应',answered:'已回应',bounded:'有条件保留',stalled:'待补证'})[v.state],v.why||'会谈结束时未获回应。')}${v.quote?prose('发言 '+v.turn,'“'+v.quote+'”'):''}</div>`).join('')}`:''}
 <h2>各项局部意见</h2>${issueGrid(s,print)}
 ${rows.map(r=>{
 const names=p=>s.board.people.filter(x=>x.powers[r.k]===p).map(x=>x.name).join('、');
 return `<div class="decision"><div class="between"><h3>${h(r.key)}</h3><strong class="verdict ${r.can?'yes':''}">${h(r.status)}</strong></div>
 <p class="muted">${h(r.note)}</p>${prose('建议',r.action)}${prose('边界',r.limit)}${prose('权责',superseded.has(r.seq)?'需重新讨论。撤回不等于批准。':r.decision.why)}
 ${r.held.length?prose('待核',r.held.map(u=>'发言 '+u.seq+'　'+u.result.judgment.reading).join('\\n')):''}
 <div class="authority-row">权限要求　·　需批准　${h(names('approve')||'场外')}　·　需专业同意　${h(names('consent')||'无指定')}　·　发言 ${r.all.map(u=>u.seq).join('、')}</div></div>`}).join('')}
 ${unspoken.length?`<p class="fine">尚未讨论　${h(unspoken.map(t=>t.title).join('、'))}</p>`:''}</section>
 ${showComparison(s,print)}<section><h2>门关上之后</h2><p class="fine">${s.current?.memory&&Object.keys(s.current.memory).length?'各席观点沿用本人独立判断，复盘模型负责整理纪要。':''}${supportGuide}信任反映对顾问陈述的判断。</p><div class="views">${s.board.people.map((p,i)=>participant(s,p,i,print)).join('')}</div></section>
 <section><h2>下一次怎么谈</h2>
 ${rows.map(r=>`<div class="editline"><div class="between"><h3>${h(r.label)}</h3>${onPage([r.page],print)}</div>
 ${r.quote?`<blockquote>${h(r.quote.quote)}</blockquote>`:''}${prose('沟通',r.talk)}${prose('改页',r.edit)}
 ${companions(r).length?'<details '+(print?'open':'')+'><summary>一并核对本议题涉及的原页</summary>'+companions(r).map(e=>'<blockquote>'+onPage([e.p],print)+'　'+h(cellAddress(s.deck,e))+'　'+h(e.quote)+'</blockquote>').join('')+'</details>':''}</div>`).join('')}
 </section>
 <section><h2>核注与更正</h2><p class="fine">核注与系统裁定独立保留。已撤回的记录仍可在实录中核查。</p>
 ${s.notes.map(n=>`<div class="logline">${onPage([n.p],print)}　<b>${h(n.intent)}</b>　<small>${n.at?'发言 '+n.at+' 后':'开场'}</small><p>${h(n.text)}</p><small>当时提问　${h(n.question)}</small>${n.opened?.length?`<p class="fine">核对时另查　${onPage(n.opened,print)}　仅记录查阅范围</p>`:''}</div>`).join('')}
 ${[...superseded].map(([n,r])=>prose('已更正','发言 '+n+' 已由发言 '+r+' 处理，不再计入未决冲突。')).join('')}
 ${!s.notes.length&&!superseded.size?'<p class="muted">本场没有单列核注或撤回。</p>':''}</section>
 <section><h2>会谈实录 · ${s.turns.length} 次发言</h2>
 ${s.switches.length?`<details ${print?'open':''}><summary>顾问主动切换的提问</summary>${s.switches.map(t=>prose(t.at?'发言 '+t.at+' 后':'开场',named(s,t.before.speaker)+'　'+t.before.text+'　→　'+tt(s,t.to.topic))).join('')}</details>`:''}
 ${historyLines(s,false,false,print)}</section>
 <section><details ${print?'open':''}><summary>会议设置和模型使用记录</summary>
 <p>最高决策人　${h(named(s,s.board.highest)==='待核角色'?'场外决策':named(s,s.board.highest))}</p>
 ${s.board.people.map(p=>prose(roomIdentity(p).join(' · '),p.boundary||'未另列边界')).join('')}
 ${s.proposalBasis?prose('沙盘来源','初稿曾使用 '+s.proposalBasis.engine.actual+' 生成职能建议。实际参会人和授权以最终设置为准。'):''}
 ${s.modelRecord.map(x=>{
  const label=[x.seat?named(s,x.seat):'',x.at&&x.kind==='reply'&&x.what!=='手动转场'?'发言 '+x.at:'',({read:'会前研读',digest:'分段研读',reply:x.what==='手动转场'?'手动转场':'席位回应'})[x.kind]||x.what].filter(Boolean).join(' · ');
  const pages=x.pages?.length?'　·　材料 '+x.pages.map(n=>'P'+n).join(' '):'';
  return prose(label,x.live?engineDetails(x)+pages:actual(x))
 }).join('')}
 ${s.modelRecord.some(x=>x.live)?'<p class="fine">这里只列写入本场的成功请求。连接测试、取消和校验未通过的请求可能另行计费，以服务商账单为准。</p>':''}
 <p class="fine">材料指纹　${h(s.deck.sha)}</p></details></section>
 ${print?`<section><h2>核查页附录</h2>${sourceNos.map(n=>`<figure id="source-${n}"><h3>P${n}　${h(s.deck.pages[n-1].title)}</h3>${evimg(s.deck,n)||`<p>${h(s.deck.pages[n-1].text)}</p>`}</figure>`).join('')}</section>`:''}
 </div>`
}
export function showReport(root,s){
 root.innerHTML=`<div class="report-actions between"><div class="actions">${b('continue',ic('left')+'继续会谈','plain')}${b('rights','权责对照','plain')}</div>
 <div class="actions">${b('save',ic('save')+'保存会谈','plain')}${b('export:md','修订清单','secondary')}${b('export:html',ic('dl')+'下载离场报告','primary','id="download"')}</div></div>`+report(s)
}
export async function exportReport(s,ext){
 const stem=s.deck.name.replace(/[\\/:*?"<>|]/g,' ').slice(0,55)+' · '+(ext==='md'?'修订清单':'你离场后');
 if(ext==='html'){
  const pages=[...new Set([...floorPages(s),...readingPages(s),...s.turns.flatMap(t=>[...t.prompt.refs,...t.result.judgment.evidence.map(e=>e.p)]),...s.notes.flatMap(n=>[n.p,...(n.opened||[])]),...(s.current.next.track?.concerns||[]).map(v=>v.source.p),...cases(s).map(v=>v.page)])];
  s={...s,deck:await inlinePages(s.deck,pages)};
  const styles=[...document.styleSheets].filter(st=>st.href&&/\/(main|recap|presence|room|studio)\.css$/.test(st.href)).flatMap(st=>[...st.cssRules].map(r=>r.cssText)).join('\n');
  download(stem+'.html',`<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none';img-src data:;style-src 'unsafe-inline';base-uri 'none';form-action 'none'"><title>${h(stem)}</title><style>${styles}</style><main class="review offline">${report(s,true)}</main></html>`,'text/html;charset=utf-8')
 }else{
  download(stem+'.md',revisionList(s),'text/markdown;charset=utf-8')

 }
}


const itemView={ready:'愿意推进',reserved:'有所保留',open:'仍待确认',outside:'不涉此项',unassessed:'未评议'};

export function issueGrid(s,print=false){
 const rows=cases(s);
 if(!rows.some(r=>r.latest.result.positions.some(p=>p.issue&&p.issue!=='unassessed')))return '';
 const head=s.board.people.map(p=>`<th scope="col">${h(p.name)}<small>${h(p.title)}</small></th>`).join('');
 return `<div class="issuegrid"><div class="table-scroll"><table><thead><tr><th>本场议题</th>${head}<th>推进边界</th></tr></thead>
 <tbody>${rows.map(r=>{
 const cells=s.board.people.map(p=>{
   const z=r.latest.result.positions.find(t=>t.id===p.id);
   const state=z.issue||'unassessed',auth=p.powers[r.k];
   const tag={approve:'批准权',consent:'专业把关',advise:'建议权',inform:'知悉'}[auth];
   return `<td class="issue-${state}"><span>${h(seatIssue(r.latest.result,z)||itemView[state])}</span><small>${tag}</small></td>`
 }).join('');
 return `<tr><th scope="row">${h(r.key)}<small>发言 ${pad(r.seq)}</small></th>${cells}<td><strong>${h(r.status)}</strong></td></tr>`
 }).join('')}</tbody></table></div>
 <p class="fine">每行只看该议题最后一次回应。未征询或未表态不计为同意。愿意推进限于当时的提案，正式授权仍需另行取得。</p></div>`
}

function blocker(s,rows){
 const held=rows.find(r=>r.held.length);
 if(held)return held.key+' · 请先核对发言 '+held.held.map(t=>t.seq).join('、')+' 中尚未撤回的事实陈述。';
 if((!s.deck.synthetic||s.deck.expense)&&!s.report.analysis)return '当前只记录顾问意见与核注。请核对以下原页，再判断哪些主张可进入决策。';
 const pending=s.current?.next?.track?.concerns?.find(c=>['open','stalled'].includes(c.state));
 if(pending)return named(s,pending.owner)+' · '+pending.title+'　P'+pending.source.p;
 if(s.current?.next?.phase==='wrap'&&s.current?.next?.track?.mode==='limited')return '';
 const next=rows.find(r=>!r.stale&&r.decision.code==='escalate')||rows.find(r=>!r.stale&&!r.can);
 if(!next)return '';
 if(next.decision.code==='escalate')return '本场可以形成建议。'+next.key+'没有在场批准人，先把拟验证范围与需另报事项拆开，再交有权机构。';
 const need=k=>s.board.people.filter(p=>p.powers[next.k]===k&&['open','reserved'].includes(next.latest.result.positions.find(z=>z.id===p.id).issue));
 const req=[...need('consent'),...need('approve')];
 const target=req.length?'先与'+req.map(x=>x.name).join('、')+'核对 P'+next.page+'。':'';
 return next.key+' · '+target+(next.talk||next.decision.why)
}
function groundedRevision(s,k,active,ref,latest){
 if(ref)return {page:ref.evidence.p,label:tt(s,k),edit:ref.edit,talk:ref.nextStep,quote:ref.evidence};
 const j=latest.result.judgment;
 const candidates=[...j.evidence,...(latest.prompt.basis||[]),...active.flatMap(t=>t.result.judgment.evidence)];
 const quote=candidates[0]||null;
 const page=quote?.p||latest.prompt.refs[0];
 const relevant=s.notes.filter(n=>n.p===page&&n.topic===k).at(-1);
 let [label,edit,talk]=[tt(s,k)+' · 待复核','区分本页已有安排、顾问建议及仍待验证的假设。','对照实际业务前提，核清可讨论的范围。'];
 const meaning=latest.result.decision.code;
 const duty=s.board.people.filter(p=>p.powers[k]==='consent').map(p=>p.name).join('、');
 {
  const title=s.deck.pages[page-1].title;
  label=tt(s,k)+' · '+title.slice(0,26);
  if(j.action&&j.kind!=='conflict')edit='将“'+j.action+'”单列为顾问建议，保留原页措辞。'+(j.boundary&&j.boundary!==j.action?'另注明条件“'+j.boundary+'”。':'');
  talk=(duty?'先请'+duty:'请项目组')+'核对 P'+page+' 的适用范围，区分已获同意的内容和还在讨论的建议。'
 }
 if(relevant)edit+=' 一并核对顾问标注“'+relevant.text.slice(0,106)+'”。';
 if(meaning==='escalate')talk+=' 本场意见只供上提，另请有权机构确认。';
 if(j.kind==='conflict')talk='先撤回或查明发言 '+latest.seq+' 的冲突。'+talk;
 return {page,label,edit,talk,quote}
}


export function exportTranscript(s){
 const header=['Consulting Meeting 6.7　会谈实录 · 模拟会议','材料　'+s.deck.name,'汇报定位　'+purposeTitle(s),'目标　'+s.goal,
  '以下仅导出已提交的内容，没有请求新的推理。','已采用的模型　'+[...new Set(s.modelRecord.map(actual))].join('、'),
  '模拟观点不构成任何实际决定。'];
 const body=s.turns.map((u,i)=>{
  const t=u.prompt,j=u.result.judgment;
  return [pad(i+1)+'　'+tt(s,t.topic)+'　'+t.refs.map(n=>'P'+n).join('、')+
      (u.respondingTo?'　接续补充':u.manual?'　主动转场':''),
      attribution(s,t)+'　'+t.text,'顾问　'+u.answer,'回应处理　'+(u.result.calls?.length?u.result.calls.filter(c=>c.kind==='reply').map(c=>named(s,c.seat)+' · '+actual(c.engine)).join('、'):actual(u.result.engine)),
      ...u.result.reactions.map(r=>named(s,r.id)+'　'+r.text),
      '当时的判断　'+u.result.decision.label+'　'+u.result.decision.why,
      ...j.evidence.map(e=>'核查　P'+e.p+'　'+e.quote),
      ...j.resolves.map(n=>'更正　发言 '+n)].join('\n')
 });
 const notes=s.notes.map(n=>'P'+n.p+'　'+n.intent+'　'+n.text+(n.opened?.length?'　另查 P'+n.opened.join('、P'):''));
 download('Consulting Meeting · 会谈实录.txt',[header.join('\n'),...body,'顾问核注\n'+(notes.join('\n')||'无')].join('\n\n'),'text/plain;charset=utf-8')
}


function showComparison(s,print){
 if(!s.comparison?.items?.length)return '';
 const {at,items}=s.comparison;
 return `<section class="counterfactual"><div class="sup">权责对照　/　模拟，非本场结论</div>
 <h2>同样的建议，换一套授权</h2>
 <p class="muted">保留截至发言 ${at} 的意见，只调整以下权限。${at<s.turns.length?'后续发言未计入这次对照。':''}这项对照没有重演对话。</p>
 ${items.map(v=>{
 const t=s.turns[v.turn-1];
 const changed=v.diff.map(d=>named(s,d.id)+'　'+power[d.before]+' → '+power[d.after]).join('，');
 const fixed=repairs(s).get(v.turn);
 return `<div class="contrast-case"><div class="between"><h3>${h(tt(s,v.k))} · 发言 ${v.turn}</h3><div>${onPage(t.prompt.refs,print)}</div></div>
 ${prose('仅改变',changed)}
 ${prose('原建议',t.result.judgment.action||t.answer.slice(0,130))}<p class="contrast-strip">${h(v.before.label)}　→　<b>${h(v.after.label)}</b></p>
 ${prose('原因',v.after.why)}
 ${fixed?prose('后续更正','发言 '+fixed+' 已处理当时的事实争议，对照仅回看当时的条件。'):''}</div>`
 }).join('')}</section>`
}
function revisionList(s){
 const line=x=>String(x??'').replace(/\s+/g,' ').trim().replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/([\\*_!#[`|])/g,'\\$1');
 const rows=cases(s).sort((a,b)=>a.page-b.page);
 const out=['# '+line(s.deck.name)+' · 改页清单','',
  '汇报定位　'+purposeTitle(s),'','会谈目标　'+line(s.goal),'',
  '> 模拟评议，不构成实际授权。'+line(s.report.engine.live?s.report.engine.actual:s.deck.synthetic?'内置虚构案例 · 离线推演':'上传方案 · 本地资料引导'),
  ''];
 if(s.report?.analysis?.memo)out.push('**本场收口**　'+line(s.report.analysis.memo),'');
 const open=blocker(s,rows);
 if(open)out.push('**优先核对**　'+line(open),'');
 for(const r of rows){
  const names=p=>s.board.people.filter(x=>x.powers[r.k]===p).map(x=>x.name).join('、');
  out.push('## P'+r.page+'　'+line(r.key),'',
    '- [ ] '+line(r.edit),
    '- **讨论边界**　'+line(r.status)+'　'+line(r.limit),
    '- **会后核对**　'+line(r.talk),
    '- **权限要求**　批准权 '+line(names('approve')||'场外')+'　专业把关 '+line(names('consent')||'无指定'),
    '- **关联发言**　'+r.all.map(u=>u.seq).join('、'),'');
  if(r.quote)out.push('> 原页　'+line(r.quote.quote),'');
  for(const e of companions(r))out.push('> 同议题核对　P'+e.p+'　'+line(cellAddress(s.deck,e))+'　'+line(e.quote),'');
  for(const u of r.held)out.push('- [ ] 发言 '+u.seq+' 待核　'+line(u.result.judgment.reading),'')
 }
 if(s.notes.length){
  out.push('## 顾问核注','');
  for(const n of s.notes)out.push('- [ ] P'+n.p+'　'+line(n.intent)+'　'+line(n.text)+(n.opened?.length?'　另查 P'+n.opened.join('、P'):''),'')
 }
 const fixed=repairs(s);
 if(fixed.size){
  out.push('## 更正记录','');
  for(const [n,i]of fixed)out.push('- 发言 '+n+' 已由发言 '+i+' 更正，旧说法只保留作核查。')
 }
 return out.join('\n')+'\n'
}
