import test from 'node:test';
import assert from 'node:assert/strict';
import {fixture} from './fixture.mjs';
import {initialBoard,resultsOf,closed} from '../web/meeting.js';
import {deliberate} from '../web/council.js';
import {client,endTab} from '../web/client.js';
import {table} from '../web/table615.js';
import app from '../dist/server/index.js';
import {setTimeout as sleep} from 'node:timers/promises';

// Protocol fixtures only. No product dialogue or material in the suite.
function response(phase,seat,input,mode='normal'){
 const refs=['P1.1'],foreign=mode==='bad';
 const id=seat;
 const bridge=input.当轮?.主持动作;
 return {
  read:{inclination:'r',criterion:id,open:'O',refs},
  plan:{active:'a',items:[{key:'a',label:'x',owner:'F',refs:['P1.1'],state:mode==='normal'||mode==='next'?'未议':'已回应',proof:'input A',reason:'x'}],endQuote:'',track:'k',topic:'scope',current:'k',change:'提出',delta:'',retired:'',conditions:[],unknowns:[],anchors:refs,closing:false},
  seat:{reason:'R',action:mode==='quiet'?'听取':'补充',text:mode==='quiet'?'':'T'+id,target:'@advisor',issue:'reserved',trust:'保持',support:'保持',trustReason:'',answerQuote:'',refs,hint:'h'},
  check:{fits:true,choice:true,facts:!foreign,conditions:true,authority:mode!=='authority',complete:true,position:true,role:'关联',contribution:bridge==='闭会'?'确认边界':'取舍主张',reason:'ok',missing:bridge==='闭会'?'':'n',evidence:refs},
  host:{move:mode==='normal'?'发言':mode==='quiet'?'暂缓':mode==='next'?'转题':'闭会',pick:mode==='next'?'':'M',addition:'F',interrupt:'',why:'w',focus:'y',bridge:'bridge',refs,met:true,notes:[]}
 }[phase];
}
test('no authority, missing facts, listening, agenda transition and close stay distinct',async()=>{
 const {body,r}=await fixture();
 for(const [mode,state] of Object.entries({bad:'withheld',authority:'withheld',quiet:'listening',next:'transition',finish:'ended'})){
  const {row}=await deliberate(r.setup,[],{},body,async(phase,seat,input)=>({value:response(phase,seat,input,mode),meta:{phase,seat,actual:'test'}}),{});
  assert.equal(row.state,state);
  if(['withheld','listening'].includes(state))assert.equal(row.text,'');
  if(state==='withheld')assert.ok(row.positions.every(p=>!p.assessed));
  if(closed(row))assert.equal(row.speaker,r.setup.board.highest);
 }
});
test('minutes suppress unspoken quotes and superseded opinions',()=>{
 const make=(issue,seq)=>({seq,state:'discuss',decision:{track:'k'+seq},positions:[{id:'F',assessed:true,reason:'x'+seq,issue}],reactions:[],notes:[{n:seq,id:'M',quote:'unverified',group:'actions'}]});
 const rows=[make('reserved',1),make('ready',2)];
 assert.equal(resultsOf(rows).reserved.length,0);
 assert.equal(resultsOf(rows).actions.length,0);
 rows[0].state='transition';
 assert.equal(resultsOf(rows).reserved.length,1);
});
test('room renders every configured seat in all supported sizes',()=>{
 for(let size=3;size<=8;size++){
  const board=initialBoard();
  while(board.people.length<size)board.people.push({...board.people[1],id:'t'+board.people.length});
  board.people.length=size;
  board.relations=board.relations.filter(x=>board.people.some(p=>p.id===x.from));
  const positions=board.people.map(p=>({id:p.id,support:p.support,trust:0,issue:'open'}));
  const s=table({board,positions,past:positions,ask:{speaker:'F',topic:'scope'},animate:false});
  for(const p of board.people)assert.ok(s.includes('data-id="'+p.id+'"'));
 }
});
test('owner material and page routes deny callers without user identity',async()=>{
 for(const url of ['/material/index.json','/material/0/1.webp']){
  assert.equal((await app.fetch(new Request('https://site.example'+url),{})).status,401);
 }
});
test('withdrawn floor can be revisited without duplicating advisor turns or re-reading',async t=>{
 const {env,r,body}=await fixture(),local=new Map(),origin='https://site.example';
 Object.defineProperty(globalThis,'sessionStorage',{configurable:true,value:{getItem:k=>local.get(k),setItem:(k,v)=>local.set(k,v),removeItem:k=>local.delete(k)}});
 let mode='bad',reads=0;
 t.mock.method(globalThis,'fetch',async(url,opts)=>{
  if(url.startsWith('/api/'))return app.fetch(new Request(origin+url,{...opts,headers:{...opts.headers,'oai-authenticated-user-id':'owner',Origin:origin}}),env);
  const q=JSON.parse(opts.body),phase=q.text.format.name.slice(8),input=JSON.parse(q.input);
  if(phase==='read')reads++;
  const value=response(phase,input.本职?.id||input.本席?.id||'M',input,mode);
  return Response.json({model:q.model,status:'completed',output:[{content:[{type:'output_text',text:JSON.stringify(value)}]}]});
 });
 const {session}=await client('open',{case:'u-empty',board:r.setup.board,goal:'x',purpose:'review'},r.setup);
 const targets=r.targets;
 const {token:releaseToken}=await client('permission',{session,enabled:true,confirmBilling:true,targets});
 const send=async revisit=>{
  const {job}=await client('turn',{...body,session,targets,releaseToken,revisit});
  for(let i=0;i<120;i++){
   const s=await client('job/'+job);
   if(s.state==='done')return s.result;
   if(s.state!=='running')throw Error(s.detail);
   await sleep(10);
  }throw Error('timeout');
 };
 assert.equal((await send(false)).state,'withheld');
 mode='finish';
 assert.equal((await send(true)).state,'ended');
 assert.equal((await client('state/'+session)).results.length,1);
 assert.equal(reads,3);
 await assert.rejects(send(true));
 endTab();
});
