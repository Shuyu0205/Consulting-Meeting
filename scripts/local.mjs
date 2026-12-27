// Upload-only development server. Not an authentication layer or public host.
import {createServer} from 'node:http';
import {DatabaseSync} from 'node:sqlite';
import {existsSync,readFileSync} from 'node:fs';
import {randomBytes} from 'node:crypto';
import {encrypt} from '../server/service.js';
import app from '../dist/server/index.js';
if(existsSync('owner/index.json'))throw Error('Run the upload-only build in a separate checkout.');
const port=Number(process.env.PORT||3615);
const host='127.0.0.1:'+port;
const db=new DatabaseSync(':memory:');
db.exec(readFileSync('drizzle/0000_meeting.sql','utf8'));
const env={DB:{
 prepare(query){return {bind(...args){const st=db.prepare(query);return {run:()=>st.run(...args),first:()=>st.get(...args),all:()=>({results:st.all(...args)})}}}},
 async batch(rows){db.exec('BEGIN');try{const result=rows.map(r=>r.run());db.exec('COMMIT');return result}catch(e){db.exec('ROLLBACK');throw e}}
},CONTRA_VAULT:randomBytes(32).toString('base64')};
if(process.env.OPENAI_API_KEY)env.CONTRA_OPENAI_SEALED=await encrypt(env,'contra-615/openai/binding',process.env.OPENAI_API_KEY);
const origin='http://'+host;
const server=createServer(async(req,res)=>{
 try{
  if(req.headers.host!==host||req.headers.origin&&req.headers.origin!==origin||!req.url.startsWith('/')||req.url.startsWith('//')||req.url.includes('\\')||req.url.startsWith('/material/')&&req.url!=='/material/index.json'){
   res.writeHead(403);return res.end();
  }
  const headers=new Headers(req.headers);headers.set('oai-authenticated-user-id','local');
  const parts=[];let bytes=0;
  for await(const b of req){bytes+=b.byteLength;if(bytes>2_000_000){res.writeHead(413);return res.end()}parts.push(b)}
  const controller=new AbortController();res.on('close',()=>{if(!res.writableFinished)controller.abort()});
  const r=await app.fetch(new Request(origin+req.url,{method:req.method,headers,signal:controller.signal,body:bytes?Buffer.concat(parts):undefined}),env);
  res.writeHead(r.status,Object.fromEntries(r.headers));
  if(r.body)for await(const b of r.body)res.write(b);
  res.end();
 }catch{if(!res.headersSent)res.writeHead(500);res.end()}
});
server.listen(port,'127.0.0.1',()=>console.log('CONTRA '+origin));
