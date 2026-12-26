import {esc as h,levels,icon} from './ui.js';

// A silent seat is neither agreeing nor declaring the topic irrelevant.
export function seatIssue(result,z){
 if(z?.issue!=='outside'||!result?.calls?.length)return '';
 return result.calls.some(c=>c.seat===z.id&&c.kind==='reply')?'未表态':'未征询'
}

export const supportGuide='项目支持指对当前方案（含会中实质调整）的态度。愿意继续验证、认可原案和批准实施须分别判断。';
export function supportBasis(s,id){
 for(let i=s.turns.length-1;i>=0;i--){
  const t=s.turns[i],before=(i?s.turns[i-1].result:s.opening).positions.find(v=>v.id===id);
  const now=t.result.positions.find(v=>v.id===id);
  if(!now||!before||now.support===before.support)continue;
  const fixed=s.turns.findIndex(u=>u.result.judgment.resolves.includes(i+1));
  const reason=t.result.memory?.[id]?.positionReason||now.reason;
  return {seq:i+1,topic:t.prompt.topic,reason:fixed<0?reason:'原依据已在发言 '+(fixed+1)+' 中更正，待重议。'}
 }
 return null
}

// Support concerns the proposal. Trust concerns the consultant's statements.
// Older meetings have no trust data, so never infer it from support.
const labels=['信任受损','仍有疑虑','信任待定','初步信任','较为信任'];
export const trust=z=>Number.isInteger(z?.trust)?labels[z.trust+2]||'未记录':'未记录';
export const moved=(a,z)=>a.support!==z.support||
 (Number.isInteger(a.trust)&&Number.isInteger(z.trust)&&a.trust!==z.trust);
export function movement(a,z){
 const stanceText=a.support===z.support?'':levels[a.support+2]+' → '+levels[z.support+2];
 const trustText=trust(a)===trust(z)?'':trust(a)+' → '+trust(z);
 return [stanceText,trustText].filter(Boolean).join('　·　')
}
export function speakerLine(p,z,identity){
 return `<div class="speaker-info"><div><strong>${h(p.name)}</strong><span>${h(identity[1]||"")}</span></div>${z.cue?`<small class="speaker-cue">${h(z.cue)}</small>`:''}</div>`
}
export function inspectSeats(seats,board,positions,speaker,past,repliedTo,current){
 const line=document.querySelector('#seatConcern');
 const changes=positions.filter(z=>moved(past.find(a=>a.id===z.id),z));
 const first=changes.find(z=>z.support!==past.find(a=>a.id===z.id)?.support)||changes.find(z=>z.id===repliedTo)||changes.find(z=>z.id===speaker)||changes[0];
 const selected=first?.id||speaker;
 function show(id){
  const p=board.people.find(x=>x.id===id),z=positions.find(x=>x.id===id);
  const prior=past.find(a=>a.id===id),memo=current?.memory?.[id];
  const changed=changes.includes(z),shifted=prior&&z.support!==prior.support;
  const old=memo&&!current?.calls?.some(c=>c.seat===id);
  const why=shifted?(memo?.positionReason||z.reason):changed&&z.trust!==prior.trust?z.trustReason:'';
  const detail=why||z.reason||p.concerns;
  const label=shifted?'项目'+levels[prior.support+2]+' → '+levels[z.support+2]:old?'沿用判断':changed&&z.cue?z.cue:detail===p.concerns?'关切':'当前判断';
  line.dataset.act='person:'+id;
  line.title=[p.title,z.cue,detail].filter(Boolean).join(' · ');
  line.innerHTML=`<b>${h(p.name)} · ${h(label)}</b><span>${h(detail)}</span>${icon('next',13)}`
 }
 for(const seat of seats.querySelectorAll('.seat')){
  seat.onmouseenter=seat.onfocus=()=>show(seat.dataset.id);
 }
 seats.parentElement.onmouseleave=()=>show(seats.querySelector('.seat:focus')?.dataset.id||selected);
 seats.parentElement.onfocusout=e=>{if(!seats.parentElement.contains(e.relatedTarget))show(selected)};
 show(selected)
}

// Local editorial cues only. No request, storage, or change to a participant's
// position. Incomplete speech and IME composition are intentionally ignored.
function draftDirection(text,prompt,person){
 const segment=text.slice(-220);
 const refs=[...segment.matchAll(/(?:\b[Pp]\.?\s*(\d{1,3})|第\s*(\d{1,3})\s*页)/gu)].map(m=>Number(m[1]||m[2]));
 const cited=refs.find(n=>prompt.refs.includes(n));
 if(/更正|刚才.*说错|收回|撤回|口误|改口/.test(segment))return '提到更正，记得说清撤回哪一项。';
 if(/请问|(?:^|[。！？])能否|是否方便|您指的|您是说|[？?]$/.test(segment))return '在澄清前提，可点明它会改变哪项判断。';
 if(/未批|不承诺|不(?:做|作)承诺|不(?:能|可|敢|作|做|宜)?保证|没法保证|无法保证|尚未|待确认|另报|还需|暂不|先不|有待/.test(segment))return '已说明保留，哪项决定今天仍能做？';
 if(/一定能|确保完成|百分之百|保证|包在|肯定会|不会有任何/.test(segment))return '听起来像承诺，依据和授权都够吗？';
 if(/案例|其他集团|另一家|同业|同行|上个项目|有家|类似项目/.test(segment))return '用案例作参照，哪些条件在这里也成立？';
 if(cited)return '提到对方所据的 P'+cited+'，核对原文与推论的界线。';
 if(refs.length)return '引用了其他页面，可说明与本页的联系。';
 if(/试行|先.{1,12}再|验证|有条件|复核|仅限|只做/.test(segment))return '谈到验证条件，什么结果会改变建议？';
 if(/赋能|协同推进|高度重视|全力支持|闭环|完全同意|充分沟通/.test(segment))return '对方还可能追问「'+person.concerns.slice(0,16)+(person.concerns.length>16?'…':'')+'」';
 return '回看「'+person.concerns.slice(0,16)+(person.concerns.length>16?'…':'')+'」'
}
export function preview(prompt,person){
 const el=document.querySelector('#draftPreview');
 let timer,previous='';
 return (draft,composing,finalSpeech=false)=>{
  if(!el||!el.isConnected||composing)return;
  const stops=[...draft.matchAll(/[。！？!?；;\n]+/gu)];
  const end=stop=>stop?stop.index+stop[0].length:0;
  const segment=(finalSpeech?draft:draft.slice(end(stops.at(-2)),end(stops.at(-1)))).trim();
  if(segment===previous)return;
  previous=segment;clearTimeout(timer);
  if(segment.replace(/[\s，。！？!?；;、]/g,'').length<3){el.hidden=true;el.textContent='';return}
  timer=setTimeout(()=>{
   if(!el.isConnected)return;
   el.textContent='本机草稿 · '+person.name.slice(0,5)+'　'+draftDirection(segment,prompt,person);
   el.hidden=false
  },480)
 }
}
