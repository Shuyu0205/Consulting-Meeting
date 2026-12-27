import {ledger,Fault,requireThat} from './ledger.mjs';
import {options,number,bounds,preset} from './config.mjs';
import {reviewServer} from './http.mjs';
import {engine} from './meeting.mjs';
import app from '../dist/server/index.js';
process.umask(0o077);
const [mode='serve',...args]=process.argv.slice(2),dir=process.env.REVIEW_DB_DIR||'./review-data';
async function main(){
 if(['issue','revoke','status','migrate'].includes(mode)){
  const store=ledger(dir,bounds());
  try{
   if(mode==='issue'){
    const [minutes,requests,micros]=args.map(v=>number(v));
    console.log(JSON.stringify(store.issue(minutes,requests,micros)));
   }else if(mode==='revoke')store.revoke(number(args[0]));
   else console.log(JSON.stringify(store.summary()));
  }finally{store.close()}
  return;
 }
 const config=options();
 if(mode==='check'){
  const r=await fetch(engine.base+'/models',{redirect:'error',signal:AbortSignal.timeout(15000),headers:{Authorization:'Bearer '+config.apiKey}});
  requireThat(r.ok&&(await r.json()).data?.some(v=>v.id===engine.model),'未确认授权模型，请核对官方端点和服务权限。');
  console.log('Model listed. No inference requested.');return;
 }
 requireThat(mode==='serve','无此操作。');
 const check=await app.fetch(new Request(config.origin+'/material/index.json',{headers:{'oai-authenticated-user-id':'build-check'}}));
 requireThat(check.ok&&await check.json()===null,'构建含私有预置，拒绝启动。');
 const store=ledger(dir,config.limits);
 store.cleanup();
 const server=reviewServer({...config,store,pack:preset()});
 server.on('request',(req,res)=>{
  if(req.method!=='POST')return;
  const started=Date.now();
  const route=['/access','/logout','/api/permission','/api/turn','/api/finish'].includes(req.url)?req.url:'other';
  res.once('close',()=>console.log(JSON.stringify({route,status:res.writableEnded?res.statusCode:499,ms:Date.now()-started})));
 });
 server.on('error',()=>{console.error('无法启动监听。');process.exit(1)});
 server.listen(config.port,config.host,()=>console.log('CONTRA review ready'));
 const quit=()=>{
  server.stopRoom();
  server.close(()=>{store.close();process.exit(0)});
  setTimeout(()=>process.exit(1),12000).unref();
 };
 process.once('SIGTERM',quit);process.once('SIGINT',quit);
}
main().catch(e=>{console.error(e instanceof Fault?e.message:'启动或检查失败，请核对配置和数据卷。');process.exitCode=1});
