import {handle,PublicError} from './service.js';
import assets from 'contra:assets';
const shared={
 'X-Content-Type-Options':'nosniff','Cache-Control':'private, no-store',
 'Referrer-Policy':'no-referrer','Permissions-Policy':'camera=(), microphone=(self), geolocation=()',
 'Content-Security-Policy':"default-src 'none'; script-src 'self'; connect-src 'self' blob: data:; worker-src 'self' blob:; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; font-src 'self' data: blob:; media-src blob: data:; object-src 'none'; base-uri 'none'; form-action 'self'"
};
function decode(s){
 const text=atob(s),out=new Uint8Array(text.length);
 for(let i=0;i<text.length;i++)out[i]=text.charCodeAt(i);
 return out;
}
export default {
 async fetch(request,env){
  const path=new URL(request.url).pathname;
  if(path.startsWith('/api/')){
   try{return Response.json(await handle(request,env),{headers:shared})}
   catch(e){const known=e instanceof PublicError;return Response.json({detail:known?e.message:'站点暂时无法处理请求，请重新打开再试。'},{status:known?e.code:500,headers:shared})}
  }
  if(path.startsWith('/material/')){
   if(!request.headers.get('oai-authenticated-user-id'))return new Response(null,{status:401,headers:shared});
   if(path==='/material/index.json'&&!Object.hasOwn(assets,path))return Response.json(null,{headers:shared});
  }
  const alias=path==='/'?'/work615.html':path;
  if(!['HEAD','GET'].includes(request.method)||!Object.hasOwn(assets,alias))return new Response('Not found',{status:404,headers:shared});
  const [mime,data]=assets[alias];
  const stream=request.method==='HEAD'?null:new Blob([decode(data)]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Response(stream,{headers:{...shared,'Content-Type':mime==='image/webp'?mime:mime+'; charset=utf-8'}});
 }
};
