const id=await (await fetch('/access',{cache:'no-store',redirect:'error'})).json();
if(!id.scope)location.replace('/');
else{
 const tag='contra-review-scope';
 if(sessionStorage.getItem(tag)!==id.scope)sessionStorage.clear();
 sessionStorage.setItem(tag,id.scope);
 const headers={'X-Review-Session':id.scope};
 const exit=()=>{leaving=true;sessionStorage.clear();document.body.replaceChildren();location.replace('/')};
 const channel=typeof BroadcastChannel==='function'?new BroadcastChannel('contra-review'):null;
 if(channel)channel.onmessage=e=>{if(e.data===id.scope)exit()};
 let leaving=false;
 const status=async()=>{
  try{
   const r=await fetch('/api/status',{headers,cache:'no-store'});
   if(r.status===401)exit();
  }catch{}
 };
 setInterval(status,15000);

 window.addEventListener('pagehide',()=>{document.body.hidden=true});
 window.addEventListener('pageshow',async e=>{
  if(!e.persisted)return;
  try{
   const r=await fetch('/api/status',{headers,cache:'no-store'});
   if(r.ok){document.body.hidden=false;return}
  }catch{}
  exit();
 });
 document.querySelector('#signout').onclick=async()=>{
  if(leaving||!confirm('退出将清除本次会谈。请先保存需要的纪要。'))return;
  leaving=true;
  try{
   const r=await fetch('/logout',{method:'POST',headers:{...headers,'Content-Type':'application/json'},body:'{}',redirect:'error'});
   if(!r.ok&&r.status!==401)throw Error();
   channel?.postMessage(id.scope);exit();
  }catch{leaving=false;alert('未确认退出，请检查网络后重试。')}
 };
 window.contraReview={headers,exit,expires:id.expires,async run(b,job){
  const {session,releaseToken,seq,lane,answer,page,asideSeat,replyTo,heardAside,pickup,revisit}=b;
  const res=await fetch('/api/turn',{method:'POST',headers:{...headers,'Content-Type':'application/json'},signal:job.ctrl.signal,
   redirect:'error',mode:'same-origin',body:JSON.stringify({session,releaseToken,seq,lane,answer,page,asideSeat,replyTo,heardAside,pickup,revisit})});
  if(res.status===401)exit();
  const reader=res.body.pipeThrough(new TextDecoderStream()).getReader();
  let line='',result;
  const accept=s=>{
   if(!s.trim())return;
   const m=JSON.parse(s);
   if(m.detail)throw Object.assign(Error(m.detail),{code:m.code||res.status});
   if(m.progress)Object.assign(job,m.progress);
   if(m.result)result=m.result;
  };
  while(true){
   const {done,value}=await reader.read();
   if(done)break;
   const parts=(line+value).split('\n');line=parts.pop();
   parts.forEach(accept);
  }
  accept(line);
  if(!result)throw Error('连接中断');
  return {row:result,memory:{}};
 }};
 await import('/work615.js');
 window.addEventListener('pagehide',()=>{if(leaving)sessionStorage.clear()});
}
