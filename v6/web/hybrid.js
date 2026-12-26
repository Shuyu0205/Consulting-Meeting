import {room} from './room.js';
import {esc as h} from './ui.js';

const el=id=>document.getElementById(id);
const scenes=el('case'), form=el('next'), draft=el('answer');
const statusNames={open:'待回应',resolved:'已回应',todo:'留作修订',reserved:'保留意见'};
const views={open:'仍待核实',reserved:'保留意见',ready:'认可该项意见',outside:'暂无意见'};
let catalogue, session, lines=[],cursor=0,page=1,focus='',busy=false;
async function call(path,value){
 const response=await fetch('/v69-api/'+path,value?{
   method:'POST',headers:{'Content-Type':'application/json','X-Contra':'69'},
   body:JSON.stringify(value)}:{});
 if(!response.ok) throw Error('未完成核验，已保留本次发言和历史。');
 return response.json();
}
const role=k=>session.board.people.find(p=>p.id===k)?.title||'会谈记录';
const active=()=>lines[cursor-1]?.result;
function positions(){
 return active()?.positions || session.board.people.map(p=>({...p,trust:0,issue:'outside'}));
}
function statement(){
 const row=active(),assessed=row?.heard.includes(focus);
 const p=session.board.people.find(q=>q.id===focus),now=positions().find(z=>z.id===focus);
 el('position').innerHTML='<b>'+h(p.title)+'</b>　'+
   (row?(assessed?h(views[now.issue]):'未征询 · 保留原判断'):'会前关注')+
   '<p>'+h(assessed?now.reason:p.interests)+'</p><span class="muted">点击席位查看各自依据　·　信任与支持均为模拟</span>';
}
function pages(){
 const src=session.pages[page-1].text;
 const spans=(active()?.basis||[]).filter(x=>x.p===page).map(x=>x.quote);
 const parts=[];
 let i=0;
 while(i<src.length){
   const found=spans.map(s=>({s,n:src.indexOf(s,i)})).filter(x=>x.n>=0 && x.s).sort((a,b)=>a.n-b.n)[0];
   if(!found){parts.push(h(src.slice(i)));break}
   parts.push(h(src.slice(i,found.n))+'<mark>'+h(found.s)+'</mark>');
   i=found.n+found.s.length;
 }
 el('pages').innerHTML=session.pages.map((p,j)=>'<button data-p="'+p.p+'" class="'+
    (page===p.p?'current':active()?.pageRefs.includes(p.p)?'ref':'')+'">P'+p.p+'</button>').join('');
 el('content').innerHTML=parts.join('');
}
function render(){
 const row=active(), speaker=row?.speaker;
 focus=speaker||session.board.highest||session.board.people[0].id;
 // The board chair has no approval rights in this feedback-only view.
 el('room').innerHTML=room({board:{...session.board,highest:''},positions:positions(),
    past:lines[cursor-2]?.result.positions,ask:{speaker,topic:row?.topic||'value'},animate:!!row});
 el('record').innerHTML=row?
    '<div class="lastline"><strong>顾问</strong>　'+h(lines[cursor-1].line.answer)+'</div>'+
    (speaker?'<b>'+h(role(speaker))+'</b>　<span class="muted">'+(row.phase==='wrap'?'本席反馈收束':'会中意见')+
    '</span><p>'+h(row.text)+'</p>':'<b>仅作记录</b><p>本次没有通过核验的发言，未形成领导意见。</p>')+
    '<div class="muted">本轮独立判断　'+row.heard.map(k=>h(role(k))).join('、')+'　·　无审批</div>':
    '<b>本次汇报</b><p>'+h(session.goal)+'</p>';
 el('issues').innerHTML=(row?.issues||[]).map(o=>'<div class="event"><strong>'+h(statusNames[o.status])+
    '　·　'+h(role(o.owner))+'</strong><p>'+h(o.condition)+'</p></div>').join('')||'<p class="muted">将随实际发言记录。</p>';
 if(row?.auditNote){
   const notice=document.createElement('div');
   notice.className='judgment';
   notice.textContent=row.auditNote;
   el('record').appendChild(notice);
 }
 const next=session.script[cursor],end=!catalogue.free&&!next;
 draft.hidden=end;
 draft.value=lines[cursor]?.line.answer||next?.answer||'';
 draft.readOnly=!catalogue.free||cursor<lines.length;
 el('label').textContent=end?'已读完本段固定输入':catalogue.free?'顾问发言':'顾问发言 · 固定输入';
 el('back').disabled=!cursor;
 el('submit').textContent=end?'从头回看':catalogue.free?'发言':catalogue.replay?'回放这次回应':'提交这次发言';
 el('minutes').querySelector('div').innerHTML=lines.slice(0,cursor).map(({line,result})=>
   '<div class="event"><b>顾问</b><p>'+h(line.answer)+'</p><b>'+h(role(result.speaker))+'</b><p>'+h(result.text)+'</p></div>').join('');
 page=row?.pageRefs[0]||next?.page||1;
 pages();statement();
}
async function task(fn){
 if(busy)return;
 busy=true; scenes.disabled=true;el('submit').disabled=true;
 el('status').textContent='正在核对…';
 try{await fn();el('status').textContent='';}
 catch(err){el('status').textContent='无法完成，未自动改用其他模型。';}
 finally{scenes.disabled=false;busy=false;el('submit').disabled=false}
}
async function begin(){
 session=await call('begin',{case:scenes.value});cursor=0;lines=[];
 if(catalogue.replay)el('mode').textContent=(catalogue.cases.find(s=>s.id===scenes.value).note||'首测复演')+' · 仅回放，不产生新费用';
 render();
}
scenes.onchange=()=>task(begin);
el('back').onclick=()=>{if(!busy&&cursor){cursor--;render()}};
el('pages').onclick=e=>{if(e.target.dataset.p){page=+e.target.dataset.p;pages()}};
el('room').onclick=e=>{const k=e.target.closest('[data-id]')?.dataset.id;if(k){focus=k;statement()}};
form.onsubmit=e=>{
 e.preventDefault();task(async()=>{
  if(!catalogue.free&&!session.script[cursor]){cursor=0;render();return}
  if(!lines[cursor]){
   const line=catalogue.free?{page,answer:draft.value}:session.script[cursor];
   const result=await call('respond',{session:session.session,seq:cursor+1,...line});
   lines.push({line,result});
  }
  cursor++;render();
 })
};
task(async()=>{
 catalogue=await call('catalog');
 el('origin').textContent=(catalogue.replay?'已录制 · ':'实时 · ')+catalogue.model;
 el('mode').textContent=catalogue.replay?'首测复演 · 虚构材料 · 无新推理或计费':'虚构规划 · 独立推理';
 scenes.innerHTML=catalogue.cases.map(c=>'<option value="'+h(c.id)+'">'+h(c.title)+'</option>').join('');
 await begin();
});
