import {test} from 'node:test';
import assert from 'node:assert/strict';
import {fixture,blank} from './fixture.mjs';
const sample={...blank(),id:'test'};
import {client,endTab} from '../web/client.js';
import {slideTexts} from '../web/sources.js';
import {requestFor,parseReply} from '../server/prompts.js';
import entry from '../dist/server/index.js';
import {setTimeout as sleep} from 'node:timers/promises';
import {readFile} from 'node:fs/promises';
const origin='https://site.example';
test('Private API requires identity and a same-origin request',async()=>{
 const {env}=await fixture();
 for(const [headers,status] of [[{},401],[{'X-Contra':'615','oai-authenticated-user-id':'u',Origin:'https://unrelated.example'},403],[{'X-Contra':'615','oai-authenticated-user-id':'owner'},200]]){
  const r=await entry.fetch(new Request(origin+'/api/providers',{headers}),env);
  assert.equal(r.status,status);assert.doesNotMatch(await r.text(),/placeholder-not-real/);
 }
});
test('Deployed archive serves all assets, dynamic imports and PDF worker',async()=>{
 const base=await entry.fetch(new Request(origin),{});
 assert.equal(base.status,200);
 const html=await base.text();
 assert.match(html,/中国好客户/);
 const paths=[...html.matchAll(/(?:src|href)="\.\/([^"]+)"/g)].map(x=>x[1]);
 for(const name of [...paths,'client.js','ui.js','council.js','table615.js','providers615.js','pdf.worker.min.mjs','decks.js']){
  const r=await entry.fetch(new Request(origin+'/'+name),{});
  assert.equal(r.status,200);const content=await r.text();assert.ok(content.length>40);
  if(name!=='decks.js'&&!name.endsWith('mjs'))assert.equal(content,await readFile('web/'+name,'utf8'));
 }
 assert.equal((await entry.fetch(new Request(origin+'/.openai/hosting.json'),{})).status,404);
});
test('Provider and account isolation, list, secret replacement/deletion',async t=>{
 const {req,r,db}=await fixture();
 const m={provider:'compatible',credential:'DeepSeek',base:'https://api.deepseek.com',model:''};
 const k='test-only-anonymous-provider';
 const meta=await req('credentials',{base:m.base,key:k});
 assert.equal(meta.providers[1].configured,true);
 assert.equal(JSON.stringify(meta).includes(k),false);
 assert.equal(db.prepare('SELECT box FROM vault').get().box.includes(k),false);
 assert.equal((await req('providers',null,'another')).providers[1].configured,false);
 const seen=[];
 t.mock.method(globalThis,'fetch',async (url,opts)=>{
  seen.push(url);assert.equal(opts.redirect,'error');
  assert.equal(opts.headers.Authorization,'Bearer '+(url.includes('deepseek')?k:'placeholder-not-real'));
  return Response.json({data:[{id:'chat-synthetic'}]});
 });
 assert.deepEqual((await req('models',m)).models,['chat-synthetic']);
 await req('models',r.targets.engine);
 await assert.rejects(req('models',{...m,base:'https://another.example'}));
 await assert.rejects(req('models',{...m,credential:'OpenAI'}));
 for(const base of ['https://127.0.0.1','http://invalid.test','https://x@a.com','https://api.openai.com/v1','https://test.com?url=x']){
  await assert.rejects(req('credentials',{base,key:k}));
 }
 await req('credentials',{remove:true,base:m.base});
 await assert.rejects(req('models',m));
 assert.equal(seen.length,2);
});
test('No data to inference before approval or after a route, page or owner change',async t=>{
 const {req,r}=await fixture();
 let calls=0;
 t.mock.method(globalThis,'fetch',()=>{calls++;throw Error()});
 const b={...r,seat:'',phase:'plan',input:{}};
 await assert.rejects(req('infer',b));
 const {token}=await req('permission',{...r,enabled:true,confirmBilling:true});
 b.releaseToken=token;
 await assert.rejects(req('infer',b,'other'));
 const other=structuredClone(b);other.targets.engine.model='another';
 await assert.rejects(req('infer',other));
 const mod=structuredClone(b);mod.setup.pages[1].text+='!';
 await assert.rejects(req('infer',mod));
 await req('permission',{session:r.session,enabled:false});
 await assert.rejects(req('infer',b));
 assert.equal(calls,0);
});
test('OpenAI and compatible protocols are distinct and fail closed on incomplete replies',()=>{
 const {schema,body,path}=requestFor({provider:'compatible',model:'test'},'probe',{});
 assert.equal(path,'/chat/completions');assert.equal(body.response_format.type,'json_object');
 assert.deepEqual(parseReply({choices:[{finish_reason:'stop',message:{content:'{"ok":true}'}}]},schema),{ok:true});
 assert.throws(()=>parseReply({choices:[{finish_reason:'length',message:{content:'{"ok":true}'}}]},schema));
 const o=requestFor({provider:'openai',model:'gpt-6.2-sol'},'probe',{});
 assert.equal(o.path,'/responses');assert.equal(o.body.store,false);
});
test('Slide index omits out-of-bounds objects',()=>{
 const row=(text,x)=>({slideIndex:0,text,bounds:{x,y:20,w:30,h:10}});
 assert.deepEqual(slideTexts({slides:[{}],width:100,height:60},[row('shown',30),row('outside',120)]),['shown']);
});
test('6.15 client jobs exercise hosted Worker permission, three readings, independent opinions, citations, cancel and model switching',async t=>{
 const {env,r,body}=await fixture();
 const storage=new Map();
 Object.defineProperty(globalThis,'sessionStorage',{configurable:true,value:{getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v),removeItem:k=>storage.delete(k)}});
 const calls=[];
 t.mock.method(globalThis,'fetch',async(url,opts)=>{
  if(url.startsWith('/api/'))return entry.fetch(new Request(origin+url,{...opts,headers:{...opts.headers,'oai-authenticated-user-id':'owner',Origin:origin}}),env);
  if(!url.startsWith('https://api.openai.com/'))throw Error();
  const q=JSON.parse(opts.body),phase=q.text.format.name.slice(8);
  const input=JSON.parse(q.input);
  calls.push({phase,id:input.本席?.id||input.本职?.id,model:q.model});
  if(phase==='seat')assert.equal(input.会前看法可修正.criterion,input.本席.id);
  const value={plan:{active:'a',items:[{key:'a',label:'x',owner:'F',refs:['P1.1'],state:'未议',proof:'',reason:'x'}],endQuote:'',track:'t',topic:'scope',current:'v1',change:'提出',delta:'',retired:'',conditions:[],unknowns:[],anchors:['P3.3'],closing:false},
  read:{inclination:'待核实',criterion:input.本职?.id,open:'w',refs:['P3.3']},
  seat:{reason:'有条件',action:'补充',text:'保留调整建议'+input.本席?.id,target:'@advisor',issue:'reserved',trust:'保持',support:'保持',trustReason:'',answerQuote:'',refs:['P3.3'],hint:'调整顺序'},
  host:{move:'发言',pick:'M',addition:'',interrupt:'',why:'ok',focus:'v1',bridge:'',refs:[],met:false,notes:[]},check:{fits:true,choice:true,facts:true,conditions:true,authority:true,complete:true,position:true,role:'关联',contribution:'取舍主张',reason:'依据',missing:'影响先后',evidence:['P3.3']}}[phase];
  return Response.json({model:q.model,status:'completed',output:[{content:[{type:'output_text',text:JSON.stringify(value)}]}]});
 });
 const profile=await client('catalog');
 assert.ok(profile.externalInference);
 const {session,workload}=await client('open',{case:sample.id,board:r.setup.board,goal:sample.goal,purpose:'planning'},sample);
 assert.equal(workload,11);
 const submit=async (n,targets)=>{
  const {token}=await client('permission',{session,enabled:true,confirmBilling:true,targets});
  const {job}=await client('turn',{...body,session,seq:n,targets,releaseToken:token,lane:n===1?'opening':'main'});
  return job;
 };
 const wait=async job=>{
  for(let i=0;i<100;i++){
   const status=await client('job/'+job);
   if(status.state==='done')return status.result;
   if(status.state!=='running')throw Error(status.detail);
   await sleep(15);
  }throw Error('timeout');
 };
 const first=await wait(await submit(1,r.targets));
 assert.equal(first.positions.length,3);assert.equal(first.speaker.length,1);assert.deepEqual(first.refs,[3]);
 assert.equal(calls.length,11);
 assert.equal(new Set(calls.filter(c=>c.phase==='read').map(c=>c.id)).size,3);
 const targets=structuredClone(r.targets);
 targets.seatModels.T={...targets.engine,model:'alternate-snapshot'};
 await wait(await submit(2,targets));
 assert.equal(calls.length,19);
 assert.equal(calls.filter(c=>c.model==='alternate-snapshot').length,2);
 const cancel=await submit(3,targets);await client('cancel',{job:cancel});
 assert.equal((await client('state/'+session)).results.length,2);
 assert.deepEqual((await client('job/'+cancel)).state,'cancelled');
 endTab();
});

test('compact authorized calls reject altered setup fingerprints, chairs or model destinations before transport',async t=>{
 const {req,r}=await fixture();
 let sent=0;
 t.mock.method(globalThis,'fetch',()=>{sent++;throw Error()});
 const {token:releaseToken}=await req('permission',{...r,enabled:true,confirmBilling:true});
 const setupHash=btoa(String.fromCharCode(...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(r.setup))))));
 const compact={...r,setupHash,setup:{board:r.setup.board},releaseToken,phase:'seat',seat:'F',input:{}};
 await assert.rejects(req('infer',{...compact,setupHash:'other'}));
 const altered=structuredClone(compact);
 altered.setup.board.highest='T';
 await assert.rejects(req('infer',altered));
 const target=structuredClone(compact);
 target.targets.seatModels.F={...r.targets.engine,model:'unconfirmed'};
 await assert.rejects(req('infer',target));
 assert.equal(sent,0);
});

test('a cancelled authorized call cannot begin upstream work during key resolution',async t=>{
 const {env,r,req}=await fixture();
 const {token:releaseToken}=await req('permission',{...r,enabled:true,confirmBilling:true});
 let count=0;
 t.mock.method(globalThis,'fetch',()=>{count++;throw Error()});
 const ctrl=new AbortController();
 const request=new Request(origin+'/api/infer',{method:'POST',signal:ctrl.signal,
  headers:{'Content-Type':'application/json','X-Contra':'615',Origin:origin,'oai-authenticated-user-id':'owner'},
  body:JSON.stringify({...r,releaseToken,phase:'plan',seat:'',input:{}})});
 const pending=entry.fetch(request,env);
 ctrl.abort();
 assert(!(await pending).ok);
 assert.equal(count,0);
});
