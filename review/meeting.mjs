import {deliberate} from '../web/council.js';
import {deepBase,deepModel,matchesModel,modeLabel,stages} from '../web/model-id.js';
import {requestFor,parseReply,ReplyError} from '../server/prompts.js';
import {Fault,hash,secret,requireThat} from './ledger.mjs';

export const engine={provider:'compatible',credential:'DeepSeek',base:deepBase,model:deepModel};
export const endpoint=deepBase+'/chat/completions';
const exact=(obj,names)=>requireThat(obj&&Object.keys(obj).every(k=>names.includes(k)),'存在不支持的参数。');
const uuid=s=>typeof s==='string'&&/^[a-f0-9-]{36}$/.test(s);
function prepare(x){
 const a=x?.board?.people;
 exact(x?.board,['people','relations','highest']);
 requireThat(Array.isArray(a)&&a.length>=3&&a.length<=8&&a.some(p=>p.id===x.board.highest)&&
  new Set(a.map(p=>p.id)).size===a.length&&a.every(p=>/^[A-Za-z][A-Za-z0-9_-]{0,30}$/.test(p.id)&&!Object.hasOwn(Object.prototype,p.id)
    &&typeof p.title==='string'&&Number.isInteger(p.support)&&Math.abs(p.support)<=2&&Array.isArray(p.focus)),'席位配置无效。');
 requireThat(Array.isArray(x.board.relations)&&x.board.relations.length<=56&&JSON.stringify(x.board).length<40000,'请检查席位关系。');
 for(const p of a){
  exact(p,['id','name','title','interests','boundary','background','concerns','support','focus','influence','powers']);
  requireThat(typeof p.id==='string'&&p.influence&&p.powers&&p.focus.every(v=>typeof v==='string'),'席位字段有误。');
 }
 for(const r of x.board.relations)exact(r,['from','to','type','note']);
 requireThat(['constraint','outcome'].every(k=>typeof x[k]==='string'&&x[k].length<5000)&&
  ['totalMinutes','openingMinutes'].every(k=>Number.isFinite(x[k])),'汇报参数无效。');
 requireThat(typeof x.goal==='string'&&x.goal.trim()&&x.goal.length<=4000&&['review','alignment','planning'].includes(x.purpose),'请检查审议目标。');
 requireThat(Array.isArray(x.pages)&&x.pages.length>0&&x.pages.length<=100&&x.pages.every((p,i)=>p.p===i+1&&typeof p.text==='string')&&
  x.pages.reduce((n,p)=>n+p.text.length,0)<=100000&&x.pages.some(p=>p.text.trim()),'需提供有权使用的带文字方案。');
 const {board,goal,purpose,constraint,outcome,totalMinutes,openingMinutes,pages}=x;
 // Never trust externally supplied document indices, previous utterances or seats' memory.
 return {board,goal,purpose,constraint,outcome,totalMinutes,openingMinutes,pages:pages.map(({p,text})=>({p,text}))};
}
function destination(targets){
 const t=targets?.engine;
 requireThat(t&&Object.keys(engine).every(k=>engine[k]===t[k])&&Object.keys(targets.seatModels||{}).length===0,'本评审只允许指定的服务和模型。',403);
}
const common=['session','releaseToken','seq','lane','answer','page','asideSeat','replyTo','heardAside','pickup','revisit'];
const selected=['seq','lane','answer','page','asideSeat','replyTo','heardAside','pickup'];
const match=(a,b)=>a&&selected.every(k=>(a[k]??'')===(b[k]??''));
function checkedTurn(x,rows){
 exact(x,common);
 const {seq,lane,answer,page,asideSeat,replyTo,heardAside,pickup}=x;
 requireThat(seq===rows.length+1&&typeof answer==='string'&&answer.trim()&&answer.length<=(seq===1?5000:1000)
  &&Number.isSafeInteger(page)&&page>0&&Number.isInteger(replyTo)&&typeof heardAside==='boolean'&&Number.isInteger(pickup)
  &&typeof asideSeat==='string'&&(seq===1?lane==='opening':['main','aside'].includes(lane)),'发言与当前进程不符。');
 const prev=rows.at(-1),pending=prev?.reactions.find(q=>q.kind==='interrupt');
 const target=prev?.lane==='aside'?prev.replyTo:prev?.seq||0;
 requireThat(replyTo===target&&(!pickup||rows.some(r=>r.seq===pickup&&r.reactions.some(q=>q.kind==='supplement'))),'原发言已变动。');
 requireThat((!heardAside||pending)&&(lane==='aside'?heardAside&&asideSeat===pending?.id:!asideSeat),'插问未生效。');
 return {seq,lane,answer,page,asideSeat,replyTo,heardAside,pickup};
}
export function meetings(store,apiKey,send=fetch,timeout=Infinity){
 const active=new Map(),retry=new Map();
 function stop(owner,forget=true){
  active.get(owner)?.abort();if(forget)retry.delete(owner);
 }
 function sweep(){
  for(const [id,c] of active)try{store.auth(c.login)}catch{stop(id)}
  for(const [id,x] of retry)if(x.until<Date.now())retry.delete(id);
 }
 function permit(key,x){
  const {owner,expires}=store.auth(key);
  requireThat(uuid(x.session),'无效会谈编号。');
  if(x.enabled===false){
   const room=store.load(key);
   if(room?.session===x.session){stop(owner);room.permit=null;store.save(key,room)}
   return {enabled:false};
  }
  requireThat(!active.has(owner),'上一轮仍在处理中。',409);
  requireThat(x.enabled===true&&x.confirmBilling===true,'请先确认材料权限与计费。',403);
  destination(x.targets);
  const setup=prepare(x.setup),scope=hash(JSON.stringify(setup));
  const old=store.load(key),same=x.session===old?.session;
  requireThat(!same||old.scope===scope,'本场材料或目标变动，请重新开会。',403);
  const token=secret(),until=Math.min(expires,Date.now()+7200000);
  if(!same)retry.delete(owner);
  store.save(key,{...(same?old:{session:x.session,scope,setup,rows:[],memory:{}}),permit:hash(token),until});
  return {enabled:true,token,seconds:Math.floor((until-Date.now())/1000)};
 }
 async function turn(key,x,progress,signal){
  const {owner}=store.auth(key);
  requireThat(!active.has(owner),'已有一轮正在处理，请等待。',409);
  const room=store.load(key);
  requireThat(room&&room.session===x.session&&room.permit&&typeof x.releaseToken==='string'&&
   hash(x.releaseToken)===room.permit&&room.until>Date.now(),'需要重新授权本次会谈。',403);
  const last=room.rows.at(-1);
  if(!x.revisit&&last?.seq===x.seq&&match(last,x))return last;
  requireThat(!room.ended&&last?.state!=='ended'&&x.page<=room.setup.pages.length,'此会谈已结束或页码无效。');
  if(x.revisit)requireThat(['listening','withheld'].includes(last?.state)&&match(last,x),'该轮不可重审。');
  const rows=x.revisit?room.rows.slice(0,-1):room.rows;
  const body=checkedTurn(x,rows);
  const ctrl=new AbortController(),cancel=()=>ctrl.abort();
  ctrl.login=key;active.set(owner,ctrl);
  signal?.addEventListener('abort',cancel,{once:true});
  const signature=hash(JSON.stringify([room.session,room.scope,body]));
  let cache=retry.get(owner);
  if(cache?.signature!==signature){cache={signature,map:new Map(),until:Date.now()+600000};retry.set(owner,cache)}
  const job={};
  function alive(){
   if(signal?.aborted||ctrl.signal.aborted)throw new Fault('本轮已取消。',409);
   store.auth(key);
   requireThat(Date.now()<room.until,'本轮授权已过期。',403);
  }
  async function run(phase,seat,input){
   alive();
   const id=hash(JSON.stringify([phase,seat,input]));
   if(cache.map.has(id)){
    const saved=cache.map.get(id);
    return {value:saved.value,meta:{...saved.meta,reused:true}};
   }
   progress(job);
   const {schema,body,stage}=requestFor(engine,phase,input);
   const payload=JSON.stringify(body);
   requireThat(payload.length<500000,'本轮资料过长，请精简。',413);
   const ticket=store.reserve(key,phase,body.max_tokens);
   const start=Date.now(),timer=AbortSignal.timeout(Math.min(timeout,stage.timeoutMs));
   const combined=AbortSignal.any([ctrl.signal,timer]);
   let settled=false;
   try{
    const response=await send(endpoint,{method:'POST',redirect:'error',signal:combined,
     headers:{Authorization:'Bearer '+apiKey,'Content-Type':'application/json'},body:payload});
    if(!response.ok)throw new Fault('DeepSeek 返回 HTTP '+response.status+'。请联系组织者核对服务和额度。',502);
    const raw=await response.text();
    requireThat(raw.length<2000000&&!raw.includes(apiKey),'模型响应异常。',502);
    requireThat(raw.trim(),'DeepSeek 未返回有效内容。',502);
    let result;
    try{result=JSON.parse(raw)}catch{throw new Fault('DeepSeek 响应不是有效的 JSON。',502)}
    const elapsedMs=Date.now()-start;
    requireThat(matchesModel(engine,result.model),'实际模型与指定版本不符，已拒绝。',502);
    const u=result.usage;
    settled=store.settle(ticket,u,elapsedMs);
    requireThat(settled,'未获得有效用量，已保留最高额度。',502);
    alive();
    const reply={value:parseReply(result,schema),meta:{live:true,provider:engine.provider,base:engine.base,requested:engine.model,actual:result.model,
     seat,phase,...stage,reportedReasoning:u.completion_tokens_details?.reasoning_tokens??null,elapsedMs,tokens:{input:u.prompt_tokens,output:u.completion_tokens,cached:u.prompt_cache_hit_tokens||0,reasoning:u.completion_tokens_details?.reasoning_tokens||0}}};
    cache.map.set(id,reply);
    return reply;
   }catch(e){
    const problem=e instanceof Fault||e instanceof ReplyError?e.message:
     timer.aborted?'DeepSeek 请求超时。':ctrl.signal.aborted?'本轮已取消。':'DeepSeek 连接或返回数据异常。';
    throw new Fault(stages[phase]+' · '+modeLabel(stage)+' · '+problem,e instanceof Fault?e.status:502);
   }finally{if(!settled)store.settle(ticket,null,Date.now()-start)}
  }
  try{
   const {row,memory}=await deliberate(room.setup,rows,x.revisit&&x.seq===1?{}:room.memory,body,run,job,{overlap:true});
   alive();
   if(!body.heardAside&&rows.length)rows.at(-1).reactions=rows.at(-1).reactions.filter(r=>r.kind!=='interrupt');
   if(x.revisit)row.previousAudit=[...(last.previousAudit||[]),last.audit];
   store.save(key,{...room,rows:[...rows,row],memory});
   if(['listening','withheld'].includes(row.state)){
    for(const [id,res] of cache.map)if(res.meta.phase==='host'||res.meta.hostCheck)cache.map.delete(id);
   }else retry.delete(owner);
   return row;
  }finally{
   ctrl.abort();signal?.removeEventListener('abort',cancel);
   if(active.get(owner)===ctrl)active.delete(owner);
  }
 }
 function finish(key,session){
  const {owner}=store.auth(key),room=store.load(key);
  if(room?.session===session){stop(owner);store.save(key,null)}
 }
 return {turn,permit,finish,stop,sweep,shutdown:()=>{for(const id of active.keys())stop(id);retry.clear()}};
}
