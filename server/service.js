import {matchesModel,modeLabel,stages} from '../web/model-id.js';
import {requestFor,parseReply,ReplyError} from './prompts.js';
const text = new TextEncoder();
const b64 = a=>btoa(String.fromCharCode(...a));
const raw = s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
const boxId='contra-615/openai/binding';
const O='https://api.openai.com/v1',D='https://api.deepseek.com';
const idOK=s=>typeof s==='string'&&/^[a-zA-Z0-9][a-zA-Z0-9:/._@-]{0,98}$/.test(s)&&!/^sk-/i.test(s);
const baseProfiles=[
 {base:O,provider:'openai',credential:'OpenAI'},
 {base:D,provider:'compatible',credential:'DeepSeek'}
];
export class PublicError extends Error{constructor(message,code=400){super(message);this.code=code}}
function assert(ok,message,code){if(!ok)throw new PublicError(message,code)}
async function aes(env){
 assert(env.CONTRA_VAULT,'站点凭证保护尚未启用。',503);
 return crypto.subtle.importKey('raw',raw(env.CONTRA_VAULT),'AES-GCM',false,['encrypt','decrypt']);
}
export async function encrypt(env,id,key){
 const iv=crypto.getRandomValues(new Uint8Array(12));
 const out=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:text.encode(id)},await aes(env),text.encode(key));
 return b64(new Uint8Array([...iv,...new Uint8Array(out)]));
}
async function decrypt(env,id,box){
 try{
 const bytes=raw(box);
 return new TextDecoder().decode(await crypto.subtle.decrypt({name:'AES-GCM',iv:bytes.slice(0,12),additionalData:text.encode(id)},await aes(env),bytes.slice(12)));
 }catch{throw new PublicError('未能解锁对应的服务凭证。请核对该服务的绑定。',503)}
}
const digest=async data=>b64(new Uint8Array(await crypto.subtle.digest('SHA-256',text.encode(JSON.stringify(data)))));
function address(input){
 let u;
 try{u=new URL(input)}catch{throw new PublicError('请填写 HTTPS 服务地址。')}
 assert(u.protocol==='https:'&&input===u.origin+u.pathname.replace(/\/$/,'')&&!u.port&&!u.username&&!u.password&&
 /^(?:[a-z0-9-]+\.)+[a-z]{2,24}$/.test(u.hostname)&&!/(^|\.)(localhost|local|home|test|internal|onion|lan|invalid|arpa|openai\.com|deepseek\.com)$/.test(u.hostname)&&
 /^\/[A-Za-z0-9/_-]*$/.test(u.pathname)&&input.length<180,'仅支持独立的 HTTPS 公网 API 地址，不能包含登录信息、参数或官方专用域名。');
 return u.hostname;
}
async function profiles(env,user){
 const saved=(await env.DB.prepare('SELECT alias,base FROM vault WHERE owner=?').bind(user).all()).results;
 const configured=!!(env.CONTRA_OPENAI_SEALED&&env.CONTRA_VAULT);
 return {default:'gpt-6.2-sol',providers:[{...baseProfiles[0],configured},{...baseProfiles[1],configured:saved.some(s=>s.base===D)},
 ...saved.filter(s=>s.base!==D).map(s=>({base:s.base,provider:'compatible',credential:s.alias,configured:true}))]};
}
async function credentials(env,user,b){
 const base=b.base,alias=base===D?'DeepSeek':address(base);
 const revoke=env.DB.prepare('DELETE FROM consent WHERE owner=?').bind(user);
 if(b.remove===true)await env.DB.batch([env.DB.prepare('DELETE FROM vault WHERE owner=? AND alias=? AND base=?').bind(user,alias,base),revoke]);
 else{
  assert(typeof b.key==='string'&&/^[!-~]{8,512}$/.test(b.key)&&!/^sk-(?:proj|admin|svcacct)-/i.test(b.key),'请填写该服务商的独立 API 密钥，不能使用 OpenAI 凭证。');
  const box=await encrypt(env,JSON.stringify([user,alias,base]),b.key);
  await env.DB.batch([env.DB.prepare('INSERT OR REPLACE INTO vault(owner,alias,base,box) VALUES(?,?,?,?)').bind(user,alias,base,box),revoke]);
 }
 return profiles(env,user);
}
function paired(list,m,model=true){
 assert(m&&(!model||idOK(m.model))&&list.some(p=>p.configured&&p.provider===m.provider&&p.credential===m.credential&&p.base===m.base),'请检查模型 ID、服务地址及独立凭证。',403);
}
async function token(env,user,m){
 if(m.provider==='openai'&&m.base===O&&m.credential==='OpenAI')return decrypt(env,boxId,env.CONTRA_OPENAI_SEALED);
 if(m.base!==D)address(m.base);
 const p=await env.DB.prepare('SELECT box FROM vault WHERE owner=? AND alias=? AND base=?').bind(user,m.credential,m.base).first();
 assert(p&&m.provider==='compatible','请先保存对应服务的独立凭证。',403);
 return decrypt(env,JSON.stringify([user,m.credential,m.base]),p.box);
}
async function upstream(env,user,m,path,data,signal,timeoutMs){
 if(signal?.aborted)throw new PublicError('请求已取消。',499);
 const key=await token(env,user,m);
 // Consent and key resolution are asynchronous. Do not start a chargeable
 // upstream call if the client cancelled before the listener was attached.
 if(signal?.aborted)throw new PublicError('请求已取消。',499);
 const ctrl=new AbortController(),cancel=()=>ctrl.abort(),timer=setTimeout(cancel,timeoutMs??(data?105000:20000));
 signal?.addEventListener('abort',cancel,{once:true});
 try{
  const response=await fetch(m.base+path,{method:data?'POST':'GET',redirect:'error',headers:{'Content-Type':'application/json',Authorization:'Bearer '+key},signal:ctrl.signal,body:data?JSON.stringify(data):undefined});
  const status=response.status;
  assert(response.ok,m.credential+' 返回 '+status+'。'+({400:'所选模型或参数不受支持。',401:'请核对该服务的密钥。',402:'请检查该账号的可用余额。',403:'请检查模型或地区授权。',404:'请核对服务路径和模型 ID。',429:'请检查限流或可用额度。'}[status]||'服务暂不可用。'),502);
  const s=await response.text();
  assert(s.length<2000000&&!s.includes(key),'模型服务返回异常，已停止。',502);
  assert(s.trim(),'模型服务返回了空白响应。',502);
  try{return JSON.parse(s)}catch{throw new PublicError('模型服务响应不是有效的 JSON。',502)}
 }catch(e){if(e instanceof PublicError)throw e;throw new PublicError(signal?.aborted?'模型请求已取消。':ctrl.signal.aborted?'模型请求超时。':'无法连接该模型服务，请检查地址或稍后再试。',502)}
 finally{clearTimeout(timer);signal?.removeEventListener('abort',cancel)}
}
async function infer(env,user,m,phase,input,signal){
 const t=Date.now(),{body,path,schema,stage}=requestFor(m,phase,input);
 try{
  const r=await upstream(env,user,m,path,body,signal,stage?.timeoutMs);
  const actual=r.model;
  assert(idOK(actual)&&matchesModel(m,actual),'模型返回的实际 ID 与选择不符，未切换或采用。',502);
  let value;
  try{value=parseReply(r,schema)}catch(e){throw new PublicError((e instanceof ReplyError?e.message:'模型输出异常')+'，未采用本轮，也没有自动重试。',502)}
  const u=r.usage||{};
  return {value,meta:{live:true,provider:m.provider,base:m.base,requested:m.model,actual,phase,...(stage?{...stage,reportedReasoning:u.completion_tokens_details?.reasoning_tokens??null}:{}),elapsedMs:Date.now()-t,tokens:{input:u.input_tokens??u.prompt_tokens??0,output:u.output_tokens??u.completion_tokens??0,cached:u.input_tokens_details?.cached_tokens??u.prompt_cache_hit_tokens??0,writes:u.input_tokens_details?.cache_write_tokens??0,ttl12:u.input_tokens_details?.cache_write_tokens_details?.ttl_12h_tokens??0,reasoning:u.output_tokens_details?.reasoning_tokens??u.completion_tokens_details?.reasoning_tokens??0}}};
 }catch(e){
  if(stage&&e instanceof PublicError)throw new PublicError(stages[phase]+' · '+modeLabel(stage)+' · '+e.message,e.code);
  throw e;
 }
}
export async function handle(req,env){
 const user=req.headers.get('oai-authenticated-user-id'),u=new URL(req.url),path=u.pathname.slice(5);
 assert(user,'请用站点所有者的 ChatGPT 账号重新登录。',401);
 assert(req.headers.get('X-Contra')==='615'&&(!req.headers.has('Origin')||req.headers.get('Origin')===u.origin)&&!['cross-site','same-site'].includes(req.headers.get('Sec-Fetch-Site')),'请从会谈室内发起操作。',403);
 if(path==='providers'&&req.method==='GET')return profiles(env,user);
 assert(req.method==='POST'&&req.headers.get('Content-Type')?.startsWith('application/json'),'请从站点提交。',405);
 const str=await req.text();
 assert(str.length<650000,'本次内容太长，请精简材料。',413);
 let b;
 try{b=JSON.parse(str)}catch{throw new PublicError('请求无效。')}
 if(path==='credentials')return credentials(env,user,b);
 if(path==='models'||path==='probe'){
  const m=path==='models'?b:b.engine;
  paired((await profiles(env,user)).providers,m,path==='probe');
  if(path==='models'){
   const r=await upstream(env,user,m,'/models',null,req.signal);
   assert(Array.isArray(r.data),'此服务没有标准模型目录，请手填 ID。');
   const ids=[...new Set(r.data.map(x=>x.id).filter(idOK))].sort();
   return {models:ids.slice(0,800),truncated:ids.length>800,provider:m.provider,base:m.base,credential:m.credential};
  }
  assert(b.confirmBilling===true,'请先确认测试。');
  return (await infer(env,user,m,'probe',{ping:'连接检查'},req.signal)).meta;
 }
 const sid=b.session;
 assert(/^[a-f0-9-]{36}$/.test(sid),'会谈编号无效。');
 if(path==='permission'&&b.enabled===false){
  await env.DB.prepare('DELETE FROM consent WHERE owner=? AND sid=?').bind(user,sid).run();return {enabled:false};
 }
 const {setup,targets}=b;
 // Bind the entire original setup at consent. Later calls send its digest and
 // routing fields only. A change to a seat, chair, source or destination revokes it.
 const compact=path==='infer'&&typeof b.setupHash==='string'&&!setup?.pages;
 assert((compact||setup?.pages?.length&&setup.pages.length<=100)&&setup.board?.people?.length>=3&&setup.board.people.length<=8&&targets?.engine,'请确认材料、模型及参会人。');
 const scope=await digest([compact?b.setupHash:await digest(setup),setup.board,targets]);
 if(path==='permission'){
  assert(b.enabled===true&&b.confirmBilling===true,'请确认授权范围。',403);
  const list=(await profiles(env,user)).providers;
  for(const m of [targets.engine,...Object.values(targets.seatModels)])paired(list,m);
  const value=crypto.randomUUID(),seconds=7200;
  await env.DB.batch([env.DB.prepare('DELETE FROM consent WHERE owner=? AND expires<=?').bind(user,Date.now()),env.DB.prepare('INSERT OR REPLACE INTO consent(owner,sid,permit,scope,expires) VALUES(?,?,?,?,?)').bind(user,sid,await digest(value),scope,Date.now()+seconds*1000)]);
  return {enabled:true,token:value,seconds};
 }
 assert(path==='infer'&&['plan','read','seat','check','host'].includes(b.phase),'请求无效。',404);
 const perm=await env.DB.prepare('SELECT permit,expires,scope FROM consent WHERE owner=? AND sid=?').bind(user,sid).first();
 assert(perm&&perm.expires>Date.now()&&perm.scope===scope&&perm.permit===await digest(b.releaseToken),'材料、席位或模型授权已变更，请重新授权。',403);
 assert(b.phase==='plan'?!b.seat:setup.board.people.some(p=>p.id===b.seat),'席位不匹配。');
 assert(b.phase!=='host'||b.seat===setup.board.highest,'主持席不符。');
 const m=(b.seat&&targets.seatModels[b.seat])||targets.engine;
 const r=await infer(env,user,m,b.phase,b.input,req.signal);
 r.meta.seat=b.seat;
 return r;
}
