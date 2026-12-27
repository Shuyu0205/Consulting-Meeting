import {JSDOM} from 'jsdom';
import {readFileSync} from 'node:fs';
import {blank,fixture} from './fixture.mjs';
import app from '../dist/server/index.js';
import {setTimeout as wait} from 'node:timers/promises';
import assert from 'node:assert/strict';
import {sourceIndex} from '../web/council.js';
const {env}=await fixture();
const pages=blank().pages.map(p=>({...p,title:'page '+p.p}));
const mockPack={pages,index:sourceIndex(pages),revision:{pdf:'a',pptx:'b'},title:'unit'};
const origin='https://unit.example';
// DOM events only. No layout engine, microphone or network provider participates.
const {window:w}=new JSDOM(readFileSync('web/work615.html','utf8'),{url:origin,pretendToBeVisual:true});
w.HTMLDialogElement.prototype.showModal=function(){this.open=true};
w.HTMLDialogElement.prototype.close=function(){this.open=false};
w.HTMLElement.prototype.scrollIntoView=function(){};
w.scrollTo=()=>{};
w.addEventListener('error',e=>{console.error(e.message);process.exit(1)});
for(const name of ['document','Event','Option','window','location','sessionStorage','localStorage','HTMLElement','HTMLDialogElement','requestAnimationFrame','cancelAnimationFrame','getComputedStyle'])globalThis[name]=w[name];
const size=+process.argv[2],calls=[];
let layer=0,lead='F',extra='M',aside='T',people=[];
const q=s=>document.querySelector(s),el=id=>document.getElementById(id),all=s=>[...document.querySelectorAll(s)];
const click=id=>{assert(el(id),'missing '+id);assert(!el(id).disabled,'disabled '+id);el(id).click()};
const type=(id,text)=>{const b=el(id);b.value=text;b.dispatchEvent(new w.Event('input',{bubbles:true}))};
const until=async test=>{for(let i=0;i<120;i++){if(test())return;await wait(50)}throw Error('timeout waiting for a control')};
globalThis.fetch=async (url,opts={})=>{
 if(url==='/material/index.json')return Response.json(mockPack);
 if(url.startsWith('/')){
  if(url==='/api/infer'){
   const packet=JSON.parse(opts.body);
   assert(!packet.setup.pages&&!packet.setup.index&&packet.setupHash);
  }
  if(url==='/api/permission'&&JSON.parse(opts.body).enabled){
   people=JSON.parse(opts.body).setup.board.people.map(p=>p.id);assert.equal(people.length,size);
   if(size>=5){lead=people.at(-1);aside=people.at(-2)}
  }
  return app.fetch(new Request(origin+url,{...opts,headers:{...opts.headers,'oai-authenticated-user-id':'owner',Origin:origin}}),env)
 }
 assert(url==='https://api.openai.com/v1/responses');
 const payload=JSON.parse(opts.body),i=JSON.parse(payload.input),phase=payload.text.format.name.slice(8);
 if(phase==='plan')layer++;
 const id=i.本职?.id||i.本席?.id||'M',part=i.当轮;
 const refs=['P3.1'],first=layer===1;
 calls.push([phase,id,i.本轮?.顾问||part?.顾问||part?.answer||'',payload.model]);
 const value={plan:{active:'A',items:[{key:'A',label:'choice',owner:lead,refs,state:'待回应',proof:'',reason:'r'}],endQuote:'',track:'topic',topic:'scope',current:'focus',change:'提出',delta:'',retired:'',conditions:[],unknowns:[],anchors:refs,closing:false},
 read:{inclination:'r',criterion:id,open:'o',refs},
 seat:{reason:'basis',action:first&&id===aside?'插问':id===extra?'支持':'追问',text:'text-'+id+layer,target:'@advisor',issue:'open',trust:id===lead?'增加':'保持',support:id===lead?'更支持':'保持',trustReason:'reason',answerQuote:part?.顾问||'',refs,hint:'hint'},
 check:{fits:true,choice:true,facts:true,conditions:true,authority:true,complete:true,position:true,role:'主责',contribution:'取舍主张',reason:'why',missing:'gap',evidence:refs},
 host:{move:'发言',pick:lead,addition:extra,interrupt:first?aside:'',why:'host',focus:'focus',bridge:'',refs,met:false,notes:[]}}[phase];
 return Response.json({model:payload.model,status:'completed',output:[{content:[{type:'output_text',text:JSON.stringify(value)}]}]});
}
await import('../web/voice.js');
await import('../web/work615.js');
await until(()=>!el('prepare').hidden&&el('goal').value);
assert.equal(all('#roster [data-edit]').length,4);
if(size===3){q('#roster [data-edit="B"]').click();click('remove-person');click('confirm-remove')}
while(all('#roster [data-edit]').length<size){
 click('add-person');q('[data-preset]').click();q('#person-form [type=submit]').click();
 assert(!el('modal').open,el('person-error')?.textContent);
}
click('start');await until(()=>!el('meeting').hidden);
assert.equal(all('#room [data-id]').length,size);
const mood=id=>q('#room [data-id="'+id+'"]').dataset.expression;
const before=Object.fromEntries(all('#room [data-id]').map(p=>[p.dataset.id,+p.dataset.support]));
const initialMood=Object.fromEntries(all('#room [data-id]').map(p=>[p.dataset.id,mood(p.dataset.id)]));
el('jump').value='3';el('jump').onchange({target:el('jump')});click('enlarge');
q('[data-pin]').click(); q('[data-take]').click();assert(el('answer').value.includes('P3'));assert.equal(calls.length,0);
type('answer','opening');click('send');el('approve-send').click();click('confirm-release');
await until(()=>el('record').textContent.includes('text-'+lead+1));
assert(el('record').textContent.includes('text-'+extra+1));
assert.equal(q('#room [data-id="'+lead+'"]').dataset.trust,'1');
assert.equal(q('#room [data-id="'+lead+'"]').dataset.issue,'open');
assert(Object.keys(initialMood).some(id=>initialMood[id]!==mood(id)));
assert.equal(q('#room [data-id="'+lead+'"]').dataset.support,String(Math.min(before[lead]+1,2)));
click('decision');assert(el('modal').textContent.includes('整场审议'));q('[data-act=close]').click();
const draft='Unsubmitted main draft, private。';
el('answer').focus();type('answer',draft);
await until(()=>document.body.classList.contains('has-aside'));
assert.equal(el('aside-answer').value,'');assert.equal(el('answer').value,draft);
type('aside-answer','side draft');click('defer');click('return-aside');assert.equal(el('aside-answer').value,'side draft');
const trips=calls.length;
click('model-settings');await until(()=>el('api-model'));
q('[data-provider="compatible"]').click();
assert.equal(el('api-model').value,'deepseek-v4-pro');
assert.equal(el('api-base').value,'https://api.deepseek.com');
assert.equal(el('vault-key').value,'');
type('api-base','https://different.example');
assert.equal(el('api-model').value,'');
q('[data-provider="openai"]').click();
type('api-model','unit-new');click('apply-engine');await until(()=>el('model-name').textContent.includes('unit-new'));
assert.equal(el('answer').value,draft);assert.equal(el('aside-answer').value,'side draft');
click('aside-send');assert.equal(trips,calls.length);click('approve-send');click('confirm-release');await until(()=>el('record').textContent.includes('text-'+lead+2));
assert.equal(el('answer').value,draft);assert.equal(el('aside-answer').value,'');
assert(!JSON.stringify(calls).includes(draft));assert(calls.length>trips);assert(calls.slice(trips).every(c=>c[3]==='unit-new'));
click('end');click('finish-now');await until(()=>el('modal').textContent.includes('离场')||el('continuation').textContent.includes('会议已结束'));
console.log({size,lead,aside,extra,phases:calls.length,restored:true,ended:true});w.close();process.exit(0)
