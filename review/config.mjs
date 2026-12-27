import {existsSync,readFileSync} from 'node:fs';
import {join} from 'node:path';
import {sourceIndex} from '../web/council.js';
import {hash,requireThat} from './ledger.mjs';

export function number(s,max=10000000000){
 requireThat(/^[1-9]\d*$/.test(String(s))&&Number(s)<=max,'请设置有效的正整数限额。');
 return Number(s);
}
export function bounds(env=process.env){
 return {requests:number(env.REVIEW_TOTAL_CALLS,1000000),money:number(env.REVIEW_TOTAL_MICRO_USD)};
}
export function options(e=process.env){
 requireThat(e.REVIEW_ENABLED==='yes'&&e.REVIEW_REGION_APPROVED==='yes'&&e.REVIEW_RATE_APPROVED==='yes',
  '评审关闭。请先确认地区、数据合规与最新费率。');
 let url;
 try{url=new URL(e.REVIEW_ORIGIN)}catch{}
 requireThat(url?.protocol==='https:'&&url.origin===e.REVIEW_ORIGIN,'需要唯一的 HTTPS 来源，不含路径和末尾斜线。');
 const limits=bounds(e);
 requireThat(!existsSync('owner/index.json')&&!existsSync('.openai/hosting.json'),'此目录包含私有托管配置，禁止作为评审服务。');
 let apiKey;
 try{apiKey=readFileSync(e.REVIEW_KEY_FILE,'utf8').trim()}catch{}
 requireThat(/^sk-[A-Za-z0-9_-]{20,240}$/.test(apiKey)&&!/^sk-(proj|admin|svcacct)-/.test(apiKey),'请配置有效的独立 DeepSeek 凭证文件。');
 return {origin:url.origin,limits,apiKey,host:e.REVIEW_CONTAINER==='yes'?'0.0.0.0':'127.0.0.1',port:number(e.PORT||3616,65535)};
}
export function preset(env=process.env){
 if(!env.REVIEW_FOLIO_SHA256)return null;
 requireThat(env.REVIEW_FOLIO_APPROVED==='yes','未授权预置资料。');
 const folder=env.REVIEW_FOLIO_DIR||'/approved';
 const manifest=readFileSync(join(folder,'index.json'));
 requireThat(hash(manifest)===env.REVIEW_FOLIO_SHA256,'预置版本不符。');
 const data=JSON.parse(manifest);
 requireThat(data.pages.length>0&&data.pages.length<=100,'预置页数不符。');
 const pictures=new Map();
 const pages=data.pages.map(({p,title,text,pageSHA256},i)=>{
  requireThat(p===i+1&&typeof text==='string'&&typeof title==='string','预置页码或文字缺失。');
  const img=readFileSync(join(folder,p+'.webp'));
  requireThat(hash(img)===pageSHA256&&img.subarray(8,12).toString()==='WEBP','预置图片校验失败。');
  pictures.set('/material/'+hash(manifest)+'/'+p+'.webp',img);
  return {p,title,text};
 });
 return {pictures,document:{title:String(data.title),pages,index:sourceIndex(pages),revision:{pdf:hash(manifest),pptx:'review'}}};
}
