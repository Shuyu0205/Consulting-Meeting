import {createHash,randomBytes,createCipheriv,createDecipheriv} from 'node:crypto';
import {DatabaseSync} from 'node:sqlite';
import {mkdirSync} from 'node:fs';
import {join} from 'node:path';
export class Fault extends Error{
 constructor(message,status=400){super(message);this.status=status}
}
export function requireThat(value,message,status){if(!value)throw new Fault(message,status)}
export const hash=v=>createHash('sha256').update(v).digest('hex');
export const secret=()=>randomBytes(32).toString('base64url');
const invalid=()=>new Fault('登录已失效，请重新输入有效体验码。',401);
const guard=(db,op)=>{
 db.exec('BEGIN IMMEDIATE');
 try{const result=op();db.exec('COMMIT');return result}
 catch(e){db.exec('ROLLBACK');throw e}
};
// Price ceiling in micro-USD. No discounts assumed. Reserve the entire
// documented input context and the server's output cap even for short turns.
export const charge=(input,output)=>Math.ceil((input*132+output*396)/100);
export const reserveCost=max=>charge(1048576,max);
export function ledger(dir,limits,clock=Date.now){
 mkdirSync(dir,{recursive:true,mode:0o700});
 const db=new DatabaseSync(join(dir,'review.sqlite'));
 db.exec('PRAGMA busy_timeout=5000;PRAGMA journal_mode=WAL;PRAGMA synchronous=FULL;PRAGMA foreign_keys=ON;PRAGMA secure_delete=ON');
 const run=(sql,...args)=>db.prepare(sql).run(...args);
 const get=(sql,...args)=>db.prepare(sql).get(...args);
 guard(db,()=>{
  const v=get('PRAGMA user_version').user_version;
  requireThat(v<=1,'数据库版本较新，停止启动。');
  if(!v)db.exec(`CREATE TABLE invite(
    id INTEGER PRIMARY KEY, fingerprint TEXT UNIQUE NOT NULL, expires INTEGER NOT NULL,
    disabled INTEGER NOT NULL DEFAULT 0, request_cap INTEGER NOT NULL, money_cap INTEGER NOT NULL);
   CREATE TABLE login(owner INTEGER PRIMARY KEY REFERENCES invite(id), sid TEXT NOT NULL UNIQUE, expires INTEGER NOT NULL, payload BLOB);
   CREATE TABLE calls(id INTEGER PRIMARY KEY, owner INTEGER NOT NULL REFERENCES invite(id), created INTEGER NOT NULL,
     phase TEXT NOT NULL, amount INTEGER NOT NULL, status TEXT NOT NULL, prompt INTEGER, completion INTEGER, elapsed INTEGER);
   CREATE INDEX by_owner ON calls(owner);
   PRAGMA user_version=1;`);
 });
 function issue(minutes,requests,micros){
  requireThat([minutes,requests,micros].every(x=>Number.isSafeInteger(x)&&x>0)&&minutes<=43200&&requests<=limits.requests&&micros<=limits.money,'请检查有效分钟数、请求数和预算上限。');
  const code=secret(),expires=clock()+minutes*60000;
  const id=run('INSERT INTO invite(fingerprint,expires,request_cap,money_cap) VALUES(?,?,?,?)',hash(code),expires,requests,micros).lastInsertRowid;
  return {id,code,expires};
 }
 function login(code){
  return guard(db,()=>{
   const row=get('SELECT * FROM invite WHERE fingerprint=? AND disabled=0 AND expires>?',hash(code),clock());
   if(!row)throw invalid();
   const key=secret(),sid=hash(key);
   const expires=Math.min(row.expires,clock()+7200000);
   run('INSERT OR REPLACE INTO login(owner,sid,expires) VALUES(?,?,?)',row.id,sid,expires);
   return {key,expires,owner:row.id};
  });
 }
 function auth(key){
  if(!key||key.length!==43)throw invalid();
  const sid=hash(key);
  const u=get(`SELECT l.owner,l.expires,i.request_cap,i.money_cap FROM login l JOIN invite i ON l.owner=i.id
    WHERE l.sid=? AND i.disabled=0 AND l.expires>? AND i.expires>?`,sid,clock(),clock());
  if(!u)throw invalid();
  return {...u,sid,scope:hash('tab:'+sid)};
 }
 function logout(key){run('DELETE FROM login WHERE sid=?',hash(key))}
 function revoke(id){
  return guard(db,()=>{
   requireThat(run('UPDATE invite SET disabled=1 WHERE id=?',id).changes===1,'体验码编号不存在。');
   run('DELETE FROM login WHERE owner=?',id);
  });
 }
 // The only decryption secret is a random HttpOnly login cookie. After
 // sign-out a replacement session cannot recover the previous room.
 function load(key){
  const {sid}=auth(key);
  const blob=get('SELECT payload FROM login WHERE sid=?',sid).payload;
  if(!blob)return null;
  const c=createDecipheriv('aes-256-gcm',Buffer.from(key,'base64url'),blob.subarray(0,12));
  c.setAAD(Buffer.from(sid));c.setAuthTag(blob.subarray(12,28));
  return JSON.parse(Buffer.concat([c.update(blob.subarray(28)),c.final()]).toString());
 }
 function save(key,data){
  const {sid}=auth(key);let blob=null;
  if(data){
   const iv=randomBytes(12),c=createCipheriv('aes-256-gcm',Buffer.from(key,'base64url'),iv);
   c.setAAD(Buffer.from(sid));
   const enc=Buffer.concat([c.update(JSON.stringify(data)),c.final()]);
   blob=Buffer.concat([iv,c.getAuthTag(),enc]);
   requireThat(blob.length<12000000,'会谈记录过长，请结束并保存纪要。',413);
  }
  if(!run('UPDATE login SET payload=? WHERE sid=?',blob,sid).changes)throw invalid();
 }
 function totals(id){
  return get('SELECT count(*) AS n,coalesce(sum(amount),0) AS money FROM calls'+(id?' WHERE owner=?':''),...(id?[id]:[]));
 }
 function reserve(key,phase,max){
  return guard(db,()=>{
   const u=auth(key),one=totals(u.owner),all=totals(),hold=reserveCost(max);
   requireThat(one.n<u.request_cap&&all.n<limits.requests,'本次评审的请求额度已用完，未再调用。',429);
   requireThat(one.money+hold<=u.money_cap&&all.money+hold<=limits.money,'剩余额度不足以预留本次推理，已停止。',429);
   return run("INSERT INTO calls(owner,created,phase,amount,status) VALUES(?,?,?,?,'held')",u.owner,clock(),phase,hold).lastInsertRowid;
  });
 }
 function settle(id,usage,elapsed){
  const i=usage?.prompt_tokens,o=usage?.completion_tokens;
  const ok=Number.isSafeInteger(i)&&i>0&&i<=1048576&&Number.isSafeInteger(o)&&o>=0&&o<=12288;
  if(!ok||!run("UPDATE calls SET amount=?,status='metered',prompt=?,completion=?,elapsed=? WHERE id=? AND status='held' AND amount>=?",
    charge(i,o),i,o,elapsed,id,charge(i,o)).changes){
   run("UPDATE calls SET status='unknown',elapsed=? WHERE id=? AND status='held'",elapsed,id);
   return false;
  }
  return true;
 }
 const cleanup=()=>run('DELETE FROM login WHERE expires<=?',clock());
 function summary(){
  const pending=get("SELECT count(*) AS n FROM calls WHERE status!='metered'").n;
  return {limits,used:totals(),pending,invites:db.prepare('SELECT id,expires,disabled,request_cap,money_cap FROM invite').all().map(x=>({...x,used:totals(x.id)}))};
 }
 return {issue,login,auth,logout,revoke,load,save,reserve,settle,cleanup,summary,close:()=>db.close()};
}
