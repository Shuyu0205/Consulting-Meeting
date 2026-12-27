// Browser holds the private meeting state. Each call is independently authorized
// by the site. Only published turns are shared with the other seats.
export function sourceIndex(pages){
 const entries=[];
 for(const page of pages){
  const lines=page.text.match(/[^。！？；\n]{1,240}[。！？；]?/gu)||[];
  let i=0;
  for(const s of lines)if(s.trim())entries.push({key:'P'+page.p+'.'+(++i),p:page.p,quote:s.trim()});
 }
 return entries;
}
function batches(index){
 const groups=[];let part=[],n=0;
 for(const a of index){
  if(n+a.quote.length>14500){groups.push(part);part=[];n=0}
  n+=a.quote.length;part.push(a);
 }
 if(part.length)groups.push(part);
 return groups;
}
export const workloadFor=s=>2+s.board.people.length*(2+batches(s.index||sourceIndex(s.pages)).length);
const mapText=xs=>Object.fromEntries(xs.map(x=>[x.key,x.quote]));
function words(s){
 const text=s.toLowerCase().replace(/\s/g,'');
 return new Set(Array.from(text,(_,i)=>text.slice(i,i+2)));
}
function windowOf(index,query,pins,limit=8500){
 const w=words(query);
 const top=index.map((a,i)=>{
  let score=pins.includes(a.key)?10000:0;
  for(const k of words(a.quote))if(w.has(k))score++;
  return {i,score};
 }).sort((a,b)=>b.score-a.score);
 const chosen=new Set();
 let n=0;
 for(const {i} of top){
  if(n>limit||chosen.size>=140)break;
  for(const j of [i,i-1,i+1])if(index[j]&&!chosen.has(j)){chosen.add(j);n+=index[j].quote.length}
 }
 return index.filter((_,i)=>chosen.has(i));
}
const bounds=x=>Math.min(2,Math.max(-2,x));
export async function deliberate(setup,results,memory,body,run,job){
 const start=Date.now();
 const {pages,board,goal,purpose,outcome,constraint,totalMinutes,openingMinutes}=setup;
 const {answer,seq,replyTo,lane,page,pickup,asideSeat,heardAside}=body;
 const opening=seq===1,old=results.at(-1),index=setup.index||sourceIndex(pages),all=batches(index);
 const previous=old?.decision;
 const plan={定位:({planning:"规划方向",alignment:"方案取舍",review:"评审准备"})[purpose]||purpose,目标:goal,前提:constraint,期望意见:outcome,会期:totalMinutes,自由陈述:openingMinutes};
 const history=results.slice(-5).map((r,i,rows)=>({
  轮次:r.seq,顾问:r.answer,取舍:r.decision?.current,发言人:r.speaker,发言:r.text,补充:r.reactions.filter(x=>x.kind!=='interrupt'||(rows[i+1]||body).heardAside).map(x=>[x.id,x.text])
 }));
 const receipts=[],next=structuredClone(memory||{}),ids=board.people.map(p=>p.id);
 const refs=keys=>index.filter(a=>keys.includes(a.key));
 const pub=new Set(history.flatMap(r=>[r.发言人,...r.补充.map(x=>x[0])]).filter(Boolean));
 const chair=board.highest;
 const table={主持:chair,席位:board.people.map(p=>[p.id,p.title]),关系:board.relations};
 job.total=2+ids.length*2+(opening?ids.length*all.length:0);job.completed=0;
 async function ask(phase,seat,input){
  job.stage={host:'主持席梳理意见与未决事项',plan:'定位本轮取舍',read:'各席独立研读全案',seat:'各席形成独立意见',check:'核对原文、前提和权限'}[phase];
  const {value,meta}=await run(phase,seat,input);
  receipts.push(meta);job.completed++;
  return value;
 }
 const focus=windowOf(index,[goal,outcome,answer,previous?.current,old?.agenda?.focus,old?.text].join(' '),index.filter(x=>x.p===page).slice(0,5).map(a=>a.key),12000);
 const decision=await ask('plan','',{会前:plan,材料:mapText(focus),历史:history,主持引入:old?.agenda?.focus,上轮仍有效:previous?.continuing,当轮:{answer,lane,asideSeat,replyTo,pickup}});
 const {topic,current}=decision;
 const requested=!!(decision.closing&&decision.endQuote?.trim()&&answer.includes(decision.endQuote));
 const audit=[];
 const frame={顾问:answer,谈话对象:asideSeat||'全席',回应插问:lane==='aside',选择:decision,前次:previous?.current};
 const positions=[],pool=[];
 // Limit concurrency on larger tables. No candidate sees a peer's private opinion.
 let cursor=0;
 const queue=async fn=>{cursor=0;await Promise.all(ids.slice(0,3).map(async()=>{while(cursor<ids.length)await fn(board.people[cursor++])}))};
 if(opening)await queue(async person=>{
  const id=person.id;
  for(const piece of all)next[id]=await ask('read',id,{会前:plan,开场:answer,本职:person,关系:table,此前研读:next[id],本段:mapText(piece)});
 });
 const opinions={};
 await queue(async person=>{
  const id=person.id,prev=old?.positions.find(z=>z.id===id)||{id,support:person.support,trust:0,issue:'unassessed'};
  const relevant=windowOf(index,[current,answer,person.concerns].join(' '),[...decision.anchors,...(next[id]?.refs||[])]);
  const input={会谈目标:plan,当轮:frame,本席:person,组织:table,前次本席意见:prev,会前看法可修正:next[id],已公开讨论:history,可查原文:mapText(relevant)};
  opinions[id]={prev,v:await ask('seat',id,input)};
 });
 await queue(async person=>{
  const id=person.id,{prev,v}=opinions[id];
  const evidence=windowOf(index,[v.text,v.reason,current,answer].join(' '),[...v.refs,...decision.anchors]);
  const check=await ask('check',id,{本职:person,反馈目标:plan,当轮:frame,待核本席:v,上轮本席:prev,已公开讨论:history,从全案重找的原文:mapText(evidence)});
  const basis=refs(check.evidence).filter(a=>evidence.includes(a));
  const pagesUsed=[...new Set(basis.map(x=>x.p))];
  const flags=rejects(check,basis);
  const valid=!flags.length;
  const origin=!!v.answerQuote.trim()&&answer.includes(v.answerQuote);
  let z={...prev,assessed:false};
  if(valid&&check.position&&v.issue!=='outside'){
   const trust=origin&&v.trustReason?{增加:1,受损:-1,保持:0}[v.trust]:0;
   const support=origin?{更支持:1,更质疑:-1,保持:0}[v.support]:0;
   z={id,assessed:true,refs:pagesUsed,trust:bounds(prev.trust+trust),support:bounds(prev.support+support),issue:v.issue,reason:v.reason,trustReason:v.trustReason,answerQuote:origin?v.answerQuote:''};
   if(pub.has(v.target)&&v.target!==id){
    const heard=history.flatMap(r=>[[r.发言人,r.发言],...r.补充]).findLast(x=>x[0]===v.target);
    if(heard)z.influencedBy={role:board.people.find(p=>p.id===v.target)?.title,text:heard[1],refs:[]};
   }
  }
  positions.push(z);
  const unique=!results.some(r=>r.text===v.text||r.reactions.some(x=>x.text===v.text));
  const usable=valid&&check.position&&unique&&v.text.trim()&&v.action!=='听取'&&!['重复','空泛','听取'].includes(check.contribution)&&check.missing.trim();
  const listening=v.action==='听取'||check.contribution==='听取';
  audit.push({id,state:usable?'eligible':listening?'listen':flags.length?'rejected':'spent',flags:listening?[]:flags,contribution:check.contribution});
  if(!usable)return;
  const target=v.target==='@all'||(pub.has(v.target)&&v.target!==id)?v.target:'@advisor';
  const score=({'新障碍':5,'取舍主张':4,'未回应的条件':4,'确认边界':3,'独立补充':2}[check.contribution]||0)
   +(check.role==='主责'?2:0)+(person.focus.includes(topic)?1:0)+(id===asideSeat?2:0)+(decision.closing&&v.action==='收束'?5:0);
  pool.push({id,contribution:check.contribution,text:v.text,score,hint:v.hint,basis,refs:pagesUsed,link:{target,kind:v.action},reason:check.reason+' '+check.missing});
 });
 const sort=(a,b)=>ids.indexOf(a.id)-ids.indexOf(b.id);
 positions.sort(sort);
 pool.sort((a,b)=>b.score-a.score||a.id.localeCompare(b.id));
 const moderator=board.people.find(p=>p.id===chair);
 const options=pool.map(x=>({id:x.id,text:x.text,action:x.link.kind,value:x.contribution,reason:x.reason,refs:x.basis.map(a=>a.key)}));
 const currentPages=windowOf(index,[current,goal,outcome,answer,old?.agenda?.focus].join(' '),[...decision.anchors,...(next[chair]?.refs||[])],5200);
 const agenda=await ask('host',chair,{委托:plan,主持席:moderator,本人研读:next[chair],组织:table,轮次:seq,公开发言:history,本轮:frame,上一项:old?.agenda?.focus,顾问明确散会:requested,候选:options,本轮已证实可引用的顾问原话:answer,原页:mapText(currentPages),页目:pages.map(x=>[x.p,x.text.split('\n')[0].slice(0,66)])});
 const selected=id=>pool.find(z=>z.id===id);
 let lead=null,ended=requested,transfer=false;
 const reactions=[];
 const canClose=agenda.move==='闭会'&&(requested||agenda.met)&&lane!=='aside';
 const wantBridge=canClose||(!requested&&['转题','承接'].includes(agenda.move));
 let hostFailure=false;
 if(wantBridge&&agenda.bridge.trim()){
  const evidence=windowOf(index,[agenda.bridge,agenda.focus,current,goal].join(' '),[...agenda.refs,...decision.anchors],6500);
  const v={text:agenda.bridge,action:agenda.move,refs:agenda.refs,reason:agenda.why};
  job.total++;
  const review=await ask('check',chair,{本职:moderator,反馈目标:plan,当轮:{...frame,主持动作:agenda.move,衔接选择:agenda.focus},待核本席:v,上轮本席:old?.positions.find(p=>p.id===chair),已公开讨论:history,从全案重找的原文:mapText(evidence)});
  const basis=refs(review.evidence).filter(a=>evidence.includes(a));
  const flags=rejects(review,basis);
  // Closing reports the outcome. It need not introduce a new obstacle.
  const summary=canClose&&review.contribution==='确认边界'&&review.reason.trim();
  if(!summary&&(['重复','空泛','听取'].includes(review.contribution)||!review.missing.trim()||results.some(r=>r.text===agenda.bridge)))flags.push('没有新贡献');
  audit.push({id:chair,host:true,state:flags.length?'rejected':'eligible',flags,contribution:review.contribution});
  if(!flags.length){
   lead={id:chair,text:agenda.bridge,basis,refs:[...new Set(basis.map(z=>z.p))],reason:review.reason,link:{target:canClose?'@all':'@advisor',kind:agenda.move}};
   transfer=agenda.move==='转题';ended=canClose||requested;
  }else hostFailure=true;
 }
 if(!lead&&!requested&&!canClose&&agenda.move!=='暂缓'){
  lead=selected(agenda.pick)||pool.find(x=>x.link.kind!=='插问')||pool[0];
  if(lead){
   const extra=selected(agenda.addition),side=selected(agenda.interrupt);
   if(extra&&extra!==lead&&['支持','解释','补充','调和','反对'].includes(extra.link.kind)&&extra.text!==lead.text)reactions.push({...extra,kind:'supplement'});
   if(side&&side!==lead&&side.link.kind==='插问'&&side.text!==lead.text&&lane!=='aside'&&lead.link.kind!=='收束')reactions.push({...side,kind:'interrupt'});
  }
 }
 const blocked=hostFailure||(canClose&&!lead)||audit.some(x=>x.state==='rejected');
 const state=ended?'ended':transfer?'transition':lead?'discuss':blocked?'withheld':'listening';
 const wrap=ended||lead?.link.kind==='收束';
 const note=ended?(requested?'顾问明确结束本次征询。':'本次目标所需的反馈已收集，遗留事项留待会后。'):blocked?'部分意见未通过核验，未形成可公开的新发言。':'没有新的合格意见，未推定共识。';
 const row={seq,lane,answer,page,replyTo,asideSeat,heardAside,pickup,model:'remote',modelName:receipts.find(x=>x.seat===lead?.id&&x.phase==='seat')?.actual||receipts[0].actual,
  topic,state,notes:agenda.notes,audit,advisorClosing:requested,agenda:{focus:transfer?agenda.focus:current,move:state},phase:wrap?'wrap':'discuss',kind:lead?'floor':ended?'closed':blocked?'blocked':'listen',
  speaker:lead?.id||'',text:lead?.text||'',basis:lead?.basis||[],refs:lead?.refs||[],link:lead?.link,hint:lead?.hint,
  reason:lead?.reason||note,positions,reactions,
  decision:{track:decision.track,current,change:decision.change,status:'仅收反馈',continuing:decision.conditions,anchors:refs(decision.anchors),requestedClose:requested,previousChoice:previous?.current,acknowledged:decision.retired,delta:decision.delta&&answer.includes(decision.delta)?decision.delta:'',unknowns:decision.unknowns},
  seconds:(Date.now()-start)/1000,inference:receipts};
 if(row.state==='ended'&&row.speaker&&row.link?.kind==='闭会'){
  if(!row.notes.some(n=>n.group==='actions'&&n.n===seq&&n.id===row.speaker))row.notes.push({group:'actions',n:seq,id:row.speaker,quote:row.text});
 }
 if(lane==='aside'){
  const was=results.find(r=>r.seq===replyTo);
  row.resume={kind:ended?'closed':lead?.id===was?.speaker?(wrap?'closed':'reframe'):'continue',text:row.text};
 }
 return {row,memory:next};
}

function rejects(v,basis){
 const labels={facts:'事实',choice:'当前取舍',conditions:'成立条件',authority:'会议权限',complete:'完整性',position:'立场依据',fits:'审议目标'};
 const flags=Object.keys(labels).filter(k=>!v[k]).map(k=>labels[k]);
 if(!basis.length)flags.push('缺直接原文');
 if(v.role==='无关')flags.push('职责不相关');
 return flags;
}
