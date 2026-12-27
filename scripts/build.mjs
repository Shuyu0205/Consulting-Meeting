import {sourceIndex} from '../web/council.js';
import {existsSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {readFile,cp,mkdir,rm,readdir} from 'node:fs/promises';
import {build} from 'esbuild';
import {gzipSync} from 'node:zlib';
const assets={};
function add(file,data){
 const type={webp:'image/webp',json:'application/json',html:'text/html',svg:'image/svg+xml',css:'text/css',js:'text/javascript',mjs:'text/javascript',txt:'text/plain'}[file.split('.').pop()];
 if(!type)throw Error(file);
 assets['/'+file]=[type,gzipSync(data,{level:9}).toString('base64')];
}
if(existsSync('owner/index.json')){
 const doc=JSON.parse(await readFile('owner/index.json','utf8'));
 const digest=data=>createHash('sha256').update(data).digest('hex');
 if(!doc.pages.length||!['pdf','pptx'].every(k=>/^[0-9a-f]{64}$/.test(doc.revision[k])))throw Error('Missing material version');
 for(const [i,p] of doc.pages.entries()){
  const bytes=await readFile('owner/'+(i+1)+'.webp');
  if(p.p!==i+1||digest(bytes)!==p.pageSHA256||digest(p.text)!==p.textSHA256)throw Error('Invalid material page '+p.p);
  add('material/'+doc.revision.pdf+'/'+p.p+'.webp',bytes);
 }
 doc.index=sourceIndex(doc.pages);
 add('material/index.json',JSON.stringify(doc));
}
const web=await readdir('web');
for(const name of web){
 if(name==='decks.js')continue;
 add(name,await readFile('web/'+name));
}
const decks=await build({entryPoints:['web/decks.js'],bundle:true,platform:'browser',format:'esm',write:false,minify:true,legalComments:'inline',target:'es2022'});
add('decks.js',decks.outputFiles[0].contents);
add('pdf.worker.min.mjs',await readFile('node_modules/pdfjs-dist/build/pdf.worker.min.mjs'));
const licenses=[];
for(const pkg of ['@aiden0z/pptx-renderer','pdfjs-dist','fflate','html-to-image','jszip','pako','setimmediate','readable-stream','lie','immediate','core-util-is','util-deprecate','inherits','isarray','safe-buffer','string_decoder','process-nextick-args']){
 const dir='node_modules/'+pkg+'/';
 const names=await readdir(dir,{withFileTypes:true}).then(a=>a.filter(f=>f.isFile()).map(f=>f.name)).catch(()=>[]);
 for(const name of names.filter(x=>/^licen[sc]e|^notice/i.test(x)))licenses.push(pkg+'\n'+await readFile(dir+name,'utf-8'));
}
for(const f of ['THIRD_PARTY_NOTICES.md','licenses/mtx-decompressor-MPL-2.0.txt','licenses/ECMA-text-copyright-notice.txt']){
 licenses.push(await readFile('node_modules/@aiden0z/pptx-renderer/'+f,'utf-8'));
}
add('licenses.txt',licenses.join('\n\n'));
await rm('dist',{recursive:true,force:true});await mkdir('dist/server',{recursive:true});
if(existsSync('.openai/hosting.json'))await cp('.openai','dist/.openai',{recursive:true});await cp('drizzle','dist/drizzle',{recursive:true});
await build({entryPoints:['server/index.js'],outfile:'dist/server/index.js',bundle:true,format:'esm',platform:'browser',target:'es2022',plugins:[{
 name:'assets',setup(api){api.onResolve({filter:/^contra:assets$/},()=>({path:'inline',namespace:'inlined'}));
 api.onLoad({filter:/.*/,namespace:'inlined'},()=>({contents:JSON.stringify(assets),loader:'json'}))}
}]});
console.log(Object.entries(assets).filter(([k])=>!k.startsWith('/material/')).map(([k,v])=>k+' '+Math.round(v[1].length/1024)+' kb').join('\n'));
