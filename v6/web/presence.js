import {esc as h,btn,stance,change,levels,icon} from './ui.js';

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
const direction=(a,b)=>Number.isInteger(a)&&Number.isInteger(b)?change(a,b):'';
// Head tilt, corner of mouth, horizontal gaze, downward gaze.
// A corrected statement can prompt a second look while trust remains low.
const poses={
 concerned:[-6,-2,-1,0], wary:[-5,-1.45,-1,0], checking:[-4,-1,0,1.8],
 questioning:[-2,-.45,1,0], reconsidering:[4,-.2,0,1.5],
 listening:[0,0,0,0], open:[0,.45,0,0], receptive:[3,1,0,0], assenting:[4,1.6,0,0]
};
function expression(z){
 if(z.signal==='overreach')return 'checking';
 if(z.signal==='limited'&&z.trust<=0)return 'reconsidering';
 if(z.trust<0)return z.trust<-1?'concerned':'wary';
 if(z.trust>0){
  // A trusted speaker can still be advocating a proposal this seat questions.
  if(z.issue==='reserved'||z.support<0)return 'questioning';
  if(z.issue==='outside'||z.signal==='unchanged')return z.support>0?'open':'listening';
  if(z.support===0)return 'reconsidering';
  return z.trust>1&&z.support===2?'assenting':'receptive'
 }
 return z.support<0?'questioning':z.support>0?'open':'listening'
}
const hair=[
 'M10 22Q6 7 19 5Q32 2 37 13L35 22L32 14Q24 16 15 12Z',
 'M9 29Q3 6 20 4Q39 1 38 28L39 36L31 33L34 20Q27 18 21 11Q18 17 11 20L15 34L7 36Z',
 'M10 22L8 11Q10 6 16 5L14 3Q32 1 38 10L35 22L33 14L24 12L13 14Z',
 'M10 22Q6 12 13 9Q15 2 24 5Q37 4 36 21L31 12L27 15L25 12L14 13Z'
];
// Original miniature portraits. The silhouette stays fixed across turns.
// Small changes in brow, gaze and mouth remain visible with motion disabled.
export function portrait(i,z){
 const mood=expression(z),[tilt,v,gaze,lower]=poses[mood];
 const glasses=i%3===0?'<path d="M11 20H20Q21 26 16 26Q11 26 11 20M25 20H34Q34 26 29 26Q24 26 25 20M20 21Q22.5 19 25 21" stroke-width="1.25"/>':'';
 const brow=v<-.5?'M13 16L19 18M26 17Q29 14 32 16':v>.5?'M13 17Q16 15 19 16M26 16Q29 15 32 17':'M13 17L19 16M26 16L32 17';
 return `<span class="face portrait-wrap f${i%5}" aria-hidden="true"><svg class="portrait" viewBox="0 0 45 45" data-expression="${mood}">
 <path fill="currentColor" opacity=".86" d="M0 48Q6 35 18 34H27Q39 35 45 48"/>
 <path fill="#fffdf7" d="M15 35L22 44L30 35L27 29H18Z"/>
 <g transform="rotate(${tilt} 22 28)" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
 <path fill="#fffdf7" d="M10 20Q7 8 22 7Q37 7 35 20Q39 20 34 26Q31 35 23 36Q14 35 11 26Q6 20 10 20Z"/>
 <path fill="currentColor" d="${hair[i%4]}"/>
 <g fill="none"><path d="${brow}" stroke-width="2"/><path d="M22 22L21 26L23 26" opacity=".66"/>
 <path d="M18 30Q22 ${30+v*2} 27 30" stroke-width="1.9"/>${glasses}</g>
 <g fill="currentColor" stroke="none"><circle cx="${16+gaze}" cy="${21.7+lower}" r="1.65"/><circle cx="${29+gaze}" cy="${21.7+lower}" r="1.65"/></g></g></svg></span>`
}
const shortTitle=t=>({'首席财务官':'CFO','首席技术官':'CTO','首席执行官':'CEO','首席信息官':'CIO'})[t]||t;
export function seat(p,i,z,old,active,animate){
 const t=direction(old.trust,z.trust),s=change(old.support,z.support);
 const motion=animate&&(t||s)?((t||s)==='↗'?' nod':' consider'):'';
 const description=[...new Set([p.name,p.title,levels[z.support+2],trust(z),z.cue,z.reason,z.trustReason])].filter(Boolean).join(' · ');
 return btn('person:'+p.id,portrait(i,z)+`<span class="seat-summary"><strong>${h(p.name)}<em>${h(shortTitle(p.title))}</em></strong>
 <small>${s}${stance(z.support)}</small><small class="seat-trust">${t}${trust(z)}</small></span>`,
 'seat'+(active?' talking':'')+motion,`data-id="${h(p.id)}" data-support="${h(z.support)}" data-trust="${h(z.trust)}" data-expression="${expression(z)}" title="${h(p.name)} · ${h(p.title)} · 查看判断依据" aria-label="${h(description)}"`)
}
export function speakerLine(p,i,z){
 return `${portrait(i,z)}<div class="speaker-info"><div><strong>${h(p.name)}</strong><span>${h(p.title)}</span></div>${z.cue?`<small class="speaker-cue">${h(z.cue)}</small>`:''}</div>`
}
export function inspectSeats(seats,board,positions,speaker,past,repliedTo){
 const line=document.querySelector('#seatConcern');
 const changes=positions.filter(z=>moved(past.find(a=>a.id===z.id),z));
 const first=changes.find(z=>z.id===repliedTo)||changes.find(z=>z.id===speaker)||changes[0];
 const selected=first?.id||speaker;
 function show(id){
  const p=board.people.find(x=>x.id===id),z=positions.find(x=>x.id===id);
  const changed=changes.includes(z);
  const why=changed&&z.trust!==past.find(a=>a.id===id).trust?z.trustReason:'';
  const detail=why||z.reason||p.concerns;
  const label=changed&&z.cue?z.cue:detail===p.concerns?'关切':'当前判断';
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
