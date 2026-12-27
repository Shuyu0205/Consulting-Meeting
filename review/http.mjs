import {createServer} from 'node:http';
import {readFileSync} from 'node:fs';
import app from '../dist/server/index.js';
import {Fault,requireThat} from './ledger.mjs';
import {meetings,engine} from './meeting.mjs';

const resources=new Map(['login.html','login.js','review.css','entry.js'].map(s=>['/'+s,readFileSync(new URL(s,import.meta.url))]));
const assets=/^\/(?:[a-zA-Z0-9.-]+\.(?:css|js|mjs|svg)|licenses\.txt)$/;
const cookieName='__Host-contra';
const policy={'Cache-Control':'no-store, private','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer',
 'Content-Security-Policy':"default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self' blob: data:; worker-src 'self' blob:; img-src 'self' data: blob:; font-src 'self' data:; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
 'Permissions-Policy':'microphone=(self), camera=(), geolocation=()'};
const mime=name=>name.endsWith('js')?'text/javascript':name.endsWith('css')?'text/css':'text/html';
const publicError=e=>e instanceof Fault?e:new Fault('服务暂时不可用，请重试。',503);
async function read(req,limit){
 requireThat(req.headers['content-type']?.split(';')[0]==='application/json','只接受 JSON 请求。',415);
 let n=0;const chunks=[];
 for await(const c of req){n+=c.length;requireThat(n<=limit,'请求过大。',413);chunks.push(c)}
 try{const b=JSON.parse(Buffer.concat(chunks).toString());if(b&&typeof b==='object'&&!Array.isArray(b))return b}catch{}
 throw new Fault('请求格式错误。');
}
export function reviewServer({origin,store,apiKey,send,timeout,pack=null}){
 const host=new URL(origin).host;
 const office=meetings(store,apiKey,send,timeout);
 const limits=new Map();
 const tick=setInterval(()=>{store.cleanup();office.sweep();limits.clear()},30000);
 const fast=setInterval(()=>office.sweep(),1000);
 const server=createServer(async(req,res)=>{
  const path=req.url,post=req.method==='POST',get=req.method==='GET';
  function output(status,value,type='application/json',extra={}){
   if(res.destroyed)return;
   res.writeHead(status,{...policy,'Content-Type':type+(type.startsWith('image/')?'':'; charset=utf-8'),...extra});
   res.end(type==='application/json'?JSON.stringify(value):value);
  }
  try{
   if(get&&path==='/healthz')return output(200,{ok:true,version:'6.15.5-rc.1'});
   const trusted=(!req.headers.origin||req.headers.origin===origin)&&(!post||req.headers.origin===origin)
    &&!['cross-site','same-site'].includes(req.headers['sec-fetch-site']);
   requireThat(req.headers.host===host&&(trusted||get&&path==='/'),'请从评审站点访问。',403);
   requireThat(post||get,'方法不支持。',405);
   if(get&&['/login.js','/review.css'].includes(path))return output(200,resources.get(path),mime(path));
   if(post&&path==='/access'){
    const addr=req.socket.remoteAddress;
    const tries=1+(limits.get(addr)||0);limits.set(addr,tries);
    requireThat(tries<=60,'尝试过多，请稍后再试。',429);
    const {code}=await read(req,200);
    requireThat(typeof code==='string'&&/^[\w-]{43}$/.test(code),'体验码无效或已到期。',401);
    const s=store.login(code);office.stop(s.owner);
    return output(200,{ok:true},'application/json',{'Set-Cookie':cookieName+'='+s.key+'; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age='+Math.floor((s.expires-Date.now())/1000)});
   }
   const key=(req.headers.cookie||'').split(/;\s*/).find(c=>c.startsWith(cookieName+'='))?.slice(cookieName.length+1);
   let user;
   try{user=store.auth(key)}catch(e){
    if(get&&path==='/')return output(200,resources.get('/login.html'),'text/html');
    throw e;
   }
   if(get&&pack?.pictures.has(path))return output(200,pack.pictures.get(path),'image/webp');
   if(get&&path==='/access')return output(200,{scope:user.scope,expires:user.expires});
   if(get&&path==='/entry.js')return output(200,resources.get(path),mime(path));
   if(get&&(path==='/'||assets.test(path))){
    const asset=await app.fetch(new Request(origin+path),{});
    if(asset.status!==200)throw new Fault('找不到资源。',404);
    if(path==='/'){
     const html=(await asset.text()).replace('./work615.js','./entry.js')
      .replace('<nav class="tools"', '<link rel="stylesheet" href="/review.css"><nav class="tools"')
      .replace('<button id="release"','<button id="signout" type="button">退出评审</button><button id="release"');
     return output(200,html,'text/html');
    }
    return output(200,Buffer.from(await asset.arrayBuffer()),asset.headers.get('content-type').split(';')[0]);
   }
   requireThat(req.headers['x-review-session']===user.scope,'登录已变更，请重新进入。',401);
   if(get&&path==='/api/providers')return output(200,{review:true,default:engine.model,providers:[{...engine,configured:true}]});
   if(get&&path==='/material/index.json')return output(200,pack?.document||null);
   if(get&&path==='/api/status')return output(200,{expires:user.expires});
   requireThat(post,'无此入口。',404);
   const input=await read(req,path==='/api/permission'?1500000:40000);
   const owner=store.auth(key).owner;
   if(path==='/logout'){
    office.stop(owner);store.logout(key);
    return output(200,{ok:true},'application/json',{'Set-Cookie':cookieName+'=; Path=/; Secure; HttpOnly; SameSite=Strict; Max-Age=0','Clear-Site-Data':'"cache", "storage"'});
   }
   if(path==='/api/permission')return output(200,office.permit(key,input));
   if(path==='/api/finish'){office.finish(key,input.session);return output(200,{ok:true})}
   requireThat(path==='/api/turn','无此入口。',404);
   const ctrl=new AbortController();
   res.on('close',()=>{if(!res.writableEnded)ctrl.abort()});
   const notify=event=>{
    if(res.destroyed)return;
    if(!res.headersSent)res.writeHead(200,{...policy,'Content-Type':'application/x-ndjson','X-Accel-Buffering':'no'});
    res.write(JSON.stringify(event)+'\n');
   };
   const result=await office.turn(key,input,state=>notify({progress:state}),ctrl.signal);
   notify({result});res.end();
  }catch(e){
   if(res.destroyed)return;
   const err=publicError(e);
   if(res.headersSent)res.end(JSON.stringify({detail:err.message,code:err.status})+'\n');
   else output(err.status,{detail:err.message});
  }
 });
 server.requestTimeout=30000;server.headersTimeout=15000;
 server.on('close',()=>{clearInterval(tick);clearInterval(fast);office.shutdown()});
 server.stopRoom=office.shutdown;
 return server;
}
