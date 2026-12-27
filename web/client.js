import {officialPro} from './model-id.js';
import {deliberate,workloadFor} from './council.js';
const id=()=>crypto.randomUUID();
const gone=()=>Object.assign(Error('本标签页的会谈已关闭，请重新进入。'),{code:410});
const name='contra615.turns';
const review=globalThis.contraReview;
let checkpoint=null;
export function dropOldMaterial(){
 try{
  const old=JSON.parse(sessionStorage.getItem(name)||'null');
  if(old?.setup?.case&&!/^(u-|bound-)/.test(old.setup.case))sessionStorage.removeItem(name);
 }catch{sessionStorage.removeItem(name)}
}
export async function library(){
 const r=await fetch('/material/index.json',{headers:review?.headers,cache:'no-store',mode:'same-origin',redirect:'error'});
 if(!r.ok)throw Error('请重新登录后打开私有材料。');
 const doc=await r.json();
 if(doc&&(!doc.index.length||doc.index.some(t=>!doc.pages[t.p-1]?.text.includes(t.quote))))throw Error('原页与页面索引不一致。请重新加载。');
 return doc;
}
const jobs=new Map();
let state;
function save(s){
 state=s;
 try{sessionStorage.setItem(name,JSON.stringify(s))}catch{sessionStorage.removeItem(name)}
}
export function endTab(){checkpoint=null;state=null;sessionStorage.removeItem(name);jobs.clear()}
async function api(path,data,signal){
 const res=await fetch('/api/'+path,{method:data?'POST':'GET',headers:{...review?.headers,'X-Contra':'615','Content-Type':'application/json'},mode:'same-origin',credentials:'same-origin',redirect:'error',body:data?JSON.stringify(data):undefined,cache:'no-store',signal});
 if(res.status===401&&review)review.exit();
 const json=await res.json().catch(()=>({detail:'会谈服务暂时不可用，请刷新并重新登录。'}));
 if(!res.ok||json.detail)throw Object.assign(Error(json.detail||'模型服务未完成本次请求。'),{code:res.status});
 return json;
}
function deckStore(action){
 return new Promise((resolve,reject)=>{
  const db=indexedDB.open('contra.private',1);
  db.onupgradeneeded=()=>db.result.createObjectStore('decks');
  db.onerror=()=>reject(db.error);
  db.onsuccess=()=>{
   const h=db.result,t=h.transaction('decks','readwrite'),os=t.objectStore('decks');
   const result=action(os);
   t.oncomplete=()=>{h.close();resolve(result?.result)};
   t.onabort=()=>{h.close();reject(t.error)};
  };
 });
}
async function cacheKey(create=false){
 let k=sessionStorage.getItem('contra615.deckKey');
 if(!k&&create){k=btoa(String.fromCharCode(...crypto.getRandomValues(new Uint8Array(32))));sessionStorage.setItem('contra615.deckKey',k)}
 if(!k)throw gone();
 return crypto.subtle.importKey('raw',Uint8Array.from(atob(k),c=>c.charCodeAt(0)),'AES-GCM',false,['encrypt','decrypt']);
}
async function purge(){
 await deckStore(store=>{
  const cursor=store.openCursor();
  cursor.onsuccess=()=>{const c=cursor.result;if(c){if(c.value.expires<Date.now())c.delete();c.continue()}};
 });
}
export async function keepDeck(item){
 try{
  const iv=crypto.getRandomValues(new Uint8Array(12)),key=await cacheKey(true);
  const data=await crypto.subtle.encrypt({name:'AES-GCM',iv},key,new TextEncoder().encode(JSON.stringify(item)));
  await deckStore(s=>s.put({data,iv,expires:Date.now()+86400000},item.id));
  return true;
 }catch{return false}
}
async function restore(id){
 try{
  const {iv,data}=await deckStore(s=>s.get(id));
  const body=await crypto.subtle.decrypt({name:'AES-GCM',iv},await cacheKey(),data);
  return JSON.parse(new TextDecoder().decode(body));
 }catch{throw gone()}
}
export async function client(path,b,source){
 if(path==='providers')return api(path);
 if(path==='catalog'){
  purge().catch(()=>{});
  return {...await api('providers'),cases:[],models:[],official:true,externalInference:true,defaultModel:'remote',defaultMode:'remote',speech:true};
 }
 if(path==='discard'){
  if(state?.setup?.case===b.case)endTab();
  await deckStore(s=>s.delete(b.case)).catch(()=>{});
  return {};
 }
 if(path.startsWith('material/'))return restore(path.slice(9));
 if(path==='open'){
  checkpoint=null;
  const setup={...b,...(source.bound?{revision:source.revision,index:source.index}:{}),pages:source.pages.map(({p,text})=>({p,text}))};
  const session=id(),workload=workloadFor(setup);
  save({session,setup,workload,memory:{},results:[]});
  return {session,workload};
 }
 if(path.startsWith('state/')){
  state=state||JSON.parse(sessionStorage.getItem(name)||'null');
  if(state?.session!==path.slice(6))throw gone();
  return {ended:state.ended,results:structuredClone(state.results),workload:state.workload,job:Array.from(jobs.entries()).find(([k,j])=>j.state==='running')?.[0]||''};
 }
 if(path.startsWith('job/')||path==='cancel'){
  const job=jobs.get(b?.job||path.slice(4));
  if(!job)throw gone();
  if(path==='cancel'&&job.state==='running'){
   checkpoint=null;job.state='cancelled';job.ctrl.abort();
   // Some reverse proxies keep the upstream request alive after a disconnect.
   if(review)await api('permission',{session:state.session,enabled:false},AbortSignal.timeout(4000)).catch(()=>{});
  }
  return job;
 }
 if(!state||state.session!==b.session)throw gone();
 const {session,setup,memory}=state;
 const results=b.revisit?state.results.slice(0,-1):state.results;
 if(path==='permission')return api(path,b.enabled?{...b,setup}:b);
 if(path==='finish'){
  if(review)await api('finish',{session});
  state.ended=true;save(state);checkpoint=null;return {};
 }
 if(state.ended||results.at(-1)?.state==='ended')throw Object.assign(Error('会议已结束。'),{code:400});
 const last=state.results.at(-1);
 if(b.revisit&&(!['listening','withheld'].includes(last?.state)||['seq','answer','lane','page','asideSeat','replyTo','heardAside','pickup'].some(k=>b[k]!==last[k])))throw gone();
 if(path!=='turn'||b.seq!==results.length+1)throw gone();
 jobs.clear();
 const key=id(),ctrl=new AbortController();
 const job={state:'running',ctrl,stage:'准备本轮会议材料'};
 jobs.set(key,job);
 const identity=JSON.stringify([session,b.targets,b.seq,b.answer,b.lane,b.page,b.replyTo,b.asideSeat,b.heardAside,b.pickup]);
 if(checkpoint?.identity!==identity)checkpoint={identity,entries:new Map(),elapsed:0};
 const partial=checkpoint,started=Date.now();
 const setupHash=btoa(String.fromCharCode(...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(setup))))));
 const run=async(phase,seat,input)=>{
  ctrl.signal.throwIfAborted();
  const key=JSON.stringify([phase,seat,input]);
  if(partial.entries.has(key)){
   const saved=partial.entries.get(key);
   return saved.meta.thinking?{value:saved.value,meta:{...saved.meta,reused:true}}:saved;
  }
  const reply=await api('infer',{session,setup:{board:setup.board},setupHash,phase,seat,input,targets:b.targets,releaseToken:b.releaseToken},ctrl.signal);
  partial.entries.set(key,reply);
  return reply;
 };
 const execute=review?review.run(b,job):deliberate(setup,results,b.revisit&&b.seq===1?{}:memory,b,run,job,{overlap:officialPro(b.targets?.engine)&&Object.values(b.targets.seatModels||{}).every(officialPro)});
 execute.then(({row,memory})=>{
  if(job.state!=='running'||state?.session!==session)return;
  if(!b.heardAside&&results.at(-1))results.at(-1).reactions=results.at(-1).reactions.filter(r=>r.kind!=='interrupt');
  if(partial.elapsed&&!b.revisit)row.seconds+=partial.elapsed/1000;
  if(b.revisit){
   row.reviewedAgain=true;
   row.inference=[...last.inference,...row.inference.filter(item=>!item.reused&&!last.inference.includes(item))];
   row.previousAudit=[...(last.previousAudit||[]),last.audit];
  }
  save({...state,memory,results:[...results,row]});
  if(['withheld','listening'].includes(row.state)){
   for(const [key] of partial.entries){
    const [phase,seat,value]=JSON.parse(key);
    if(phase==='host'||(phase==='check'&&value.当轮?.主持动作))partial.entries.delete(key);
   }
  }else checkpoint=null;
  job.result=row;job.state='done';
 }).catch(e=>{
  if(job.state!=='running')return;
  partial.elapsed+=Date.now()-started;
  job.state='failed';ctrl.abort();job.detail=(e.code?e.message:job.stage+'中断，请检查连接。')+' 本轮未写入，草稿已保留。已发出的请求可能计费。';
 });
 return {job:key};
}
