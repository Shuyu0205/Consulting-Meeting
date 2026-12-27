import test from 'node:test';
import assert from 'node:assert/strict';
import {pendingItem,publicTurns,trackMeeting} from '../web/agenda.js';
import {sourceIndex,deliberate} from '../web/council.js';
import {requestFor} from '../server/prompts.js';
import {fixture,blank} from './fixture.mjs';
import {resultsOf} from '../web/meeting.js';
const index=sourceIndex(blank().pages);
const refs=['P1.1'];
const item=(key,state='未议',proof='')=>({key,state,label:'item '+key,owner:'F',refs,proof,reason:'r'});
const track=(prior,items,active='A',lane='main')=>trackMeeting(prior,{items,active},[],'answer',lane,index,['M','F','T']);
const initial=track(null,[item('A'),item('B')]);
test('the previous choice stays open when omitted, quoted without evidence or answered in an aside',()=>{
 for(const [items,lane] of [[[],'main'],[[item('A','已回应','private')],'main'],[[item('A','已回应','answer')],'aside']]){
  const book=track(initial,items,'A',lane);
  assert.deepEqual(book.items.filter(pendingItem).map(x=>x.key),['A','B']);
 }
});
test('document facts, explicit responses, deferrals and a new disagreement stay distinct',()=>{
 const book=track(initial,[item('A','已回应','answer'),{...item('X'),refs:['P99.4']}],'B');
 assert.equal(book.active,'B');assert.equal(book.switched,true);assert.equal(book.items.length,2);
 const done=track(book,[item('B','会后核实','answer')],'B');
 assert(!done.items.some(pendingItem));
 assert.equal(track(done,[item('A','分歧')]).items.filter(pendingItem).length,1);
});
test('procedural choices depend on outstanding decisions and verified contributions',()=>{
 const choices=(covered,gaps=[],explicit=false)=>requestFor({provider:'openai',model:'sample'},'host',
  {已覆盖:covered,新增取舍来自:gaps,顾问明确散会:explicit}).schema.properties.move.enum;
 assert(!choices(false).includes('闭会'));
 assert(!choices(true).includes('转题'));
 assert(!choices(true).includes('发言'));
 assert(choices(true,['T']).includes('发言'));
 assert.deepEqual(choices(false,[],true),['闭会']);
});
test('only actually heard interjections enter shared history',()=>{
 const rows=[{reactions:[{id:'F',text:'a',kind:'supplement'},{id:'T',text:'b',kind:'interrupt'}]}];
 assert.deepEqual(publicTurns(rows,{heardAside:false})[0].补充,[['F','a']]);
 assert.deepEqual(publicTurns(rows,{heardAside:true})[0].补充.at(-1),['T','b']);
});

// Symbolic transport fixtures. These marks are never used in a real meeting.
async function exercise(options={}){
 const {r,body}=await fixture();
 const calls=[],started=new Set();
 const {board}=r.setup;
 if(options.large){
  while(board.people.length<8)board.people.push({...board.people[1],id:'X'+board.people.length});
 }
 const candidate=board.people.at(-1).id;
 const previous={seq:1,answer:'old',agenda:{book:initial},positions:[],reactions:[],speaker:'F',text:'old-F',decision:{current:'A'}};
 const run=async(phase,id,input)=>{
  const rec={phase,id,input};
  calls.push(rec);
  if(phase==='read')started.add(id);
  if(phase==='seat'){
   assert(!JSON.stringify(input).includes('bid-'));
   assert.equal(input.会前看法可修正.criterion,id);
  }
  const value={
   read:{refs,criterion:id},
   plan:{active:'B',items:[item('A','已回应','answer'),item('B')],closing:false,anchors:refs,current:'B',topic:'scope'},
   seat:{action:id==='M'?'支持':id==='F'?'插问':'追问',target:'@advisor',issue:'reserved',text:'bid-'+id,reason:'z',refs,
    support:'更支持',trust:'受损',trustReason:'t',answerQuote:id===candidate?'answer':'invisible'},
   host:{move:options.early?'闭会':'转题',pick:candidate,addition:'M',interrupt:'F',refs,bridge:'bridge',focus:'B',met:true,notes:[]},
   check:{fits:true,choice:true,facts:!(options.bad&&id===candidate),conditions:true,authority:true,complete:true,position:true,role:'主责',contribution:'新障碍',reason:'s',missing:'x',evidence:refs}
  }[phase];
  return {value,meta:{seat:id,phase,actual:'test'}};
 };
 if(options.large)r.setup.pages=Array.from({length:50},(_,i)=>({p:i+1,text:('part'+i+'='+'q'.repeat(115)+'。').repeat(5)}));
 const opened=await deliberate(r.setup,[],{}, {...body,answer:'answer'},run,{});
 const {row}=await deliberate(r.setup,[previous],opened.memory,{...body,seq:2,lane:'main',answer:'answer'},run,{});
 return {row,candidate,calls,started,index:sourceIndex(r.setup.pages)};
}
test('a verified handoff delivers the invited seat, its support and its interruption',async()=>{
 const {row,candidate,calls}=await exercise();
 assert.equal(row.state,'transition');assert.equal(row.speaker,candidate);
 assert.equal(row.text,'bid-'+candidate);assert.deepEqual(row.reactions.map(r=>r.kind),['supplement','interrupt']);
 assert(!calls.some(c=>c.phase==='check'&&c.input.当轮.转入新议题&&c.input.当轮.主持动作));
});
test('a rejected bid cannot speak or move its stance',async()=>{
 const {row,candidate}=await exercise({bad:true});
 assert.notEqual(row.speaker,candidate);
 assert(!row.positions.find(p=>p.id===candidate).assessed);
});
test('attempted early closure cannot exhaust the wider remit, with independent state updates',async()=>{
 const {row,candidate}=await exercise({early:true});
 assert.equal(row.state,'transition');assert.equal(row.speaker,candidate);
 const p=row.positions.find(z=>z.id===candidate);
 assert.deepEqual([p.support,p.trust],[0,-1]);
 assert.equal(row.positions.find(z=>z.id==='F').support,1);
});
test('each seat covers all chunks exactly once and retains its own memory on the next turn',async()=>{
 const {calls,started,index,row}=await exercise({large:true});
 assert.equal(started.size,8);assert.equal(row.speaker,'X7');
 for(const id of started){
  const seen=calls.filter(c=>c.phase==='read'&&c.id===id).flatMap(c=>Object.keys(c.input.本段));
  assert.deepEqual(seen,index.map(x=>x.key));
 }
});
test('minutes attribute a transition to the new issue without losing or double-counting an earlier position',()=>{
 const row=(key,n)=>({agenda:{book:{active:key}},seq:n,state:n===2?'transition':'discuss',positions:[{id:'F',assessed:true,issue:'reserved',reason:'item'+n}]});
 assert.deepEqual(resultsOf([row('a',1),row('b',2),row('b',3)]).reserved.map(r=>r.n),[3,1]);
});
