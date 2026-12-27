/* Single-user, in-memory permission. Never copy capabilities into saved meetings. */
import {api} from './ui.js';
export const signature=m=>JSON.stringify([m.provider,m.base,m.credential,m.model]);
export function service(m){
 if(!m||m.provider==='demo')return '本地';
 if(m.provider==='openai')return 'OpenAI';
 try{return new URL(m.base).host}catch{return '兼容服务'}
}
export const lastUsed=s=>s.modelRecord?.at(-1)||s.current?.engine||null;
export const actual=m=>m?.live?service(m)+' / '+m.actual:'本地引导';
export const sameRoute=(m,last)=>!!last?.live&&last.provider===m.provider&&last.base===m.base&&last.requested===m.model;
export const purposeTitle=s=>s.purpose==='planning'?'规划方案汇报':s.purpose==='design'?'详细设计汇报':'未指定汇报定位';
export const roleOverride=(s,id)=>s.engine.provider!=='demo'&&Object.hasOwn(s.seatModels||{},id)?s.seatModels[id]:null;
export const assigned=(s,id)=>roleOverride(s,id)||s.engine;
export const seats=s=>s.engine.provider==='demo'?{}:Object.fromEntries(
 s.board.people.filter(p=>roleOverride(s,p.id)).map(p=>[p.id,{...s.seatModels[p.id]}]));
export const seatLast=(s,id)=>s.modelRecord?.findLast(e=>e.seat===id)||s.current?.memory?.[id]?.origin||null;
export const allTargets=s=>JSON.stringify([signature(s.engine),Object.entries(seats(s)).map(([id,m])=>[id,signature(m)]).sort()]);
export function destinations(s){
 const plan=new Map([[signature(s.engine),{model:s.engine,main:true,names:[]}]]);
 for(const p of s.board.people){
  const model=assigned(s,p.id),key=signature(model);
  if(!plan.has(key))plan.set(key,{model,main:false,names:[]});
  plan.get(key).names.push(p.name||p.title||'待命名席位')
 }
 return [...plan.values()]
}
export function pending(s){
 const last=lastUsed(s);
 if(!last)return false;
 const m=s.engine;
 return last.provider!==m.provider||!!last.live&&(!sameRoute(m,last)||!s.pinned);
}
export function useModel(s,m,id=''){
 if(id){
  if(s.engine.provider==='demo'||m?.provider==='demo'||!s.board.people.some(p=>p.id===id))throw Error('请先核对会议模型和席位。');
  s.seatModels={...(s.seatModels||{})};
  if(!m)delete s.seatModels[id];
  else s.seatModels[id]={...m};
 }else{
  if(signature(s.engine)===signature(m))return false;
  if(m.provider==='demo'&&s.current)throw Error('会中仅可切换外部模型。新会谈可选择本地方式。');
  s.engine={...m};
  if(m.provider==='demo')s.seatModels={};
  // Historical snapshots remain on their original calls.
  s.pinned='';
 }
 s.permissions=false;
 return true;
}
export function rememberUse(s,meta,what,calls){
 const at=s.turns.length,when=Date.now();
 if(calls?.length){
  for(const call of calls){
   const {seat,engine,kind,pages}=call;
   if(!engine)continue;
   // A dedicated seat's actual model must never pin a different meeting target.
   if(sameRoute(s.engine,engine)&&(!seat||signature(assigned(s,seat))===signature(s.engine)))s.pinned=engine.actual;
   s.modelRecord.push({...engine,what,at,when,seat,kind,pages:pages||[]});
  }
 }else if(meta){
  if(sameRoute(s.engine,meta))s.pinned=meta.actual;
  s.modelRecord.push({...meta,what,at,when});
 }
}

let grant=null, timer;
const id=()=>globalThis.crypto.randomUUID?.()||String(Date.now())+Math.random().toString(36).slice(2);
function valid(s){
 return grant&&s===grant.meeting&&grant.target===allTargets(s)&&s.deck===grant.deck&&Date.now()<grant.until;
}
export const permits=s=>!!valid(s);
export function fields(s){
 return valid(s)?{permissions:true,sessionId:grant.sessionId,releaseToken:grant.token}:
  {permissions:false,sessionId:'',releaseToken:''};
}
export function clearGrant(){
 const copy=grant;grant=null;clearTimeout(timer);
 if(copy)copy.meeting.permissions=false;
 return copy;
}
function packet(s,withSeats){
 const seatModels=seats(s);
 return {pages:s.deck.pages,deckSeal:s.deck.deckSeal||'',engine:{...s.engine},...(withSeats||Object.keys(seatModels).length?{seatModels}:{})};
}
export async function revoke(){
 const old=clearGrant();
 if(!old)return;
 const controller=new AbortController(),t=setTimeout(()=>controller.abort(),4500);
 try{
  await api('permission',{...old.request,releaseToken:old.token,permissions:false},controller.signal)
 }finally{clearTimeout(t)}
}
export async function allow(s,signal,onExpire,withSeats=false){
 const request={...packet(s,withSeats),sessionId:id(),permissions:true,releaseToken:''};
 const target=allTargets(s);
 const ack=await api('permission',request,signal);
 if(!ack.enabled||!ack.token||!(ack.seconds>0)||target!==allTargets(s))throw Error('授权未生效，未发送材料。');
 clearGrant();
 const duration=Math.max(1,ack.seconds-5)*1000;
 grant={meeting:s,deck:s.deck,request,sessionId:request.sessionId,target,token:ack.token,until:Date.now()+duration};
 s.permissions=true;
 timer=setTimeout(()=>{clearGrant();onExpire()},duration);
}
