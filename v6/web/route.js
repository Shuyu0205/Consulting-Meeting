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
export function pending(s){
 const last=lastUsed(s);
 if(!last)return false;
 const m=s.engine;
 return last.provider!==m.provider||!!last.live&&(m.base!==last.base||m.model!==last.requested||!s.pinned);
}
export function useModel(s,m){
 if(signature(s.engine)===signature(m))return false;
 if(m.provider==='demo'&&s.current)throw Error('会中仅可切换外部模型。新会谈可选择本地方式。');
 s.engine={...m};
 // The old snapshot stays in each turn. A new target has no observed snapshot yet.
 s.pinned='';
 s.permissions=false;
 return true;
}
export function rememberUse(s,meta,what){
 if(meta.live)s.pinned=meta.actual;
 s.modelRecord.push({...meta,what,at:s.turns.length,when:Date.now()});
}

let grant=null, timer;
const id=()=>globalThis.crypto.randomUUID?.()||String(Date.now())+Math.random().toString(36).slice(2);
function valid(s){
 return grant&&s===grant.meeting&&grant.target===signature(s.engine)&&s.deck===grant.deck&&Date.now()<grant.until;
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
function packet(s){
 return {pages:s.deck.pages,deckSeal:s.deck.deckSeal||'',engine:{...s.engine}};
}
export async function revoke(){
 const old=clearGrant();
 if(!old)return;
 const controller=new AbortController(),t=setTimeout(()=>controller.abort(),4500);
 try{
  await api('permission',{...old.request,releaseToken:old.token,permissions:false},controller.signal)
 }finally{clearTimeout(t)}
}
export async function allow(s,signal,onExpire){
 const request={...packet(s),sessionId:id(),permissions:true,releaseToken:''};
 const ack=await api('permission',request,signal);
 if(!ack.enabled||!ack.token||!(ack.seconds>0))throw Error('授权未生效，未发送材料。');
 clearGrant();
 const duration=Math.max(1,ack.seconds-5)*1000;
 grant={meeting:s,deck:s.deck,request,sessionId:request.sessionId,target:signature(s.engine),token:ack.token,until:Date.now()+duration};
 s.permissions=true;
 timer=setTimeout(()=>{clearGrant();onExpire()},duration);
}
