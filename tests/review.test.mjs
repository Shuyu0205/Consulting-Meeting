import {request} from 'node:http';
import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,rmSync,readFileSync} from 'node:fs';
import {join} from 'node:path';
import {setTimeout as wait} from 'node:timers/promises';
import {fixture} from './fixture.mjs';
import {reviewServer} from '../review/http.mjs';
import {ledger,reserveCost,charge} from '../review/ledger.mjs';
import {engine,endpoint} from '../review/meeting.mjs';
import {options} from '../review/config.mjs';
import {matchesModel} from '../web/model-id.js';
import {parseReply,requestFor} from '../server/prompts.js';
const standard={requests:200,money:30000000};
const origin='https://review.example';
const usage={prompt_tokens:1500,completion_tokens:500};
const refs=['P1.1'];
const reply=value=>({model:engine.model,choices:[{finish_reason:'stop',message:{content:JSON.stringify(value)}}],usage});
const fake='unit-secret-not-a-real-key';
function protocol(b){
 const i=JSON.parse(b.messages[1].content),id=i.本职?.id||i.本席?.id||'M';
 const end=i.当轮?.顾问==='wrap'||i.本轮?.顾问==='wrap'||i.当轮?.answer==='wrap';
 const row=i.本段?{inclination:'r',criterion:id,open:'w',refs}:
 i.职责?{active:'a',items:[{key:'a',owner:'F',label:'a',refs,state:end?'已回应':'待回应',proof:end?'wrap':'',reason:'n'}],endQuote:'',track:'x',topic:'scope',current:'a',change:'提出',delta:'',retired:'',conditions:[],unknowns:[],anchors:refs,closing:false}:
 i.本席?{answerQuote:'',action:id==='F'?'支持':'追问',target:'@advisor',trust:'保持',support:'保持',trustReason:'',issue:'open',refs,text:'c'+id,reason:'u',hint:'h'}:
 i.待核本席?{fits:true,choice:true,facts:true,conditions:true,authority:true,complete:true,position:true,role:'主责',contribution:'确认边界',evidence:refs,reason:'f',missing:'n'}:
 {move:end?'闭会':'发言',pick:'M',addition:'F',interrupt:'',why:'x',focus:'a',bridge:end?'done':'',refs,met:end,notes:[]};
 return Response.json(reply(row));
}
async function lab(t,config={}){
 const dir=mkdtempSync(join(process.cwd(),'review-data-test-'));
 const limits=config.limits||standard;
 const stats={n:0,ended:0};
 let store,server,url;
 const open=async()=>{
  store=ledger(dir,limits,config.clock);
  server=reviewServer({origin,store,pack:config.pack,apiKey:fake,timeout:config.timeout,send:async(address,opts)=>{
   assert.equal(address,endpoint);assert.equal(opts.redirect,'error');assert.equal(opts.headers.Authorization,'Bearer '+fake);
   const b=JSON.parse(opts.body);assert.equal(b.model,engine.model);
   stats.n++;
   return config.send?config.send(b,opts,stats):protocol(b);
  }});
  await new Promise(ok=>server.listen(0,'127.0.0.1',ok));url='http://127.0.0.1:'+server.address().port;
 };
 const close=async()=>{server.stopRoom();server.closeAllConnections();await new Promise(r=>server.close(r));store.close()};
 await open();
 t.after(async()=>{await close();rmSync(dir,{recursive:true,force:true})});
 const req=(path,auth={},body,extra={})=>new Promise((resolve,reject)=>{
  const r=request(url+path,{method:body?'POST':'GET',
   headers:{Host:new URL(origin).host,'Content-Type':'application/json',cookie:auth.cookie||'','X-Review-Session':auth.scope||'',Origin:origin,...extra}},
   res=>resolve(Object.assign(new Response(res,{status:res.statusCode,headers:res.headers}),{disconnect:()=>res.destroy()})));
  r.on('error',reject);r.end(body?JSON.stringify(body):undefined);
 });
 const login=async (cap=100,money=limits.money)=>{
  const invite=store.issue(20,cap,money);
  const res=await req('/access',undefined,{code:invite.code});
  const header=res.headers.get('set-cookie');
  assert.equal(res.status,200);assert.match(header,/HttpOnly; Secure; SameSite=Strict/);
  const cookie=header.split(';')[0];
  const {scope}=await (await req('/access',{cookie})).json();assert(scope);
  return {scope,cookie,invite};
 };
 const {r,body}=await fixture();
 const consent={...r,targets:{engine,seatModels:{}},enabled:true,confirmBilling:true};
 const grant=async auth=>{
  const res=await req('/api/permission',auth,consent);
  assert.equal(res.status,200);
  const {token}=await res.json();
  return {...body,session:r.session,releaseToken:token};
 };
 const turn=async (auth,b)=>{
  const resp=await req('/api/turn',auth,b);
  const text=await resp.text();assert(!text.includes(fake));
  return JSON.parse(text.trim().split('\n').at(-1));
 };
 return {req,login,stats,grant,turn,consent,dir,store:()=>store,restart:async()=>{await close();await open()}};
}
test('official DeepSeek protocol, explicit alias and structured errors',()=>{
 const {body,schema}=requestFor(engine,'probe',{});
 assert.equal(body.response_format.type,'json_object');assert.equal(body.reasoning_effort,'high');
 assert.equal(body.thinking.type,'enabled');assert(body.max_tokens>=4096);
 assert.equal(requestFor(engine,'host',{已覆盖:false}).body.max_tokens,12288);
 assert(matchesModel(engine,'DeepSeek-V4-Pro-0813'));
 assert(!matchesModel(engine,'deepseek-flash'));assert(!matchesModel(engine,'deepseek-v4-pro-2099'));
 assert(!matchesModel({...engine,base:'https://example.org'},'DeepSeek-V4-Pro-0813'));
 for(const [kind,finish,content] of [['length','length','{}'],['empty','stop','  '],['refused','content_filter',''],['schema','stop','{"ok":1}'],['schema','stop','{"ok":true,"other":2}']]){
  assert.throws(()=>parseReply({choices:[{finish_reason:finish,message:{content}}]},schema),e=>e.kind===kind);
 }
 assert.deepEqual(parseReply(reply({ok:true}),schema),{ok:true});
 assert.throws(()=>options({}));assert.throws(()=>options({REVIEW_ENABLED:'yes',REVIEW_ORIGIN:origin,REVIEW_REGION_APPROVED:'yes',REVIEW_RATE_APPROVED:'yes',REVIEW_TOTAL_CALLS:100,REVIEW_TOTAL_MICRO_USD:30000000}));
});
test('anonymous gate, distinct logins, denied control fields, no private routes',async t=>{
 const v=await lab(t);
 assert.match(await (await v.req('/')).text(),/体验码/);
 for(const p of ['/api/providers','/work615.html','/material/index.json'])assert.equal((await v.req(p,undefined,undefined,{'oai-authenticated-user-id':'owner'})).status,401);
 const a=await v.login(),b=await v.login(),body=await v.grant(a);
 assert.match(await (await v.req('/',a)).text(),/entry.js/);
 assert.equal(await (await v.req('/material/index.json',a)).json(),null);
 assert.equal((await v.req('/api/providers',{...a,scope:b.scope})).status,401);
 assert.equal((await v.req('/api/turn',a,body,{Origin:'https://unrelated.example'})).status,403);
 for(const path of ['infer','models','probe','credentials'])assert.equal((await v.req('/api/'+path,a,body)).status,404);
 assert((await v.turn(b,body)).detail);
 for(const k of ['phase','price','usage','seat','input','targets'])assert((await v.turn(a,{...body,[k]:'invalid'})).detail);
 assert.equal((await v.req('/api/permission',a,{...v.consent,confirmBilling:false})).status,403);
 assert.equal(v.stats.n,0);
 await v.req('/logout',a,{});
 assert.equal((await v.req('/api/providers',a)).status,401);
 assert.equal((await v.req('/api/providers',b)).status,200);
});
test('real HTTP turn route uses the shared engine, persistent encrypted state and idempotent replies',async t=>{
 const v=await lab(t),a=await v.login(),b=await v.login();
 const body=await v.grant(a);
 body.answer='unit-only-unique-input-9823';
 const r=await v.turn(a,body);
 assert.equal(r.result?.state,'discuss',r.detail);assert.equal(r.result.reactions[0].id,'F');
 assert.equal(v.stats.n,11);
 await v.restart();
 assert(!readFileSync(join(v.dir,'review.sqlite')).includes(body.answer));
 assert.equal((await v.turn(a,body)).result.speaker,'M');assert.equal(v.stats.n,11);
 assert((await v.turn(b,body)).detail);
 const second=await v.turn(a,{...body,seq:2,answer:'wrap',lane:'main',replyTo:1});
 assert.equal(second.result?.state,'ended',second.detail);assert.equal(v.stats.n,20);
 assert.equal(v.store().summary().used.money,20*charge(1500,500));
 assert((await v.turn(a,{...body,seq:3,replyTo:2})).detail);assert.equal(v.stats.n,20);
});
test('expiry and revocation stop an authorized session',async t=>{
 let now=Date.now();
 const v=await lab(t,{clock:()=>now}),a=await v.login(),b=await v.login();
 const payload=await v.grant(a);
 v.store().revoke(a.invite.id);
 assert.equal((await v.req('/api/turn',a,payload)).status,401);
 now+=21*60000;assert.equal((await v.req('/api/providers',b)).status,401);assert.equal(v.stats.n,0);
});

test('two concurrent logins share an atomic cap, including outstanding and unmetered calls',async t=>{
 const limits={requests:4,money:reserveCost(12288)*2};
 const v=await lab(t,{limits,send:async()=>{await wait(15);throw Error()}});
 const a=await v.login(4),b=await v.login(4),one=await v.grant(a),two=await v.grant(b);
 await Promise.all([v.turn(a,one),v.turn(a,one),v.turn(b,two)]);
 const sum=v.store().summary();
 assert.equal(sum.used.n,2);assert.equal(sum.pending,2);assert.equal(v.stats.n,2);
 assert(sum.used.money<=limits.money);
 await v.restart();
 assert((await v.turn(b,two)).detail);
 assert.equal(v.stats.n,2);
});
test('per-code and global request ceilings cannot be renewed by reauthorizing',async t=>{
 const v=await lab(t,{limits:{...standard,requests:3}});
 const a=await v.login(1),b=await v.login(3);
 assert((await v.turn(a,await v.grant(a))).detail);assert.equal(v.stats.n,1);
 assert((await v.turn(a,await v.grant(a))).detail);assert.equal(v.stats.n,1);
 assert((await v.turn(b,await v.grant(b))).detail);assert.equal(v.stats.n,3);
 assert.equal(v.store().summary().used.n,3);
});
test('a single micro-dollar under the call hold denies the first call of that size',async t=>{
 const v=await lab(t);const a=await v.login(50,reserveCost(8192)-1);
 const out=await v.turn(a,await v.grant(a));
 assert.match(out.detail,/额度/);assert.equal(v.stats.n,0);
});
test('a streamed response disconnect cancels outstanding requests and stops later phases',async t=>{
 let aborted=0;
 const v=await lab(t,{send:async(b,o)=>new Promise((_,reject)=>{
  o.signal.addEventListener('abort',()=>{aborted++;reject(Error())},{once:true});
 })});
 const a=await v.login(),body=await v.grant(a);
 const response=await v.req('/api/turn',a,body);
 response.disconnect();
 await wait(100);
 const n=v.stats.n;
 assert(n>0&&n<=4);assert.equal(n,aborted);
 assert.equal(v.store().summary().pending,n);
 await wait(40);assert.equal(v.stats.n,n);
});
test('one failed provider step has no automatic retry and can be resumed explicitly',async t=>{
 let fail=true;
 const v=await lab(t,{send:async b=>{
  if(fail&&JSON.parse(b.messages[1].content).候选){
   fail=false;
   return Response.json({...reply({}),choices:[{finish_reason:'stop',message:{content:'  '}}]});
  }
  return protocol(b);
 }});
 const a=await v.login(),body=await v.grant(a);
 assert.match((await v.turn(a,body)).detail,/空白/);
 assert.equal(v.stats.n,11);
 const result=await v.turn(a,await v.grant(a));
 assert.equal(result.result.state,'discuss');
 assert.equal(v.stats.n,12);
 assert.equal(result.result.inference.filter(x=>x.reused).length,10);
});
test('wrong model and timeout do not create any conversation or use a second provider',async t=>{
 for(const timed of [false,true]){
  const v=await lab(t,{timeout:50,send:async (b,o)=>timed?
   new Promise((_,fail)=>o.signal.addEventListener('abort',()=>fail(Error()),{once:true})):
   Response.json({...reply({}),model:'unknown'})});
  const a=await v.login(),body=await v.grant(a);
  const result=await v.turn(a,body);
  assert.match(result.detail,timed?/超时/:/不符/);
  assert(v.stats.n<=4);assert.equal(v.store().summary().pending,v.stats.n);
 }
});
test('logout, replacing a login and revoking permission invalidate every former grant',async t=>{
 const v=await lab(t),a=await v.login(),body=await v.grant(a);
 await v.req('/api/permission',a,{enabled:false,session:body.session});
 assert((await v.turn(a,body)).detail);
 const login=await v.req('/access',undefined,{code:a.invite.code});
 assert.equal(login.status,200);
 assert.equal((await v.req('/api/providers',a)).status,401);
 assert.equal(v.stats.n,0);
});

test('review web entry through HTTP, explicit permission, streamed simulated receipts and independent logout',async t=>{
 const {JSDOM}=await import('jsdom');
 const {sourceIndex}=await import('../web/council.js');
 const {blank}=await import('./fixture.mjs');
 const pages=blank().pages.map(p=>({...p,title:'p'}));
 const pack={pictures:new Map(),document:{pages,index:sourceIndex(pages),title:'fixture',revision:{pdf:'abc',pptx:'review'}}};
 const v=await lab(t,{pack}),a=await v.login();
 const markup=await (await v.req('/',a)).text();
 const {window:w}=new JSDOM(markup,{url:origin,pretendToBeVisual:true});
 const globals=['document','Event','window','location','sessionStorage','localStorage','HTMLElement','HTMLDialogElement','requestAnimationFrame','cancelAnimationFrame','getComputedStyle'];
 const old=Object.fromEntries([...globals,'fetch','contraReview'].map(k=>[k,globalThis[k]]));
 t.after(()=>{w.close();Object.assign(globalThis,old)});
 for(const k of globals)globalThis[k]=w[k];
 w.HTMLElement.prototype.scrollIntoView=w.scrollTo=()=>{};
 w.HTMLDialogElement.prototype.showModal=function(){this.open=true};
 w.HTMLDialogElement.prototype.close=function(){this.open=false};
 globalThis.fetch=async(url,o={})=>{
  assert(url.startsWith('/'));
  return v.req(url,{cookie:a.cookie,scope:o.headers?.['X-Review-Session']||''},o.body?JSON.parse(o.body):undefined);
 };
 const entry=await (await v.req('/entry.js',a)).text();
 // Same UI modules, skip the tab heartbeat and use the Node module loader for the DOM test.
 const src=entry.replace('setInterval(status,15000);','').replace("typeof BroadcastChannel","typeof NoChannel")
   .replace("await import('/work615.js');","globalThis.contraReview=window.contraReview; await import('"+new URL('../web/work615.js',import.meta.url).href+"');");
 const el=id=>document.getElementById(id),click=id=>el(id).click();
 const until=async test=>{for(let n=0;n<120;n++){if(test())return;await wait(40)}throw Error(el('status')?.textContent||el('release-error')?.textContent||'control timeout')};
 await import('../web/voice.js');
 await import('data:text/javascript;base64,'+Buffer.from(src).toString('base64'));
 await until(()=>!el('prepare').hidden&&el('goal').value);
 assert(el('model-name').textContent.includes(engine.model));
 click('start');await until(()=>!el('meeting').hidden);
 const submit=text=>{el('answer').value=text;el('answer').dispatchEvent(new w.Event('input',{bubbles:true}));click('send')};
 submit('opening');
 assert.equal(v.stats.n,0);
 assert.match(el('modal').textContent,/高强度思考/);
 assert.match(el('modal').textContent,/非思考/);
 click('approve-send');click('confirm-release');
 await until(()=>el('record').textContent.includes('cM'));
 assert.equal(v.stats.n,14);
 click('history');
 assert.match(el('modal').textContent,/请求非思考/);
 assert.match(el('modal').textContent,/请求高强度思考/);
 assert.match(el('modal').textContent,/推理 未报告/);
 click('resume');
 submit('wrap');
 await until(()=>v.stats.n>=25&&!el('answer').value);
 assert.equal(v.store().summary().used.n,25);
 assert(el('signout'));
 assert.equal((await v.req('/logout',a,{})).status,200);
 assert.equal((await v.req('/entry.js',a)).status,401);
});

test('explicit withdrawal stops even a still-connected stream and does not refund unknown charges',async t=>{
 let stopped=0;
 const v=await lab(t,{send:(_,opts)=>new Promise((_,fail)=>{
  opts.signal.addEventListener('abort',()=>{stopped++;fail(Error())},{once:true});
 })});
 const a=await v.login(),body=await v.grant(a);
 const request=await v.req('/api/turn',a,body);
 await v.req('/api/permission',a,{session:body.session,enabled:false});
 assert.match(await request.text(),/取消/);
 assert(v.stats.n>0&&stopped===v.stats.n);
 assert.equal(v.store().summary().pending,stopped);
 assert.equal((await v.req('/api/turn',a,body)).status,403);
});
test('unapproved preset and altered upstream cannot be enabled by an invitation',async t=>{
 const v=await lab(t),a=await v.login();
 const {preset}=await import('../review/config.mjs');
 assert.equal(preset({}),null);
 assert.throws(()=>preset({REVIEW_FOLIO_SHA256:'a'}));
 for(const patch of [{base:'https://different.example'},{model:'unit-only'},{provider:'openai'}]){
  const b={...v.consent,targets:{engine:{...engine,...patch},seatModels:{}}};
  assert.equal((await v.req('/api/permission',a,b)).status,403);
 }
 assert.equal(v.stats.n,0);
});

test('server uses real phase boundaries, records modes and checks the chair separately before closing',async t=>{
 const sent=[];
 const v=await lab(t,{send:async body=>{
  const message=JSON.parse(body.messages[1].content);
  sent.push([body.model,body.thinking.type,body.reasoning_effort,message.当轮?.主持动作]);
  return protocol(body);
 }});
 const a=await v.login(),b=await v.grant(a);
 const first=await v.turn(a,b);
 const final=await v.turn(a,{...b,seq:2,lane:'main',replyTo:1,answer:'wrap'});
 assert.equal(final.result.state,'ended');
 for(const r of [first.result,final.result]){
  assert.equal(r.inference.filter(x=>x.phase==='seat'&&x.effort==='high').length,3);
  for(const m of r.inference){
   assert.equal(m.actual,engine.model);
   assert(Number.isFinite(m.offsetMs)&&m.doneMs>=m.offsetMs);
   if(['check','read','plan'].includes(m.phase))assert.equal(m.thinking,'disabled');
  }
 }
 const host=r=>r.result.inference.find(x=>x.phase==='host');
 assert.equal(host(first).thinking,'disabled');
 assert.equal(host(final).effort,'high');
 assert.equal(final.result.inference.filter(x=>x.hostCheck&&x.phase==='check').length,1);
 assert.deepEqual(sent.at(-1),[engine.model,'disabled',undefined,'闭会']);
 assert.equal(v.store().summary().used.n,20);
});
