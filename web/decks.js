import {slideTexts,pageText} from './sources.js';
// The original file and rendered pages never form part of a model request.
import {PptxViewer,buildTextIndex,RECOMMENDED_ZIP_LIMITS} from '@aiden0z/pptx-renderer/browser';
import {toJpeg} from 'html-to-image';
import JSZip from 'jszip';
import {getDocument,GlobalWorkerOptions} from 'pdfjs-dist/build/pdf.mjs';
GlobalWorkerOptions.workerSrc='/pdf.worker.min.mjs';
function fail(s){throw new Error(s)}
function size(n){if(n<1||n>100)fail('仅支持 1–100 页材料。')}
const trim=s=>s.replace(/\u0000/g,'').replace(/[ \t]+/g,' ').replace(/\n\s*\n/g,'\n').trim();
const pause=()=>new Promise(r=>setTimeout(r,0));
async function pdf(bytes,add){
 const task=getDocument({data:new Uint8Array(bytes),useSystemFonts:true,isEvalSupported:false,useWasm:false,maxImageSize:20000000});
 try{
  const doc=await task.promise;
  size(doc.numPages);
  for(let i=1;i<=doc.numPages;i++){
   const page=await doc.getPage(i),base=page.getViewport({scale:1});
   const viewport=page.getViewport({scale:Math.min(2.5,1480/Math.max(base.width,base.height))});
   const canvas=document.createElement('canvas');canvas.width=Math.ceil(viewport.width);canvas.height=Math.ceil(viewport.height);
   await page.render({canvas,canvasContext:canvas.getContext('2d'),viewport}).promise;
   const text=pageText((await page.getTextContent()).items,page.view);
   add(trim(text),canvas.toDataURL('image/jpeg',.9),doc.numPages);
   canvas.width=canvas.height=1;page.cleanup();await pause();
  }
 }finally{await task.destroy()}
}
async function preflight(buf){
 const zip=await JSZip.loadAsync(buf),entries=Object.values(zip.files);
 const bytes=entries.reduce((n,x)=>n+(x._data?.uncompressedSize||0),0);
 if(!zip.file('ppt/presentation.xml')||entries.length>4500||bytes>165000000||entries.some(x=>x._data?.uncompressedSize>40000000||/vbaProject\.bin$/i.test(x.name)))fail('文件结构或展开大小不受支持，请另存为 PDF 后导入。');
 size(entries.filter(x=>/^ppt\/slides\/slide\d+\.xml$/.test(x.name)).length);
}
function visibleText(element){
 const bounds=element.getBoundingClientRect(),walk=document.createTreeWalker(element,NodeFilter.SHOW_TEXT);
 const lines=[];let last=null;
 for(let n=walk.nextNode();n;n=walk.nextNode()){
  if(!n.textContent.trim()||n.parentElement.closest('style,script,defs,noscript'))continue;
  const range=document.createRange();range.selectNodeContents(n);
  const r=range.getBoundingClientRect();
  if(!r.width||!r.height||r.right<=bounds.left||r.left>=bounds.right||r.bottom<=bounds.top||r.top>=bounds.bottom)continue;
  const style=getComputedStyle(n.parentElement);
  if(style.visibility==='hidden'||style.opacity==='0'||style.display==='none')continue;
  const same=last&&Math.abs(last.top-r.top)<3&&r.left>=last.left;
  lines.push((same?(r.left-last.right>7?' ':''):'\n')+n.textContent);
  last=r;
 }
 return trim(lines.join(''));
}
async function pptx(buf,add){
 await preflight(buf);
 const host=document.createElement('section');
 host.style.cssText='position:fixed;left:-28000px;top:0;pointer-events:none;background:white;width:1280px;z-index:-10;overflow:hidden';
 host.setAttribute('aria-hidden','true');host.inert=true;
 const root=document.createElement('div'),frame=document.createElement('div');
 host.append(root,frame);document.body.append(host);
 let viewer;
 try{
  viewer=await PptxViewer.open(buf,root,{renderMode:'slide',fitMode:'none',pdfjs:false,externalMedia:'block',zipLimits:RECOMMENDED_ZIP_LIMITS});
  size(viewer.slideCount);
  const indexed=slideTexts(viewer.presentationData,buildTextIndex(viewer.presentationData));
  const w=viewer.slideWidth,h=viewer.slideHeight;
  if(!(w>0&&h>0&&w<9000&&h<9000))fail('页面尺寸不受支持。');
  frame.style.cssText='width:'+w+'px;height:'+h+'px;position:relative;background:white;overflow:hidden';
  for(let i=0;i<viewer.slideCount;i++){
   const handle=viewer.renderSlideToContainer(i,frame,1);
   if(!handle)fail('无法呈现第 '+(i+1)+' 页，请导入导出的 PDF。');
   try{
    await handle.ready;await document.fonts.ready;
    const text=trim(indexed[i])||visibleText(frame);
    const img=await toJpeg(frame,{width:w,height:h,pixelRatio:Math.min(2.2,1480/Math.max(w,h)),backgroundColor:'white',quality:.91,skipFonts:true});
    add(text,img,viewer.slideCount);
   }finally{handle.dispose();frame.replaceChildren()}
   await pause();
  }
 }finally{viewer?.destroy();host.remove()}
}
export async function readDeck(file,progress,board){
 if(!/\.(pptx|pdf)$/i.test(file.name)||!file.size||file.size>25*1024*1024)fail('请选择 25 MiB 以内的 .pptx 或带文字的 .pdf。');
 const buf=await file.arrayBuffer(),pages=[],views=[];
 let length=0;
 const add=(text,img,count)=>{
  length+=text.length;
  if(length>100000)fail('可提取文字超过 10 万字，请按本次汇报范围拆分。');
  const p=pages.length+1;
  progress('在浏览器中生成原页 · '+p+' / '+count);
  pages.push({p,title:text.split('\n')[0]?.slice(0,54)||'第 '+p+' 页',text});
  views.push(img);
 };
 try{await (/\.pdf$/i.test(file.name)?pdf:pptx)(buf,add)}catch(e){
  if(/[\u4e00-\u9fa5]/.test(e.message)&&e.message.length<110)throw e;
  fail('无法完整呈现这份文件。请用 PowerPoint 导出为带文字的非加密 PDF 再导入。');
 }
 if(!length)fail('没有提取到可核对文字。请使用带文本的 PDF 或 PPTX，图片页不作文字依据。');
 const title=file.name.replace(/\.[^.]+$/,'');
 return {id:'u-'+crypto.randomUUID(),title,board,pages,views,uploaded:true,purpose:'planning',goal:'',constraint:'',outcome:'',excerpt:length>14500};
}
