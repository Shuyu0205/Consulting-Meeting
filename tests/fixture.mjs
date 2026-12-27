import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {encrypt,handle} from '../server/service.js';
import {initialBoard} from '../web/meeting.js';
export function blank(){
 return {board:initialBoard(),pages:[1,2,3].map(p=>({p,text:'node'+p+'a。node'+p+'b。node'+p+'c。'})),purpose:'planning',goal:'scope',constraint:'',outcome:''};
}
export async function fixture(secret='placeholder-not-real'){
 const db=new DatabaseSync(':memory:');
 db.exec(readFileSync(new URL('../drizzle/0000_meeting.sql',import.meta.url),'utf-8'));
 const env={DB:{prepare(q){return {bind(...args){const st=db.prepare(q);return {run:()=>st.run(...args),first:()=>st.get(...args),all:()=>({results:st.all(...args)})}}}},batch:batch=>batch.map(q=>q.run())},CONTRA_VAULT:btoa(String.fromCharCode(...crypto.getRandomValues(new Uint8Array(32))))};
 env.CONTRA_OPENAI_SEALED=await encrypt(env,'contra-615/openai/binding',secret);
 function req(path,data,user='owner'){
  return handle(new Request('https://site.example/api/'+path,{headers:{'X-Contra':'615','Content-Type':'application/json','oai-authenticated-user-id':user,Origin:'https://site.example'},method:data?'POST':'GET',body:data?JSON.stringify(data):undefined}),env);
 }
 const {providers,default:model}=await req('providers');
 const engine={...providers[0],model};delete engine.configured;
 const {board,pages,goal,outcome,constraint}=blank();
 board.people=board.people.slice(0,3);
 board.relations=board.relations.filter(r=>[r.from,r.to].every(id=>board.people.some(p=>p.id===id)));
 const setup={board,pages:pages.map(({p,text})=>({p,text})),goal,purpose:'planning',outcome,constraint,totalMinutes:60,openingMinutes:5};
 const r={session:crypto.randomUUID(),setup,targets:{engine,seatModels:{}}};
 const body={lane:'opening',answer:'input A',page:1,seq:1,asideSeat:'',replyTo:0,heardAside:false,pickup:0};
 return {env,req,r,body,db};
}
