/* A seven-sheet reading window. The source remains in document order. */
import {btn as b,esc as h,icon as ic,mini,pad,pp,evimg} from './ui.js';
const range=(d,n)=>d.pages.filter(p=>Math.abs(p.p-n)<=3);
const label=n=>'P'+n;
const slot=n=>'[data-sheet="'+n+'"]';
const cssPath=/^\/v6-api\/pages\/[a-f0-9]{64}\/[1-9]\d{0,2}$/;

export async function inlinePages(d,refs){
 const copy={...d,images:[...d.images]};
 const todo=[...new Set(refs)];
 async function load(){
  while(todo.length){
   const n=todo.shift(),src=copy.images[n-1];
   if(!cssPath.test(src))continue;
   const response=await fetch(src,{cache:'no-store',redirect:'error',mode:'same-origin'});
   if(!response.ok)throw Error('P'+n+' 原页不可用，请稍后重试。');
   const blob=await response.blob();
   if(!['image/png','image/webp'].includes(blob.type))throw Error('P'+n+' 暂时无法嵌入。');
   copy.images[n-1]=await new Promise((resolve,reject)=>{
    const r=new FileReader();r.onload=()=>resolve(r.result);r.onerror=()=>reject(Error('读取本地原页失败。'));r.readAsDataURL(blob)
   });
  }
 }
 await Promise.all(Array.from({length:4},load));
 return copy;
}

export function pageWindow(host,{deck,number,live,ask,noteCount,pageChanged}){
 const refs=live?ask.refs:[], size=deck.pages.length;
 const cite=new Set(refs);
 let cur=number,cleaned=false,suppress=false,resizeFrame=0,idle=0;
 const slide=p=>{
  const n=p.p,pic=evimg(deck,n),z=pic?
   b('zoom:'+n,pic,'paper-scan','aria-label="放大 P'+n+' 原页"'):
   '<div class="page-text" tabindex="0"><b>P'+n+'　'+(p.kind==='hidden'?'隐藏页 · 不参与推理':'逐页摘录')+'</b><p>'+h(p.text)+'</p></div>';
  return '<div class="paper-sheet" data-sheet="'+n+'">'+z+'</div>'
 };
 host.innerHTML=''+
  '<div class="paper-head"><div class="paper-id">'+ic('slide',16)+'<span>'+h(deck.name)+'</span></div>'+
  '<div class="paper-actions">'+(live?b('focus-room','回到发言','plain back-to-room')+b('note',ic('note',14)+' 核注','plain','id="note"'):'')+'<span id="paperExpand"></span></div></div>'+
  '<div class="paper-scroll" role="region" aria-label="原页阅读区，上下滚动查看相邻三页" tabindex="0"></div>'+
  '<div class="paper-nav"><div class="paper-index">'+
  b('step-page:-1',ic('down',17),'paper-up','aria-label="上一页"')+
  '<label><select data-jump="page" aria-label="跳到指定页">'+deck.pages.map(p=>'<option value="'+p.p+'">P'+p.p+' '+h(p.title.slice(0,34))+'</option>').join('')+'</select><strong></strong><span> / '+pad(size)+'</span>'+ic('down',14)+'</label>'+
  b('step-page:1',ic('down',17),'paper-down','aria-label="下一页"')+'</div>'+
  '<div class="paper-refs"></div></div><div class="paper-strip" aria-label="相邻原页"></div>'+
  (live?'<div class="paper-note-row"><span id="pageState"></span>'+b('notes','核注记录'+(noteCount?' · '+noteCount:'')+ic('next',14),'plain minor')+'</div>':'');
 const el=x=>host.querySelector(x);
 const area=el('.paper-scroll');
 // Layout changes (draft expansion, a dialog or a viewport resize) also
 // generate scroll events. Only a reader gesture may change the active page.
 let gesture=0;
 const userPan=()=>{gesture=performance.now()+800};
 for(const name of ['wheel','touchmove','pointerdown','keydown']){
  area.addEventListener(name,userPan,{passive:true})
 }
 area.addEventListener('pointermove',e=>{if(e.buttons)userPan()},{passive:true});
 function mark(){
  el('select').value=cur;
  el('.paper-index strong').textContent=pad(cur);
  el('.paper-up').disabled=cur<=1;el('.paper-down').disabled=cur>=size;
  el('#paperExpand').innerHTML=mini('zoom:'+cur,'expand','放大阅读');
  el('.paper-refs').innerHTML=live?'<span>本次引用</span>'+pp(refs)+(cite.has(cur)?'':b('page:'+refs[0],'回到引用','plain minor')):'<span>上下滚动翻页</span>';
  if(live){
   const q=(ask.basis||[]).find(x=>x.p===cur);
   el('#pageState').textContent=q?'“'+q.quote+'”':(cite.has(cur)?'发言所据原页':'正在核对相邻原页');
   el('#pageState').title=el('#pageState').textContent;
  }
  for(const node of host.querySelectorAll('[data-sheet], [data-mini]')){
   const n=+(node.dataset.sheet||node.dataset.mini);
   node.setAttribute('aria-current',n===cur?'page':'false');
   if(node.dataset.sheet&&n!==cur)node.setAttribute('inert','');else node.removeAttribute('inert');
  }
  for(const node of host.querySelectorAll('.paper-refs .ref'))node.classList.toggle('here',node.dataset.act==='page:'+cur);
 }
 function place(){
  const node=el(slot(cur));
  if(node){
   // Native snap-stop is for user gestures, not a programmatic jump over neighbours.
   area.style.scrollSnapType='none';
   area.scrollTo({top:node.offsetTop,behavior:'instant'});
   void area.scrollTop;
   area.style.removeProperty('scroll-snap-type');
  }
 }
 function rebuild(){
  const set=range(deck,cur);
  area.innerHTML=set.map(slide).join('');
  el('.paper-strip').innerHTML=set.map(p=>b('page:'+p.p,(evimg(deck,p.p)||ic('doc',14))+'<span>'+label(p.p)+'</span>','paper-mini'+(cite.has(p.p)?' cited':''),'data-mini="'+p.p+'" title="'+h(p.title)+'"')).join('');
  mark();place()
 }
 function read(){
  if(cleaned||suppress||!area.clientHeight)return;
  // Changes in page geometry beneath a native modal must not revise the meeting.
  if(performance.now()>gesture||(document.querySelector('dialog[open]')&&!host.closest('dialog[open]'))){
   if(Math.abs(el(slot(cur)).offsetTop-area.scrollTop)>1)place();
   return;
  }
  const nodes=Array.from(area.children);
  if(!nodes.length)return;
  const delta=node=>Math.abs(node.offsetTop-area.scrollTop);
  const at=nodes.reduce((a,x)=>delta(x)<delta(a)?x:a);
  if(cur!==+at.dataset.sheet){
   cur=+at.dataset.sheet;
   pageChanged(cur);mark()
  }
  clearTimeout(idle);
  idle=setTimeout(()=>{
   if(cleaned)return;
   // Only shift the window when the user has stopped on a sheet.
   if(delta(at)>2)return;
   gesture=0;
   if(+nodes[0].dataset.sheet!==Math.max(1,cur-3)||+nodes.at(-1).dataset.sheet!==Math.min(size,cur+3))rebuild();
  },230);
 }
 const observer=new ResizeObserver(()=>{
  cancelAnimationFrame(resizeFrame);
  suppress=true;
  resizeFrame=requestAnimationFrame(()=>{if(!cleaned)place();suppress=false})
 });
 rebuild();area.onscroll=read;observer.observe(area);
 return {
  go(n){if(n<1||n>size||cleaned)return;clearTimeout(idle);gesture=0;cur=n;pageChanged(n);rebuild()},
  close(){cleaned=true;area.onscroll=null;clearTimeout(idle);observer.disconnect();cancelAnimationFrame(resizeFrame)}
 }
}

// A line is addressable only if it occurs once on the visible page. Neither
// geometry guesses nor OCR text confer a source row.
export function cellAddress(deck,e){
 const p=deck?.pages?.[e.p-1];
 if(!p?.text||p.kind!=='text'||!p.tables?.length)return '';
 const chars=Array.from(p.text),clean=t=>t.normalize('NFKC').replace(/\s/g,'');
 const target=clean(e.quote),body=clean(p.text);
 if(!target||!body.includes(target)||body.indexOf(target)!==body.lastIndexOf(target))return '';
 for(const t of p.tables){
  const words=chars.slice(t.start).join('').split(' · ',t.rows*t.columns);
  if(words.length!==t.rows*t.columns)continue;
  const part=clean(words.join(' · ')),i=part.indexOf(target);
  if(i<0)continue;
  let index=0,match=[];
  words.forEach((word,k)=>{
   const end=index+clean(word).length;
   if(index<i+target.length&&end>i)match.push(k);
   index=end+1;
  });
  if(!match.length)continue;
  const first=match[0],r=Math.floor(first/t.columns);
  if(!r||Math.floor(match.at(-1)/t.columns)!==r)continue;
  const header=[...new Set(match.map(n=>n%t.columns).filter(Boolean).map(n=>words[n]))].join('、');
  return '第 '+(r+1)+' 行 · '+words[r*t.columns]+(header?' / '+header:'')
 }
 return ''
}
export function originLine(q){
 const a=q?.premise;
 const route={check:'原页复核后调整',mandate:'按本场授权收口'}[q?.basisMethod]||'';
 if(!a)return route;
 const type={material:'方案依据',position:'本席主张',advisor:'顾问主张 · 发言 '+a.turn,hypothesis:'待验证的假设'};
 return (route?route+' · ':'')+(type[a.origin]||'前提待核')+'　'+(a.origin==='advisor'?'“'+a.excerpt+'”':a.premise)
}
