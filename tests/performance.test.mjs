import {test} from 'node:test';
import assert from 'node:assert/strict';
import {setImmediate as tick} from 'node:timers/promises';
import {requestFor} from '../server/prompts.js';
import {fixture,blank} from './fixture.mjs';
import {engine} from '../review/meeting.mjs';
import {deliberate} from '../web/council.js';

const standard={已覆盖:false,新增取舍来自:[],候选:[{action:'补充'}]};
test('official Pro binds thought mode to phase, with high reasoning for judgment, disputes and summation',()=>{
 for(const phase of ['read','plan','check','host','seat','probe']){
  const {body,stage}=requestFor(engine,phase,standard);
  const fast=!['seat','probe'].includes(phase);
  assert.equal(body.model,engine.model);
  assert.equal(body.response_format.type,'json_object');
  assert.equal(body.thinking.type,fast?'disabled':'enabled');
  assert.equal(body.reasoning_effort,fast?undefined:'high');
  assert.equal(stage.timeoutMs,fast?phase==='check'?75000:90000:150000);
 }
 for(const condition of [{已覆盖:true},{顾问明确散会:true},{候选:[]},{候选:[{action:'反对'}]},{候选:[{value:'新障碍'}]},{整场审议记录:{items:[{state:'分歧'}]}}]){
  const {body}=requestFor(engine,'host',{...standard,...condition});
  assert.equal(body.thinking.type,'enabled');assert.equal(body.reasoning_effort,'high');
  assert.equal(body.max_tokens,12288);
 }
});
test('shared prefix reordering preserves full input and cannot affect other providers or models',()=>{
 for(const phase of ['seat','check']){
  const mk=id=>({本职:id,当轮:'a',已公开讨论:['h'],反馈目标:'b',可查原文:{P:id}});
  const pro=id=>requestFor(engine,phase,mk(id)).body.messages[1].content;
  assert.deepEqual(JSON.parse(pro('x')),mk('x'));
  assert.equal(pro('x').split('本职')[0],pro('y').split('本职')[0]);
  const input=mk('carrier');
  for(const other of [{...engine,model:'other'},{...engine,base:'https://example.org'}]){
   const {body,stage}=requestFor(other,phase,input);
   assert.equal(body.messages[1].content,JSON.stringify(input));
   assert.equal(body.thinking,undefined);assert.equal(stage,undefined);
  }
  const {body}=requestFor({provider:'openai',model:'gpt-6.2-sol'},phase,input);
  assert.equal(body.input,JSON.stringify(input));assert.equal(body.reasoning.effort,'low');assert(body.text.format.strict);
 }
});

const refs=['P1.1'];
function sample(phase,seat,input){
 return {
  read:{criterion:seat,refs},
  plan:{active:'a',items:[{key:'a',owner:'M',label:'a',state:'未议',proof:'',refs}],anchors:refs,current:'a',topic:'scope'},
  seat:{action:'补充',issue:'reserved',text:'private-bid-'+seat,answerQuote:'',target:'@advisor',refs,reason:'z'},
  check:{facts:true,complete:true,conditions:true,choice:true,authority:true,position:true,fits:true,role:'关联',contribution:'确认边界',reason:'a',missing:'n',evidence:refs},
  host:{move:'发言',pick:'M',addition:'',interrupt:'',why:'z',focus:'a',bridge:'',refs,met:false,notes:[]}
 }[phase];
}
test('an early seat can be checked before a slow peer finishes reading, with the same in-room outcome',async()=>{
 const {body}=await fixture();
 const exercise=async overlap=>{
  const setup=blank(),seen=[];
  const slow=Promise.withResolvers();
  const done=deliberate(setup,[],{},body,async(phase,seat,input)=>{
   if(phase==='read'&&seat==='B')await slow.promise;
   if(phase==='seat'){
    assert.equal(input.会前看法可修正.criterion,seat);
    assert(!JSON.stringify(input).includes('private-bid-'));
    assert(seen.includes('plan')&&seen.includes('read'+seat));
   }
   if(phase==='host')assert.equal(seen.filter(x=>x.startsWith('check')).length,4);
   seen.push(phase+seat);
   return {value:sample(phase,seat,input),meta:{seat,phase,actual:'unit'}};
  },{},{overlap});
  await tick();
  assert.equal(seen.includes('checkF'),overlap);assert(!seen.includes('seatB')&&!seen.includes('hostM'));
  slow.resolve();
  const {row}=await done;
  assert.equal(row.inference.length,14);
  const {seconds,inference,...substance}=row;return substance;
 };
 assert.deepEqual(await exercise(false),await exercise(true));
});

test('long 8-seat pipelines respect the four-job limit, full independent multi-part reads and seat isolation',async()=>{
 const {body}=await fixture(),setup=blank();
 const people=setup.board.people;
 while(people.length<8)people.push({...people[1],id:'U'+people.length});
 setup.pages=Array.from({length:32},(_,i)=>({p:i+1,text:'a'.repeat(980)}));
 let peak=0,n=0;
 const count=new Map();
 const {row}=await deliberate(setup,[],{},body,async(phase,seat,input)=>{
  if(phase!=='plan'){n++;peak=Math.max(peak,n)}
  await tick();
  if(phase==='read'){
   const k=count.get(seat)||0;
   if(k)assert.equal(input.此前研读.criterion,seat);
   count.set(seat,k+1);
  }
  if(phase==='seat'){assert.equal(count.get(seat),2);assert.equal(input.会前看法可修正.criterion,seat)}
  if(phase!=='plan')n--;
  return {value:sample(phase,seat,input),meta:{phase,seat,actual:'unit'}};
 },{},{overlap:true});
 assert.equal(peak,4);assert.equal(count.size,8);
 assert.equal(row.positions.length,8);assert.equal(row.inference.length,34);
});
test('failed reading stops the queue even if the plan has not returned',async()=>{
 const {body}=await fixture(),setup=blank();
 const people=setup.board.people;
 while(people.length<8)people.push({...people[1],id:'U'+people.length});
 const slow=Promise.withResolvers(),log=[];
 const done=deliberate(setup,[],{},body,async(phase,seat,input)=>{
  log.push(phase+seat);
  if(phase==='read'&&seat==='M')throw Error('offline sample');
  await slow.promise;
  return {value:sample(phase,seat,input),meta:{phase,seat,actual:'unit'}};
 },{},{overlap:true});
 await assert.rejects(done,/offline sample/);
 slow.resolve();await tick();await tick();
 assert.equal(log.length,5);assert(!log.some(x=>x.startsWith('seat')));
});

test('private Worker keeps individual model routes and marks the actual mode and usage, no live network',async t=>{
 const {req,r}=await fixture();
 await req('credentials',{base:engine.base,key:'engineering-fixture-local'});
 const incoming=[];
 t.mock.method(globalThis,'fetch',async(url,opts)=>{
  const b=JSON.parse(opts.body);incoming.push([url,b]);
  const phase=b.input?b.text.format.name.slice(8):JSON.parse(b.messages[1].content).sample;
  const v={...sample(phase,'F',{}),...(phase==='check'?{}:{hint:'hint',trust:'保持',support:'保持',trustReason:''})};
  const content=JSON.stringify(v);
  return Response.json(b.input?{model:b.model,status:'completed',output:[{content:[{type:'output_text',text:content}]}]}:
   {model:b.model,choices:[{finish_reason:'stop',message:{content}}],usage:{prompt_tokens:123,completion_tokens:100,prompt_cache_hit_tokens:48,completion_tokens_details:{reasoning_tokens:b.thinking.type==='enabled'?25:0}}});
 });
 r.targets.seatModels.F=engine;
 const {token}=await req('permission',{...r,enabled:true,confirmBilling:true});
 const send=(seat,phase)=>req('infer',{...r,releaseToken:token,seat,phase,input:{sample:phase}});
 const seat=await send('F','seat'),check=await send('F','check'),other=await send('M','seat');
 assert.equal(seat.meta.actual,engine.model);assert.equal(seat.meta.reportedReasoning,25);
 assert.equal(check.meta.thinking,'disabled');assert.equal(check.meta.reportedReasoning,0);
 assert.equal(check.meta.tokens.cached,48);assert.equal(check.meta.timeoutMs,75000);
 assert.equal(other.meta.actual,r.targets.engine.model);
 assert.equal(incoming.length,3);assert.equal(incoming[2][1].reasoning.effort,'low');
});

test('simulation only: crossed stragglers overlap; uniform service times yield no scheduling win',async t=>{
 // This is a virtual clock, not a throughput, network or model prediction.
 async function timing(overlap,crossed){
  const {body}=await fixture(),setup=blank(),events=[];
  let now=0,stop=false;
  const job=deliberate(setup,[],{},body,(phase,seat,input)=>{
   const cost=phase==='plan'?10:phase==='read'?(seat==='B'||!crossed?80:20):
    phase==='seat'?(seat==='M'||!crossed?80:20):phase==='check'?10:15;
   return new Promise(resolve=>events.push({at:now+cost,resolve:()=>resolve({
    value:sample(phase,seat,input),meta:{phase,seat,actual:'unit'}
   })}));
  },{},{overlap}).finally(()=>{stop=true});
  for(let i=0;i<50&&!stop;i++){
   await tick();if(stop)break;
   assert(events.length);
   now=Math.min(...events.map(e=>e.at));
   for(let j=events.length-1;j>=0;j--)if(events[j].at===now)events.splice(j,1)[0].resolve();
  }
  assert(stop);
  assert.equal((await job).row.inference.length,14);
  return now;
 }
 const base=await timing(false,true),mixed=await timing(true,true);
 const same=await timing(false,false),uniform=await timing(true,false);
 assert.deepEqual([base,mixed,same,uniform],[185,125,185,185]);
 t.diagnostic('virtual units, crossed '+base+' -> '+mixed+', uniform '+same+' -> '+uniform);
});
