export const $=(query,el=document)=>el.querySelector(query);
export const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const paths={
 right:'M5 12h14m-6-6 6 6-6 6', down:'m6 9 6 6 6-6',left:'M19 12H5m6-6-6 6 6 6',prev:'m14 6-6 6 6 6',next:'m10 6 6 6-6 6',
 note:'M4 5a2 2 0 0 1 2-2h7m7 9v7a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5m6 6 8-8 3 3-8 8-4 1z',
 plus:'M12 5v14M5 12h14',close:'M6 6l12 12M6 18 18 6', lock:'M6 10h12a1 1 0 0 1 1 1v9H5v-9a1 1 0 0 1 1-1zm2-1V7a4 4 0 1 1 8 0v2m-4 5v2',
 settings:'M4 6h7m4 0h5M4 12h2m4 0h10M4 18h10m4 0h2M11 6a2 2 0 1 0 4 0 2 2 0 1 0-4 0M6 12a2 2 0 1 0 4 0 2 2 0 1 0-4 0M14 18a2 2 0 1 0 4 0 2 2 0 1 0-4 0',
 save:'M5 3h11l5 5v13H3V3h2m2 0v6h9V3m-9 18v-7h10v7', upload:'M12 15V3m-5 5 5-5 5 5M4 14v6h16v-6',dl:'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',
 history:'M3 12a9 9 0 1 0 3-6.7L3 8M3 3v5h5m4-1v5l4 2',
 slide:'M3 4h18v13H3zM9 21l3-4 3 4M2 4h20', expand:'M4 9V4h5M15 4h5v5M4 15v5h5m6 0h5v-5',
 pages:'M4 4h16v16H4zM4 11h16M11 4v16',
 doc:'M6 3h8l5 5v13H5V3h1m8 0v6h5M8 13h8m-8 4h5',
 search:'M18 18l4 4M3 11a8 8 0 1 0 16 0 8 8 0 1 0-16 0',
 mic:'M9 6a3 3 0 0 1 6 0v6a3 3 0 0 1-6 0V6M5 11v1a7 7 0 0 0 14 0v-1m-7 8v3m-3 0h6',
 stop:'M6 6h12v12H6z',talk:'M5 4h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2h-9l-6 4v-4H3V6a2 2 0 0 1 2-2zm2 5h10M7 13h7',
 lens:'M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zm7 0a3 3 0 1 0 6 0 3 3 0 0 0-6 0',
 link:'M10 13a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-2 2m3 6a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l2-2',
 list:'M4 6h1m0 6H4m0 6h1M9 6h11M9 12h11M9 18h11', tick:'m4 12 5 5 11-11',
 people:'M3 20v-1a6 6 0 0 1 12 0v1M9 10a3.5 3.5 0 1 0 0-7 3.5 3.5 0 1 0 0 7M16 3a3.5 3.5 0 0 1 0 7m1 3a6 6 0 0 1 5 6v1',
 arrow:'M12 20V4m-6 6 6-6 6 6',trash:'M4 6h16M9 3h6v3M6 6l1 15h10l1-15m-8 4v7m4-7v7',
 pin:'M16 4l4 4-4 3-1 6-4-3-7 7 7-7-4-5 6-1z',info:'M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0M12 11v6m0-10v.4',
 compare:'M4 8h16l-4-4M20 16H4l4 4',flag:'M5 21V4m0 1c4-4 10 4 15 0v9c-5 4-11-4-15 0',
 branch:'M6 3v13a3 3 0 1 0 0 6 3 3 0 0 0 0-6zm0-2c0-4 12-2 12-8m-3-2a3 3 0 1 0 6 0 3 3 0 0 0-6 0'
};
export const icon=(key,w=17)=>`<svg aria-hidden="true" width="${w}" height="${w}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[key]||paths.info}"/></svg>`;
export const btn=(a,label,cls='',attr='')=>`<button type="button" data-act="${esc(a)}" class="${cls}" ${attr}>${label}</button>`;
export const mini=(a,i,label,attr='')=>btn(a,icon(i),'tool',`title="${esc(label)}" aria-label="${esc(label)}" ${attr}`);
export const pad=x=>String(x).padStart(2,'0');
export const levels=['明确反对','质疑','中立','倾向支持','主动支持'];
export const power={approve:'批准',consent:'专业同意',advise:'建议',inform:'知悉'};
export const labels={supported:'原文支持',pending:'待核实',conflict:'事实冲突',correction:'更正记录',proposal:'顾问建议'};
export const change=(a,b)=>a>b?'↘':a<b?'↗':'';
export const stance=k=>`<b class="stance ${k>0?'pro':k<0?'skeptic':''}">${levels[k+2]}</b>`;
export const pp=(refs,action='page')=>[...new Set(refs||[])].map(n=>btn(action+':'+n,'P'+n,'ref',`aria-label="核对第 ${n} 页"`)).join(' ');
export const evimg=(d,n)=>{const src=d.images[n-1];return src&&(/^(?:data:image\/(?:webp|png);base64,[\w+/=]+|\/v6-api\/pages\/[a-f0-9]{64}\/[1-9]\d{0,2})$/.test(src))?`<img draggable="false" alt="方案原页 P${n}" src="${src}">`:''};
export const person=(b,id)=>b.people.find(p=>p.id===id);
export const chip=(p,i=0)=>`<span class="face f${i%5}">${esc(p?.name?.slice(0,1))}</span>`;
export const timeLabel=t=>new Date(t).toLocaleString('zh-CN',{month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false});
let toastTimer;
export function toast(msg,ms=3800){const t=$('#toast');t.textContent=msg;t.hidden=false;t.classList.toggle('inmodal',$('#modal').open);if($('#modal').open)$('#modal').append(t);else document.body.append(t);clearTimeout(toastTimer);toastTimer=setTimeout(()=>t.hidden=true,ms)}
export function modal(title,html,cls=''){
 const d=$('#modal');if($('#toast'))document.body.append($('#toast'));
 d.className=cls;d.innerHTML=`<div class="modhead"><h2 id="modal-title">${esc(title)}</h2>${mini('close','close','关闭窗口')}</div><div class="modbody">${html}</div>`;
 if(!d.open)d.showModal();$('.modbody').scrollTop=0;
}
export function close(){if($('#toast'))document.body.append($('#toast'));$('#modal').close()}
export function download(filename,data,mime){
 const href=URL.createObjectURL(new Blob([data],{type:mime}));
 const a=document.createElement('a');a.href=href;a.download=filename;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(href),60000)
}
export async function api(route,body,signal){
 const send=body!==undefined;
 const r=await fetch('/v6-api/'+route,{method:send?'POST':'GET',signal,cache:'no-store',headers:{'X-Contra':'6',...(send&&!(body instanceof FormData)?{'Content-Type':'application/json'}:{})},body:send?(body instanceof FormData?body:JSON.stringify(body)):undefined});
 let j;try{j=await r.json()}catch{throw new Error('工作区服务暂未响应，请重试。')}
 if(!r.ok)throw Object.assign(new Error(j.detail||'未能完成此次操作，请重试。'),{status:r.status});
 return j
}
function localDb(){
 return new Promise((res,rej)=>{const r=indexedDB.open('contra-expense-61',1);r.onupgradeneeded=()=>r.result.createObjectStore('sessions',{keyPath:'id'});r.onsuccess=()=>res(r.result);r.onerror=()=>rej(Error('浏览器没有开放会谈存储权限。'))});
}
export async function storage(method,id){
 const db=await localDb();
 return new Promise((ok,no)=>{const tx=db.transaction('sessions',method==='getAll'||method==='get'?'readonly':'readwrite');const store=tx.objectStore('sessions');const result=store[method](...(id!==undefined?[id]:[]));tx.oncomplete=()=>{db.close();ok(result.result)};tx.onabort=tx.onerror=()=>{db.close();no(Error('浏览器存储不足或不可用，建议下载离场报告。'))}})
}
