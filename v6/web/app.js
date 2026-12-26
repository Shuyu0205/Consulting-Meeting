import {$,esc as h,icon as ic,btn as b,mini,pp,evimg,person,pad,power,labels,stance,chip,timeLabel,toast,modal,close,download,api,storage} from './ui.js';
import {mountSandbox,presetBoard,validateBoard} from './sandbox.js';
import {showReport,exportReport,historyLines,issueGrid,exportTranscript} from './recap.js';
import {portrait,seat,speakerLine,inspectSeats,trust,preview,moved,movement} from './presence.js';

const root=$('#main'),dlg=$('#modal');
const newId=()=>globalThis.crypto.randomUUID?.()||String(Date.now())+Math.random().toString(36).slice(2);
const defaults={provider:'demo',model:'',credential:'',base:''};
const sampleGoal='决定海川制造和望岚商贸各自先试什么，明确南京中心的承接条件与本期投资边界。';
let S=null,cap={},step=0,freeSand=null,inFlight=null,dialogKey='',previewPage=1,large=1,recognizer=null,showPreview=null,voiceMsg='',heard='',lastSpoken='',noteDraft=null,showHelp=false,oldDialog='',dirty=false;
let counterDraft=null, tableProposal=null;
let endAction=null, tested='', unconfirmed='',lastMenu='', modelCandidate=null;
const who=id=>person(S.board,id), focus=id=>S.topics.find(t=>t.id===id),q=()=>S.pickup||S.current?.next;
const fresh=d=>({id:newId(),saved:0,deck:d,discussion:d.topics.map(t=>t.id),goal:d.synthetic?sampleGoal:'请审议首期范围、资源投入和正式移交的前提。',topics:structuredClone(d.topics),
 board:presetBoard(),notes:[],draft:'',turns:[],current:null,pickup:null,opening:null,engine:{...defaults},pinned:'',modelRecord:[],manual:'',switches:[],permissions:false,page:1,report:null,mode:'reply',hideHints:false,annotation:null,prepared:false});
const remote=()=>S.engine.provider!=='demo',latest=()=>S.turns.at(-1),engineText=()=>remote()?(S.pinned||S.engine.model):S.deck.synthetic?'离线演示':'本地引导';
const metaText=x=>x?.live?x.actual:'离线推演';
const authorized=()=>S.deck.synthetic||S.deck.authorized;
const cleanName=x=>String(x).replace(/[\\/:*?"<>|]/g,' ').trim().slice(0,64);
function context(){
 return {board:S.board,goal:S.goal,discussion:S.discussion||S.topics.map(t=>t.id),pages:S.deck.pages,topics:S.topics,notes:S.notes,turns:S.turns,intent:S.mode,respondingTo:!!S.pickup,prompt:q()||null,answer:'',engine:S.engine,deckSeal:S.deck.deckSeal,permissions:S.permissions,pinned:S.pinned}
}
function badge(){
 return b('settings',`<i class="signal ${S.pinned?'active':''}"></i><span>${h(engineText())}</span>${ic('settings',16)}`,'modelbtn','id="model" title="模型、凭证与连接"')
}
function chrome(){
 const steps=['会前准备','参会沙盘','正式会议','离场复盘'];
 $('#bar').innerHTML=`<div class="rail"><button class="brand" data-act="home" title="筹备新会谈"><img src="/v6/mark.svg" alt="">CONTRA<small>6.1</small></button>
 <nav aria-label="会谈阶段">${steps.map((s,i)=>b('step:'+i,s,'navitem',`${step===i?'aria-current="step"':''} ${(i===3&&!S.turns.length||i===2&&step===0&&!q())?'disabled':''}`)).join('')}</nav>
 <div class="tools">${badge()}${mini('library','history','我的会谈','id="library"')}${mini('save','save',S.current?'保存本场到当前浏览器':'保存会前草稿到当前浏览器')}</div></div>`;
 $('#bottom').innerHTML=`<span>CONTRA 6.1 <i></i> ${remote()?(S.pinned?'外部模型 · '+h(S.pinned):'外部模型待调用'):(S.deck.synthetic?'规则推演 · 未调用 GPT':'本地资料引导 · 未调用 GPT')} <i></i> 发言与立场均为模拟</span>`;
}
function render(scroll=true){
 if(freeSand){freeSand();freeSand=null}
 if(step!==2&&recognizer?.busy)recognizer.cancel();
 if(dlg.open)close();dialogKey='';chrome();
 root.className=['preflight','sand','meeting','review'][step];
 document.body.dataset.stage=String(step);
 document.title=['会前准备','参会沙盘','正式会议','你离场后'][step]+' · CONTRA 6.1';
 root.innerHTML='';
 if(step===0)prep();
 else if(step===1){freeSand=mountSandbox(root,{board:structuredClone(S.board),topics:S.topics,discussion:S.discussion,goal:S.goal,onChange:board=>{
 S.board=structuredClone(board);S.permissions=false;dirty=true;
 if(S.proposalBasis){S.proposalBasis.edited=true;const v=$('#team-tag');if(v)v.textContent='已手工调整 · 可复核最初建议'}},
 onBack:()=>go(0),onNext:async board=>{S.board=structuredClone(board);await enter()}});if(remote())offerTable()}
 else if(step===2)meeting();
 else showReport(root,S);
 if(scroll)scrollTo(0,0)
}
function go(idx){
 if(idx===step)return;
 if(idx===3)return finish();
 if(idx<2 && S.current){
  const fork=()=>{
   const {deck,goal,topics,board,engine,discussion,proposalBasis}=S;S={...fresh(deck),board,goal,topics,engine,discussion,proposalBasis,prepared:true,manualAgenda:true};showHelp=false;voiceMsg='';heard='';step=idx;dirty=false;render()
  };
  oldDialog=fork;
  confirmDialog('复用沙盘，另开讨论','新场将沿用材料、目标与沙盘。选“保存并另开”会把本场原页和发言留在当前浏览器。','保存并另开',async()=>{if(await save(false))fork()},
   '<div class="danger-zone">'+b('abandon','舍弃未保存的内容，另开讨论','plain')+'</div>');return
 }
 if(idx===1){
  if(!S.goal.trim()){$('#goal')?.focus();toast('请写下希望这场会谈能决定的事。');return}
  if(!S.topics.length){toast('请先核对议题与正文页。');return}
  if(remote()&&!authorized())return toast('此文件没有外发授权。请显式切换到本地引导，或改用虚构案例。',5600);
 }
 if(idx===2&&!q())return enter();
 step=idx;render()
}
function fail(error){
 const msg=error?.name==='AbortError'?('已取消等待，未写入本次结果。'+(S&&remote()?'已发出的服务请求仍可能计费。':'')):error?.message||'未完成，请重试。';
 if(dlg.open){
  const info=$('#operror')||document.createElement('div');info.id='operror';info.role='alert';info.textContent=msg;$('.modbody').prepend(info);$('.modbody').scrollTop=0
 }else if($('#status-msg')){
  const s=$('#status-msg');s.hidden=false;s.textContent=msg;
  if(step===2&&S.turns.length)s.insertAdjacentHTML('beforeend','　'+b('export-record','导出已有实录','plain'));
  s.scrollIntoView({block:'nearest'})
 }else toast(msg,6400)
}
async function work(label,fn){
 if(inFlight)return;
 const ac=inFlight=new AbortController(),el=$('#progress');
 if(dlg.open)dlg.append(el);else document.body.append(el);
 $('#operror')?.remove();if($('#status-msg'))$('#status-msg').hidden=true;
 el.hidden=false;$('span',el).textContent=label;
 try{return await fn(ac.signal)}
 catch(e){fail(e)}
 finally{el.hidden=true;document.body.append(el);inFlight=null}
}
function confirmDialog(title,msg,confirm,fn,details=''){
 endAction=fn;dialogKey='confirm';modal(title,`<p>${h(msg)}</p>${details}<div class="endrow">${b('close','取消','secondary')}${b('confirm',confirm,'primary')}</div>`,'compact')
}
function panelPage(d,n,where){
 const p=d.pages[n-1];const image=evimg(d,n);
 return image?`<button class="page-image" data-act="${where}" aria-label="放大 P${n} 原页">${image}</button>`:
 `<div class="page-text"><b>P${n}　${p.kind==='hidden'?'隐藏页 · 不参与推理':'仅文字摘录 · 无放映图'}</b><p>${h(p.text)}</p></div>`
}
function pageNavigation(n,mode='page'){
 const d=S.deck,m=d.pages.length;
 return `<div class="pager">${mini(mode+':'+(n-1),'prev','上一页',n<=1?'disabled':'')}<label title="跳到指定页"><select aria-label="跳到指定页" data-jump="${mode}">${d.pages.map(p=>`<option value="${p.p}" ${p.p===n?'selected':''}>P${p.p} ${h(p.title.slice(0,34))}</option>`).join('')}</select><b>${pad(n)}</b> / ${pad(m)} ${ic('down',13)}</label>${mini(mode+':'+(n+1),'next','下一页',n>=m?'disabled':'')}</div>`
}
function strip(n,mode='page'){
 const d=S.deck;
 return `<div class="strip" aria-label="相邻三页">${d.pages.filter(p=>Math.abs(n-p.p)<=3).map(p=>b(mode+':'+p.p,`<span>${evimg(d,p.p)||'P'+p.p}</span><small>${pad(p.p)}${q()?.refs.includes(p.p)?'<em></em>':''}</small>`,'thumb',`title="${h(p.title)}" ${p.p===n?'aria-current="page"':''}`)).join('')}</div>`
}
function prep(){
 const d=S.deck;
 root.innerHTML=`<div class="pagetitle"><div><p class="overline">决策会谈　/　会前准备</p><h1>准备这场会谈</h1></div>
 <div class="actions">${d.synthetic?b('sample-download',ic('dl')+'下载示例 PPT','plain'):b('sample',ic('slide')+'使用内置示例','plain')}
 ${b('upload',ic('upload')+'上传方案','secondary','id="upload"')}</div></div>
 <div id="status-msg" hidden role="alert"></div>
 <div class="prepgrid">
 <section id="source"><div class="filetop">${ic('slide',19)}<strong>${h(d.name)}</strong><span>${d.synthetic?'虚构示例':d.excerpts?'逐页摘录':'我的方案'}</span></div>
 <div id="deckview"></div><div class="dropzone" data-act="upload" role="button" tabindex="0">${ic('upload',19)}<div><b>拖入文件或选择自己的方案</b><small>PPTX 或 .contra 摘录　·　最多 180 页，40 MB</small></div></div></section>
 <section class="brief panel"><div class="between"><h2>会议简报</h2>${b('settings',ic('settings',15)+h(engineText()),'plain minor')}</div>
 <label for="goal">这次希望谈成什么？</label><textarea id="goal" rows="3" maxlength="420" placeholder="例如，先谈清哪部分适合交接，哪些决定仍需试点验证。">${h(S.goal)}</textarea>
 <div class="between brief-label"><b>讨论范围</b>${b('topics',ic('note',15)+'调整议题与页码','plain minor')}</div>
 <div class="topics">${S.topics.filter(t=>!S.discussion||S.discussion.includes(t.id)).map(t=>`<div>${b('page:'+t.refs[0],h(t.title),'topicname')}<span>${pp(t.refs)}</span></div>`).join('')}</div>
 ${remote()?b('agenda','用所选模型重新梳理议题 '+ic('right',15),'plain'):''}
 <p class="fine">${S.manualAgenda?'已保留手工确认的议题和页码，切换模型不会自动覆盖。':!d.synthetic?'页码由本地文字匹配初选，请逐项核对。':'页码来自虚构案例，可按会议目标调整。'}${d.excerpts?'当前仅可核查文字摘录。':''}</p>
 <div class="briefend">${b('step:1','进入参会沙盘 '+ic('right',18),'primary wide','id="toSandbox"')}
 <div class="privacy">${ic('lock',14)}<span>${remote()?'外发前需明确确认，上传和放映均在本工作区完成。':'方案在本工作区处理。未经确认，不向外部模型发送资料。'}</span></div></div></section>
 </div>`;
 viewer();
 $('#goal').oninput=e=>{S.goal=e.target.value;S.permissions=false;S.prepared=!!S.manualAgenda;dirty=true};
 const host=$('#source');for(const name of ['dragenter','dragover','dragleave','drop'])host.addEventListener(name,e=>{
  e.preventDefault();host.classList.toggle('drag',name==='dragover'||name==='dragenter');
  if(name==='drop'&&e.dataTransfer.files[0])upload(e.dataTransfer.files[0])
 });
 $('.dropzone').onkeydown=e=>{if([' ','Enter'].includes(e.key)){e.preventDefault();$('#file').click()}}
}
function viewer(){
 const n=S.page,d=S.deck,p=d.pages[n-1],live=step===2;
 const tag=d.excerpts?'文字摘录':p.kind==='hidden'?'隐藏页':p.kind==='ocr'?'图片文字待核':'方案原页';
 $('#deckview').innerHTML=`<div class="folio ${live?'active':''}">${panelPage(d,n,'zoom:'+n)}<div class="foliotools"><div class="folio-label">${live?'<span>'+tag+'</span>':ic('slide',16)+'<span>'+tag+'</span>'}${!live&&d.excerpts?' · 无放映图':''}</div>${pageNavigation(n)}
 <div class="folio-actions">${live?b('note',ic('note',16)+'核注','plain','id="note"'):''}${mini('zoom:'+n,'expand','放大阅读')}</div></div></div>
 ${strip(n)}
 ${live?`<div class="attribution"><div>${ic('link',15)} <span>本次引用</span> ${pp(q().refs)}${q().refs.includes(n)?'':b('page:'+q().refs[0],'回到引用','plain minor')}</div>${b('notes','核注记录'+(S.notes.length?' · '+S.notes.length:'')+ic('next',14),'plain minor')}</div>`:''}`;
}
function setPage(n){
 if(!(n>=1&&n<=S.deck.pages.length))return;
 if(step===3||(dlg.open&&dialogKey!=='note'))return zoom(n);
 S.page=n;viewer();
}
function upload(f){
 if(inFlight||step!==0)return;
 if(f&&(!/\.(pptx|contra)$/i.test(f.name)||f.size>41943040)){toast('请选择 40 MB 以内的 PPTX 或 .contra 文件。');return}
 work('正在工作区渲染放映原页…',async signal=>{
  const form=new FormData();if(f)form.set('deck',f);
  const deck=await api(f?'upload':'example',f?form:undefined,signal);
  const e=S.engine;tableProposal=null;S=fresh(deck);S.engine=e;voiceMsg='';heard='';showHelp=false;noteDraft=null;dirty=true;render();
  toast('载入 '+deck.pages.length+' 页。'+(deck.synthetic?'已识别为内置虚构材料。':'未经确认，未外发。'))
 })
}
function topicsModal(){
 dialogKey='topics';
 modal('讨论范围与依据页',`<p class="muted">勾选本场要讨论的事项，其余议题保留在沙盘，可在会中主动提出。每项可改名，填写 1 至 6 个原页页码，用空格或逗号分开。</p>
 <div class="edit-topics">${S.topics.map((t,i)=>`<div><label class="scope-check" title="本次讨论"><input type="checkbox" aria-label="本次讨论第 ${i+1} 项" data-include="${t.id}" ${!S.discussion||S.discussion.includes(t.id)?'checked':''}></label><input aria-label="议题 ${i+1}" maxlength="50" value="${h(t.title)}"><input aria-label="页码 ${i+1}" value="${t.refs.join(', ')}"></div>`).join('')}</div>
 <div class="endrow">${b('close','取消','secondary')}${b('topics-save','保存范围','primary')}</div>`)
}
function setTopics(){
 const topics=[...document.querySelectorAll('.edit-topics>div')].map((row,i)=>{
  const [t,r]=row.querySelectorAll(':scope>input'),refs=[...new Set(r.value.trim().split(/[，,、\s]+/).map(n=>Number(n.replace(/^P/i,''))))];
  if(!t.value.trim()||refs.length>6||refs.some(n=>!Number.isInteger(n)||!S.deck.pages[n-1]?.text))throw Error('请核对第 '+(i+1)+' 项，页码需指向有正文的页面。');
  return {...S.topics[i],title:t.value.trim(),refs}
 });
 const discussion=[...dlg.querySelectorAll("input[data-include]:checked")].map(el=>el.dataset.include);
 if(!discussion.length)throw Error("请至少保留一项讨论。");
 S.discussion=discussion;S.topics=topics;S.permissions=false;S.prepared=true;S.manualAgenda=true;dirty=true;render(false)
}


let modelRevision=0;
function providerLabel(m){
 return m.provider==='openai'?'OpenAI':m.provider==='compatible'?m.base:'本地'
}
function modelSignature(m){return JSON.stringify([m.provider,m.base,m.credential,m.model])}
function settings(m=S.engine){
 if(!cap.providers?.length)return toast('正在读取服务端凭证状态，请稍后重试。');
 dialogKey='settings';modelCandidate={...m};modelRevision++;
 const frozen=!!q(),selected=m.provider,yes=selected!=='demo';
 const profiles=cap.providers.filter(p=>p.provider===selected);
 const profile=m.credential?profiles.find(p=>p.credential===m.credential):profiles[0];
 const input=(title,id,v,attrs='')=>`<label class="stack">${title}<input id="${id}" autocomplete="off" spellcheck="false" value="${h(v)}" ${frozen?'readonly':''} ${attrs}></label>`;
 const state=remote()?(S.pinned?'已调用':'待调用'):'当前';
 const test=profile?.configured&&tested.signature===modelSignature(m)?tested.label:'尚未测试推理';
 modal('推理与连接',`<style>
 .provider-settings .stack.api-form{gap:11px}
 .provider-settings .api-form .notice{font-size:12px;padding:10px 13px}
 .provider-settings .endpoint{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:12px}
 .provider-settings .catalog{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:8px}
 .provider-settings .stack{min-width:0}.provider-settings .fine{overflow-wrap:anywhere;margin:0}
 .provider-settings .active-engine{margin:0 0 14px;color:var(--green)}
 .provider-settings #probe-info{flex:1;min-width:130px}
 .provider-settings .endrow{margin-top:14px}
 @media(max-width:590px){.provider-settings .endpoint{grid-template-columns:minmax(0,1fr)}}
 </style>
 <p class="fine active-engine">${state}　<b>${h(providerLabel(S.engine))} · ${h(engineText())}</b>${frozen?'　已锁定本场推理方式':''}</p>
 <div class="engine-picker">${[['openai','OpenAI GPT'],['compatible','其他服务'],['demo',S.deck.synthetic?'离线演示':'本地引导']].map(([k,title])=>b('engine:'+k,title,'',`aria-pressed="${k===selected}" ${frozen?'disabled':''}`)).join('')}</div>
 ${yes?`<div class="stack api-form">
 <div class="endpoint">
 ${input('服务地址','api-base',m.base||profile?.base||'',(selected==='openai'?'readonly ':'')+'maxlength="260" placeholder="https://服务商域名/v1"')}
 <label class="stack">服务端凭证别名<select id="api-alias" ${frozen?'disabled':''}>
 <option value="" disabled ${!profile?'selected':''}>尚无配对凭证</option>
 ${profiles.map(p=>`<option value="${h(p.credential)}" ${profile===p?'selected':''}>${h(p.credential)} · ${p.configured?'已配置':'未就绪'}</option>`).join('')}</select></label>
 </div>
 <div class="notice" id="cred-note">${selected==='openai'?'OpenAI Responses API · 密钥通过服务端 OPENAI_API_KEY 配置。':'兼容 Chat Completions 的 JSON 服务。请在服务端配对配置 CONTRA_TEAM_BASE_URL 与独立的 CONTRA_TEAM_API_KEY，重新打开设置后生效。'}请勿在页面输入密钥。</div>
 ${frozen?'':`<div class="stack">
 <div class="catalog"><select id="model-list" aria-label="服务商模型列表" disabled><option value="">可从列表选择，也可直接手填</option></select>
 ${b('fetch-models','获取模型','secondary','id="fetch-models"')}</div>
 <span class="fine" role="status" id="list-info">仅查询此凭证可见的模型。列表不代表推理可用。</span>
 </div>`}
 ${input('模型 ID','api-model',m.model|| (selected==='openai'?cap.default:''),'maxlength="99" placeholder="手填服务商提供的模型 ID"')}
 <div class="between">${b('probe','测试连接','secondary','id="probe"')}<span role="status" id="probe-info" class="fine">${h(test)}</span></div>
 <p class="fine">测试只发送一次虚构推理请求，可能计费。${authorized()?'会谈内容另行授权。':'当前文件未授权外发，无法使用外部推理。'}</p></div>`:
 `<div class="notice"><b>${S.deck.synthetic?'内置案例 · 可解释的规则推演':'上传方案 · 有限的本地资料引导'}</b><p>${S.deck.synthetic?'由本工作区的规则引擎模拟提问、判断与立场变化，适合走查流程。':'可翻页、核注、组织议题、记录意见和导出复盘。当前不会对陌生方案作出模型级事实裁定。'} 不会调用 GPT 或上版推理模型，也不会发送到外部服务。</p></div>`}
 <div class="endrow">${b('close',frozen?'关闭':'取消','secondary')}${frozen?'':b('apply-engine',yes?'选择此模型':'使用此方式','primary')}</div>`,'provider-settings')
}
function config(discover=false){
 if(modelCandidate.provider==='demo')return {...defaults};
 const engine={provider:modelCandidate.provider,model:discover?'':$('#api-model').value.trim(),base:$('#api-base').value.trim().replace(/\/$/,''),credential:$('#api-alias').value};
 if(!engine.base||!engine.credential)throw Error('请先在服务端完成地址和凭证配对。');
 if(!cap.providers.some(p=>p.provider===engine.provider&&p.credential===engine.credential&&p.base===engine.base))throw Error('服务地址与凭证未配对。不会向其他地址发送密钥。');
 if(!discover&&!/^[a-zA-Z0-9][a-zA-Z0-9:/._@-]{0,98}$/.test(engine.model))throw Error('请选择或手填服务商提供的模型 ID。');
 return engine
}
function resetCatalog(prompt){
 const list=$('#model-list');
 list.replaceChildren(new Option(prompt,''));list.disabled=true;
}
function describeCatalog(){
 const list=$('#model-list'),chosen=$('#api-model').value.trim();
 if(list.disabled)return;
 list.value=chosen;
 const missing=!!chosen&&list.selectedIndex<0;
 if(missing)list.selectedIndex=0;
 $('#list-info').textContent=(list.dataset.partial==='true'?'已显示部分模型。':'')+
  (missing?'所填 ID 未在列表内，已保留输入。':'已获取模型列表。')+'列表查询不验证推理能力。';
}
function invalidateModel(el){
 modelRevision++;tested='';$('#operror')?.remove();
 $('#probe-info').textContent='设置已变化，请重新测试';
 if(el.id==='api-alias'||el.id==='api-base'){
  const profiles=cap.providers.filter(p=>p.provider===modelCandidate.provider);
  if(el.id==='api-alias')$('#api-base').value=profiles.find(p=>p.credential===el.value)?.base||'';
  else{
   const matches=profiles.filter(p=>p.base===el.value.trim().replace(/\/$/,''));
   const alias=$('#api-alias');
   if(!matches.some(p=>p.credential===alias.value))alias.value=matches.length===1?matches[0].credential:'';
  }
  $('#api-model').value='';
  resetCatalog('服务已变化，请重新获取');
  $('#fetch-models').textContent='获取模型';
  $('#list-info').textContent='更换服务需要独立配对的凭证。';
 }else{
  if(el.id==='model-list'&&el.value)$('#api-model').value=el.value;
  describeCatalog()
 }
}
async function fetchModels(){
 const m=config(true),revision=modelRevision;
 const info=$('#list-info'),list=$('#model-list');
 resetCatalog('正在获取模型…');info.textContent='只查询当前服务的模型目录。';
 return work('正在查询模型列表…',async signal=>{
  try{
   const data=await api('models',m,signal);
   if(revision!==modelRevision)return;
   if(data.provider!==m.provider||data.base!==m.base||data.credential!==m.credential||!Array.isArray(data.models))throw Error('模型列表与当前服务不匹配，请重新获取。');
   const ids=data.models;
   resetCatalog(ids.length?'选择模型 · '+ids.length+' 个':'列表为空，可手填模型 ID');
   for(const id of ids)list.add(new Option(id,id));
   list.disabled=!ids.length;
   list.dataset.partial=String(!!data.truncated);
   $('#fetch-models').textContent='刷新列表';
   if(ids.length)describeCatalog();else info.textContent='此凭证下未发现可列出的模型，可手填 ID 测试。';
  }catch(e){
   if(revision!==modelRevision)return;
   resetCatalog('可直接手填模型 ID');info.textContent=e.name==='AbortError'?'已取消读取。':e.message;
  }
 })
}
async function probe(){
 const m=config(),revision=modelRevision;tested='';$('#probe-info').textContent='正在测试…';
 return work('只发送连接测试，不携带会谈材料…',async signal=>{
  try{
   const x=await api('probe',m,signal);
   if(revision!==modelRevision)return;
   if(!x.live||x.provider!==m.provider||x.base!==m.base||x.requested!==m.model||!x.actual)throw Error('服务回报与本次请求不一致。');
   tested={signature:modelSignature(m),label:'测试成功 · '+providerLabel(m)+' · '+x.actual+(x.elapsedMs?' · '+(x.elapsedMs/1000).toFixed(1)+' 秒':'')};
   $('#probe-info').textContent=tested.label;
  }catch(e){
   if(revision!==modelRevision)return;
   $('#probe-info').textContent=e.name==='AbortError'?'已取消测试，已发出的请求仍可能计费。':'推理测试失败';
   throw e
  }
 })
}
function applyEngine(){
 const m=config();if(S.current)return;
 if(m.provider!=='demo'&&!authorized())throw Error('本份材料未获授权，仅可在本工作区处理。');
 S.engine=m;S.permissions=false;tableProposal=null;S.prepared=!!S.manualAgenda;S.pinned='';S.modelRecord=[];dirty=true;
 close();chrome();if(step===0)prep();else if(step===1)render(false);toast(m.provider==='demo'?'已选择本地方式。':'已选择 '+m.model+'，尚未调用会谈推理。')
}
function approveExternal(then){
 if(!remote()||S.permissions)return then();
 if(!authorized())return toast('材料没有外发授权，未发送。');
 endAction=()=>{if(!$('#consent-send').checked){fail(Error('确认资料和所有发言可外发后方能继续。'));return}S.permissions=true;close();return then()};
 dialogKey='confirm';
 modal('确认本场外部推理',`<p>服务地址　<b>${h(S.engine.base)}</b></p><p>指定模型　<b>${h(S.engine.model)}</b></p>
 <div class="notice">发送本份材料的可见页文、会谈目标、沙盘档案与关系、已提交的发言、核注和决策轨迹。原始 PPTX、放映图、录音和未发言草稿不发送。议题梳理、开场、每次提交、手动转场及生成复盘都会调用模型，可能产生费用。不会自动改用其他服务。</div>
 <label class="check"><input type="checkbox" id="consent-send">我确认本场材料、人员信息与后续发言仅含获准外发的虚构内容，不含真实客户资料。</label>
 <div class="endrow">${b('close','取消','secondary')}${b('confirm','确认并继续','primary')}</div>`,'compact')
}
function remember(meta,what){
 if(meta.live)S.pinned=meta.actual;
 S.modelRecord.push({...meta,what,at:S.turns.length,when:Date.now()});
}
async function planTopics(signal){
 const r=await api('agenda',context(),signal);S.topics=r.topics;S.manualAgenda=false;S.permissions=false;remember(r.engine,'议题梳理');S.prepared=true;dirty=true;
}
function planAction(){
 return approveExternal(()=>work('正在核对页文与决策议题…',async signal=>{await planTopics(signal);render(false);toast('议题已按页文重新梳理，请核对依据。')}))
}
function openSandbox(){
 if(step===0&&!S.goal.trim()){go(1);return}
 if(step===0&&remote()&&!S.prepared)return approveExternal(()=>work('正在由所选模型梳理决策议题…',async signal=>{await planTopics(signal);go(1)}));
 go(1)
}
async function enter(){
 if(!S.goal.trim()){go(0);$('#goal')?.focus();toast('请先写下本次会谈目标。');return}
 const msg=validateBoard(S.board,S.topics);if(msg)return toast(msg);
 return approveExternal(()=>work('正在根据参会人的关切安排开场…',async signal=>{
  const r=await api('respond',context(),signal);
  // Start from the same saved brief as often as necessary. A meeting never overwrites its brief.
  if(S.saved){S.id=newId();S.saved=0}
  S.opening=r;S.current=r;S.page=r.next.refs[0];remember(r.engine,'会议开场');
  step=2;dirty=true;render()
 }))
}
function docMove(n){
 if(!S.deck.pages[n-1])return;
 if(dialogKey==='note'){
  noteCache();
  if(S.deck.pages[n-1].kind!=='hidden')noteDraft.opened=[...new Set([...(noteDraft.opened||[]),n])];
  S.page=n;viewer();return noteModal(true)
 }
 zoom(n)
}
function zoom(n){
 large=n;dialogKey='zoom';const d=S.deck,p=d.pages[n-1];
 modal((d.excerpts?'文字摘录':'方案原页')+'　P'+n,`<div class="zoom-body"><div class="zoom-actions">${pageNavigation(n,'zoom')}${evimg(d,n)?b('magnify',ic('search')+'放大','secondary'):''}
 ${step===2?b('pin-note',ic('note')+'核注本页','primary'):''}</div>
 <div class="bigpaper">${evimg(d,n)||`<p>${h(p.text||'无可见文字')}</p>`}</div>
 ${strip(n,'zoom')}
 <details><summary>本页提取的文字　·　${p.kind==='ocr'?'图像识别结果需复核':p.kind==='hidden'?'隐藏页未取证':'以放映画面为准'}</summary><p class="visibleText">${h(p.text)}</p></details></div>`,'wide-modal')
}
function noteCache(){
 const x=$('#annotation');if(x&&noteDraft){noteDraft.text=x.value;noteDraft.intent=$('#intent').value}
}
function noteModal(hold=false){
 if(!hold)noteDraft={at:S.turns.length,p:S.page,text:'',intent:'更正前提',question:q().text,topic:q().topic,opened:[S.page]};
 dialogKey='note';const n=S.page,d=S.deck;
 modal('核对依据与顾问意见',`<div class="notelayout"><div><div class="between">${pageNavigation(n,'doc')}<span class="muted">${d.excerpts?'文字摘录 · 无放映图':'方案原页'}</span></div>
 <div class="bigpaper">${evimg(d,n)||`<p>${h(d.pages[n-1].text||'隐藏页')}</p>`}</div>${strip(n,'doc')}
 <details><summary>本页可核查文字</summary><p class="visibleText">${h(d.pages[n-1].text)}</p></details></div>
 <div class="annotation"><b>${h(who(q().speaker).name)} · ${h(who(q().speaker).title)}</b><p>${h(q().text)}</p>
 <div class="actions">引用 ${pp(q().refs,'doc')}</div>${(q().basis||[]).filter(a=>a.p===n).map(a=>`<blockquote>所据原文　${h(a.quote)}</blockquote>`).join('')}
 ${noteDraft.opened?.length>1?`<div class="fine notes-opened">核对时查看过 ${pp(noteDraft.opened,'doc')} ${b('keep-main','仅保留记录页','plain minor')}</div>`:''}
 <label>记录于 P${noteDraft.p} ${n!==noteDraft.p?b('rebind','改记在 P'+n,'plain minor'):''}</label>
 <select id="intent">${['更正前提','保留意见','待澄清','暂时搁置'].map(t=>`<option ${t===noteDraft.intent?'selected':''}>${t}</option>`).join('')}</select>
 <textarea id="annotation" rows="4" maxlength="1200" placeholder="指出页文和判断之间的差别，或写明还需确认的条件。">${h(noteDraft.text)}</textarea>
 <p class="fine">核注与核对时查看的原页会纳入复盘。带回草稿后仍可修改，不会自动发言。${remote()?'下一轮将作为顾问意见发给所选模型。':''}</p>
 <div class="actions">${b('log-note','只记录','secondary')}${b('add-note','带回草稿 '+ic('right'),'primary')}</div></div></div>`,'note-modal')
}
function commitNote(compose){
 noteCache();
 if(!noteDraft?.text.trim())throw Error('请写下需要保留的判断或待核事实。');
 if(S.notes.length>=90)throw Error('本场最多可记 90 条核注。');
 if(compose&&S.draft.length+noteDraft.text.length>=3900)throw Error('草稿过长，请先只记录核注。');
 const note={...noteDraft,text:noteDraft.text.trim(),opened:noteDraft.opened.filter(p=>p!==noteDraft.p)};
 S.notes.push(note);dirty=true;S.report=null;
 if(compose){S.draft=[S.draft,note.text].filter(Boolean).join('\n');S.mode='clarify'}
 noteDraft=null;close();render(false);if(compose)$('#draft').focus();
 toast('已记入 P'+note.p+(compose?'，发言前可编辑。':' 的复盘核注。'))
}
function notes(){
 dialogKey='notes';
 modal('本场核注',S.notes.length?S.notes.map((n,i)=>`<div class="logline"><div class="between"><span>${pp([n.p],'zoom')}　${h(n.intent)}</span>${b('reuse:'+i,'带回草稿','plain minor')}</div><p>${h(n.text)}</p><small>${h(n.question||'')}</small></div>`).join(''):'<p>尚未核注。打开原页旁的「核注」可记录异议或暂缓事项。</p>')
}


function position(id){return S.current.positions.find(p=>p.id===id)}
const seatIndex=p=>S.board.people.findIndex(x=>x.id===p.id);
const animated=new WeakSet();
function actor(p){return portrait(seatIndex(p),position(p.id))}
function seatNavigation(){
 const el=$('.seats'),nav=$('#seatScroll');
 if(!el||!nav)return;
 const width=el.scrollWidth-el.clientWidth;
 nav.hidden=width<2;
 if(nav.hidden)return;
 nav.querySelector('[data-act="prev-seat"]').disabled=el.scrollLeft<1;
 nav.querySelector('[data-act="next-seat"]').disabled=el.scrollLeft>=width-1;
}
function focusSeat(){
 const seats=$('.seats'),talking=$('.seat.talking');
 if(talking&&seats.scrollWidth>seats.clientWidth){
  const shift=talking.getBoundingClientRect().left-seats.getBoundingClientRect().left;
  if(shift<0||shift+talking.offsetWidth>seats.clientWidth){
   seats.scrollLeft+=shift-seats.clientWidth/2+talking.offsetWidth/2
  }
 }
 seatNavigation()
}
window.addEventListener('resize',focusSeat);
function meeting(){
 const curr=S.current,ask=q(),p=who(ask.speaker),topic=focus(ask.topic);
 const past=(S.turns.at(S.manual?-1:-2)?.result||S.opening).positions;
 const animate=curr===latest()?.result&&!animated.has(curr);
 animated.add(curr);
 root.innerHTML=`<div class="meeting-head between"><div class="actions subject">
 ${b('agenda-list',h(topic.title)+ic('down',16),'subject-button','id="agenda"')}<span>${h(S.deck.name)}</span></div>
 <div class="actions">${b('timeline',ic('history')+'会谈轨迹','plain','id="trail"')}${b('rights',ic('people')+'立场与权责','plain','id="rights"')}
 ${b('finish','结束并复盘 '+ic('right',16),ask.phase==='wrap'?'primary':'secondary','id="finish" '+(!S.turns.length?'disabled':''))}</div></div>
 <div id="status-msg" role="alert" hidden></div>
 <div class="floor"><div class="projector"><div id="deckview"></div>
 ${latest()?`<div class="checkpoint">
 <div class="between"><span>${h(focus(latest().prompt.topic).title)}　·　${h(latest().result.decision.label)}</span>${b('timeline','查看依据 '+ic('next',14),'plain minor')}</div><p>${h(latest().result.decision.why)}</p></div>`:''}</div>
 <section class="conversation panel">
 <div class="peoplebar"><div class="between">${latest()?b('timeline','上项 · '+h(latest().result.decision.label)+ic('next',13),'plain minor','title="查看上一项判断依据"'):`<span class="kicker">参会人 · ${S.board.people.length}</span>`}<span class="fine seat-title"><span>立场与信任 · 模拟</span><span id="seatScroll" hidden>${mini('prev-seat','prev','向左查看参会人')}<small>${S.board.people.length} 席</small>${mini('next-seat','next','向右查看参会人')}</span></span></div>
 <div class="seats">${S.board.people.map((m,i)=>seat(m,i,position(m.id),past.find(z=>z.id===m.id),m.id===p.id,animate&&m.id===latest()?.prompt.speaker)).join('')}</div>
 <button type="button" id="seatConcern" class="seat-concern"></button></div>
 <div class="exchange">
 ${S.pickup?`<div class="picked between"><span>先回应刚才的补充</span>${b('unpick','回到 '+h(who(curr.next.speaker).name)+' 的提问','plain minor')}</div>`:curr.reactions.map((r,i)=>`<div class="bubble"><b>${h(who(r.id).name)}</b><span>${h(r.text)}</span>${b('pick:'+i,'接话','interject',`aria-label="接住${h(who(r.id).name)}的补充"`)}</div>`).join('')}
 <div class="speaker between"><div>${speakerLine(p,seatIndex(p),position(p.id))}</div>
 ${b('person:'+p.id,({approve:'有批准权',consent:'专业把关',advise:'提供建议',inform:'知悉'})[p.powers[ask.topic]]+ic('next',13),'plain minor')}</div>
 <p class="ask" id="currentQuestion">${h(ask.text)}</p>
 <div class="intention between"><div>${pp(ask.refs)}${ask.basis?.length?b('basis','所据原文','plain minor basis'):''}</div>
 ${S.hideHints?'':b('hint',ic('lens',17)+'对方在问什么 '+ic('down',13),'plain minor','aria-expanded="'+showHelp+'"')}</div>
 <div class="hint" ${!showHelp||S.hideHints?'hidden':''}>${h(ask.hint)}</div>
 </div><div class="answerbox">
 <div class="answerTools"><span>${S.mode==='clarify'?'澄清或反问':ask.phase==='wrap'?'可以复盘，或再补充一句':'我的回应'}</span>${b('clarify',S.mode==='clarify'?'回到回应':'我想先澄清','plain minor')}</div>
 <div class="response"><textarea id="draft" maxlength="3900" rows="4" aria-label="我的回应" placeholder="${S.mode==='clarify'?'可以反问条件、指出前提不同，或保留意见…':'说说你的判断，也可以讲个可比案例…'}">${h(S.draft)}</textarea><div id="voicepane" hidden aria-live="polite"></div>
 <div class="between inputrow"><div class="actions">${b('mic',ic('mic')+'语音输入','plain','id="mic"')}${b('cancel-mic','取消','plain minor','id="cancelMic" hidden')}</div>
 ${b('send','发言 '+ic('arrow',18),'primary','id="speak"')}</div></div>
 ${S.hideHints?'':'<div id="draftPreview" aria-live="polite" role="status" hidden></div>'}
 <div class="fine inputnote">${remote()?'提交后发送给 '+h(S.pinned||S.engine.model):'提交后才进入会谈'}　·　Ctrl / ⌘ + Enter</div></div></section>
 </div>`;
 showPreview=preview(ask,p);viewer();controls();showPreview(S.draft);
 const seats=$('.seats');
 seats.onscroll=seatNavigation;focusSeat();
 inspectSeats(seats,S.board,curr.positions,p.id,past,latest()?.prompt.speaker);
 $('#draft').oninput=e=>{S.draft=e.target.value;dirty=true;controls();showPreview(S.draft,e.isComposing)};
 $('#draft').oncompositionend=e=>showPreview(e.target.value);
 $('#draft').onkeydown=e=>{if(!e.isComposing&&e.key==='Enter'&&(e.ctrlKey||e.metaKey)){e.preventDefault();submit()}}
}
function controls(){
 const t=$('#draft');if(!t)return;
 const v=recognizer?.busy,rec=recognizer?.recording;
 t.readOnly=!!v;
 $('#mic').disabled=!!(v&&!rec);
 $('#mic').innerHTML=v?ic('stop')+(rec?'停止听写':'处理中…'):ic('mic')+'语音输入';
 $('#mic').classList.toggle('recording',!!v);$('#mic').setAttribute('aria-pressed',rec?'true':'false');
 $('#speak').disabled=!!v||!S.draft.trim()||S.turns.length>=30;
 $('#cancelMic').hidden=!v;
 const vbox=$('#voicepane');vbox.hidden=!(voiceMsg||heard);vbox.textContent=[voiceMsg,heard].filter(Boolean).join('　')
}
function setupVoice(){
 if(!window.ContraVoice)return;
 recognizer=new window.ContraVoice({
  onState:({state,message})=>{
   voiceMsg=message||'';
   if(['cancelled','error','ready'].includes(state))heard='';
   controls();
   if(step===2&&['cancelled','error'].includes(state))showPreview?.(S.draft)
  },
  onText:(t,{final})=>{
   if(step!==2)return;
   if(final){
    S.draft=[S.draft.trim(),t].filter(Boolean).join('\n');
    if($('#draft'))$('#draft').value=S.draft;dirty=true;heard=''
   }else heard=t;
   controls();showPreview?.([S.draft,heard].filter(Boolean).join(' '),false,final)
  }
 })
}
function mic(){
 if(recognizer?.recording){recognizer.stop();return}
 if(!cap.speech||!recognizer){voiceMsg='本地语音服务不可用，请直接键入。';controls();return}
 if(!window.navigator.mediaDevices?.getUserMedia||!isSecureContext){voiceMsg='当前浏览器无法使用麦克风。请通过 HTTPS 或本机浏览器访问，也可继续键入。';controls();return}
 heard='';recognizer.start()
}
function checkVoice(){
 if(recognizer?.busy){toast('请先停止听写并核对草稿，或取消录音。');return false}
 return true
}
async function submit(){
 if(inFlight||!checkVoice()||!S.draft.trim())return;
 if(S.draft.length>3900)return toast('这段发言较长，请拆成两次提交。');
 if(remote()&&!S.permissions)return approveExternal(submit);
 const answer=S.draft.trim(),prompt=q();
 await work((remote()?engineText()+' · ':'')+'正在听取各方意见…',async signal=>{
  const r=await api('respond',{...context(),answer},signal);
  S.turns.push({prompt,answer,mode:S.mode,result:r,manual:!!S.manual,respondingTo:!!S.pickup,when:Date.now()});S.pickup=null;
  remember(r.engine,'发言核验与接话');S.current=r;S.page=r.next.refs[0];S.manual='';S.report=null;
  S.mode='reply';S.draft='';voiceMsg='';heard='';dirty=true;
  render(false);if(innerWidth<=920)$('#currentQuestion')?.scrollIntoView({block:'center'});
  if(S.turns.length>=30)toast('已到本场记录上限，可结束并复盘。')
 })
}
function pick(i){
 const r=S.current.reactions[i];
 if(r&&latest()){
  const prev=latest().prompt;
  S.pickup={speaker:r.id,topic:prev.topic,text:r.text,refs:prev.refs,basis:prev.basis||[],
    reason:'顾问主动接续 '+who(r.id).name+' 在上一次发言后的补充，尚未回应下一项提问。',
    hint:position(r.id).reason}
 }else S.pickup=null;
 S.page=q().refs[0];dirty=true;render(false);
 $('#draft').focus({preventScroll:true});
 $('#currentQuestion').scrollIntoView({block:'nearest'})
}
function agendaList(){
 dialogKey='agenda-list';
 modal('正在讨论的事项',`<p class="notice">${h(S.goal)}</p><p class="muted">客户会根据你的回应自动接话或换题。也可以由你主动带回某个议题。</p>${S.topics.map(t=>{
  const seen=S.turns.filter(x=>x.prompt.topic===t.id);
  const active=t.id===q().topic;return b('jump:'+t.id,`<strong>${h(t.title)}</strong><span>${active?'讨论中':seen.length?seen.at(-1).result.decision.label:S.discussion&&!S.discussion.includes(t.id)?'本场议程外':'未涉及'} ${active?'':ic('next',15)}</span>`,'agenda-row',active?'disabled':'')
 }).join('')}<div class="fine">手动改变议题会单独记录，不会替你发言或改变任何人的立场。</div>
 <div class="between">${b('hints',S.hideHints?'启用方向提示':'关闭方向提示','plain')}${b('close','返回会场','secondary')}</div>`,'compact')
}
async function jump(id){
 if(id===q().topic)return;
 if(S.draft.trim()&&dialogKey!=='confirm'){
   return confirmDialog('保留草稿并换题','你还没有提交当前草稿。换题后它会继续保留在输入框。','保留并换题',()=>{close();return jump(id)})
 }
 if(remote()&&!S.permissions)return approveExternal(()=>jump(id));
 await work('切换讨论事项…',async signal=>{
  const r=await api('respond',{...context(),manual:id},signal);
  S.switches.push({at:S.turns.length,before:q(),to:r.next,when:Date.now()});S.current=r;
  S.pickup=null;S.page=r.next.refs[0];S.manual=id;S.report=null;remember(r.engine,'手动转场');dirty=true;render()
 })
}
function profile(id){
 const p=who(id),pos=position(id),t=focus(q().topic),rels=S.board.relations.filter(x=>x.from===id||x.to===id);
 dialogKey='person';
 modal(p.name+'　·　'+p.title,`<div class="personIntro"><div>${actor(p)} ${stance(p.support)} → ${stance(pos.support)}</div><span>${h(t.title)} · ${power[p.powers[t.id]]} · ${['','参考','重要','主责'][p.influence[t.id]]}</span></div>
 <div class="notice"><b>当前判断 · 模拟</b><p>${h(pos.reason)}</p>${pos.answerQuote?`<p>回应原话「${h(pos.answerQuote)}」</p>`:''}
 ${Number.isInteger(pos.trust)?`<p class="profile-trust"><b>对顾问的信任　${trust(pos)}</b>${pos.cue?'　·　'+h(pos.cue):''}</p>${pos.trustReason?`<p>${h(pos.trustReason)}</p>`:''}`:''}</div>
 ${S.turns.length?'<h3>各议题最近的判断</h3>'+S.topics.map(o=>{
 const u=S.turns.findLast(v=>v.prompt.topic===o.id);
 if(!u)return '';
 const corrected=S.turns.findIndex(t=>t.result.judgment.resolves.includes(S.turns.indexOf(u)+1));
 if(corrected>=0)return `<div class="logline"><strong>${h(o.title)}</strong><p class="fine">发言 ${corrected+1} 已更正，待重议。</p></div>`;
 const z=u.result.positions.find(v=>v.id===id),issue={ready:'愿意推进',reserved:'有保留',open:'待确认',outside:'不涉此项'};
 return `<div class="logline"><div class="between"><strong>${h(o.title)}</strong><span>${issue[z.issue]||'未单列'}　·　${power[p.powers[o.id]]}</span></div><p class="fine">${h(z.reason)}</p></div>`
 }).join(''):''}
 <dl class="rows">${[['专业背景',p.background],['项目利益',p.interests],['主要顾虑',p.concerns],['权责边界',p.boundary],['议题',p.focus.map(x=>focus(x).title).join('、')],['关系',rels.map(r=>who(r.from).name+' → '+who(r.to).name+' · '+r.type+' '+r.note).join('\n')]].map(([k,v])=>`<dt>${k}</dt><dd>${h(v)||'未设置'}</dd>`).join('')}</dl>
 <h3>立场与信任变化</h3>${S.turns.map((u,i)=>{
 const a=(i?S.turns[i-1].result:S.opening).positions.find(o=>o.id===id),v=u.result.positions.find(o=>o.id===id);
 const correction=S.turns.findIndex(t=>t.result.judgment.resolves.includes(i+1));
 return moved(a,v)?`<div class="logline"><small>发言 ${i+1}　${movement(a,v)}${correction>=0?' · 已更正，见发言 '+(correction+1):''}</small><p>${h(v.reason)}</p>${a.trust!==v.trust&&v.trustReason?`<p class="fine">${h(v.trustReason)}</p>`:''}</div>`:''
 }).join('')||'<p class="muted">尚无变化。</p>'}
 ${step===2?b('ask-person:'+p.id,'请'+h(p.name)+'补充看法','secondary')+'<p class="fine">只在草稿中添加称呼。请写好想澄清的事，再由你发言。</p>':''}`)
}
function rights(){
 counterDraft=null;dialogKey='rights';
 modal('立场和决策权',`<p>最高决策人　<b>${h(who(S.board.highest)?.name||'场外决策')}</b></p>
 <p class="fine">支持度随回应变化，授权单独记录。可调整下方审批权限作同场对照，原会谈不变。</p>
 ${issueGrid(S)}${S.comparison?`<div class="notice between"><span>已保留发言 ${S.comparison.at} 后的权限对照</span>${b('remove-comparison','从复盘移除','plain minor')}</div>`:''}<h3>试换一套授权</h3><div class="table-scroll"><table><thead><tr><th>参会人</th>${S.topics.map(t=>`<th>${h(t.title)}</th>`).join('')}</tr></thead>
 <tbody>${S.board.people.map(p=>`<tr><td><b>${h(p.name)}</b><br>${stance(position(p.id).support)}</td>${S.topics.map(t=>`<td><select aria-label="${h(p.name+' '+t.title)}" data-person="${p.id}" data-topic="${t.id}">${Object.entries(power).map(([k,v])=>`<option value="${k}" ${k===p.powers[t.id]?'selected':''}>${v}</option>`).join('')}</select></td>`).join('')}</tr>`).join('')}</tbody></table></div>
 <div class="endrow">${b('close','返回','secondary')}${b('compare','保留原话，比较结果','primary','id="compare" '+(!S.turns.length?'disabled':''))}</div>
 <div id="contrast" aria-live="polite"></div>`,'wide-modal')
}
function compare(){
 const board=structuredClone(S.board);
 for(const x of dlg.querySelectorAll('[data-person]'))person(board,x.dataset.person).powers[x.dataset.topic]=x.value;
 return work('只按权限重算…',async signal=>{
  const rows=await api('compare',{board,ctx:context()},signal);
  const items=Object.entries(rows).map(([k,v])=>{
   const diff=S.board.people.flatMap(p=>{
    const before=p.powers[k],after=person(board,p.id).powers[k];
    return before===after?[]:[{id:p.id,before,after}]
   });
   return diff.length?{...v,k,diff}:null
  }).filter(Boolean);
  counterDraft=items.length?{at:S.turns.length,items}:null;
  const out=$('#contrast');out.innerHTML=`<h3>决策对照 · 保留 ${S.turns.length} 次发言</h3>${Object.entries(rows).map(([k,v])=>`<div class="logline"><div class="between"><b>${h(focus(k).title)}</b><strong>${h(v.before.label)} → ${h(v.after.label)}</strong></div><p>${h(v.after.why)}</p></div>`).join('')}<small>仅按原有意见重算，不改动原始授权，也不生成新的角色发言。</small>${counterDraft?`<div class="endrow">${b('keep-comparison',S.comparison?'更新复盘里的对照':'把对照附在复盘','primary')}</div>`:'<p class="fine">正在核对原场权限，已讨论事项的授权设置没有变化。</p>'}`;
  out.scrollIntoView({block:'nearest'})
 })
}
function keepComparison(clear=false){
 if(!clear&&!counterDraft)return;
 S.comparison=clear?null:structuredClone(counterDraft);counterDraft=null;dirty=true;
 close();if(step===3)render(false);toast(clear?'已移除对照，原会谈不变。':'权限对照已附于复盘，不影响本场决策。')
}
function timeline(){
 dialogKey='timeline';
 modal('会谈轨迹',`<div class="route-top"><b>接下来 · ${h(who(q().speaker).name)}</b><p>${h(q().reason)}</p></div>${S.turns.length?`<div class="between"><h3>已发言的事项</h3>${b('export-record',ic('dl',15)+'导出实录','plain minor')}</div>${issueGrid(S)}`:''}${historyLines(S,true,true)}`,'log-modal')
}
async function finish(){
 if(!checkVoice())return;
 if(!S.turns.length)return toast('先留下一次顾问发言再复盘。');
 if(S.report){step=3;render();return}
 if(remote()&&!S.permissions)return approveExternal(finish);
 await work('整理本场的决定、保留与核注…',async signal=>{
  const x=await api('minutes',context(),signal);remember(x.engine,'离场复盘');S.report=x;step=3;render();dirty=true
 })
}


async function save(announce=true){
 if(!S)return false;
 try{
  const state=S, saved=Date.now(), snapshot={...state,saved,stage:step,permissions:false};
  dirty=false;
  await storage('put',snapshot);
  if(S===state){
   S.saved=saved;
   if(announce)toast(S.current?'已保存在当前浏览器，包括原页和发言。':'会前草稿已存入「我的会谈」。开始会议后另存，保留这份原始沙盘。');
  }
  return true
 }catch(e){dirty=true;fail(e);return false}
}
function recordLine(x){
 const stage=x.report?'已复盘':x.current?'会谈中':x.stage===1?'沙盘草稿':'会前草稿';
 const name=x.pinned||(x.engine.provider==='demo'?'本地':x.engine.model+' · 尚未推理');
 return `<div class="logline between"><div><b>${h(x.deck.name)}</b>
 <div class="fine">${h(stage)} · ${h(timeLabel(x.saved))} · ${x.board.people.length} 席${x.current?' · '+x.turns.length+' 次发言':''} · ${h(name)}</div>
 <div class="fine">${h(x.goal.slice(0,75))}${x.goal.length>75?'…':''}</div></div><div class="actions">${b('load:'+x.id,x.current?'打开':'继续准备','secondary')}${mini('erase:'+x.id,'trash','删除记录')}</div></div>`;
}
async function library(){
 dialogKey='library';const all=await storage('getAll');
 modal('我的会谈',`<p class="fine">记录和原页只保存在本浏览器。会前草稿可多次开会，开会后保存为独立记录。重开时不会自动外发。</p>
 ${all.length?all.sort((a,b)=>b.saved-a.saved).map(recordLine).join(''):'<p class="empty">暂无已保存的记录。点击右上角「保存」可留下会前草稿或会谈。</p>'}
 <div class="endrow">${b('close','返回','secondary')}${b('new',ic('plus')+'筹备新会谈','primary')}</div>`)
}
function guardChange(fn){
 if(dirty){
  confirmDialog(S.current?'先保存本场？':'先保存会前草稿？','有内容尚未保存。保存会把原页、沙盘及当前记录留在本浏览器。','保存并继续',async()=>{if(await save(false)){close();return fn()}},
  `<div class="danger-zone">${b('abandon','不保存本次更改，直接继续','plain')}</div>`);oldDialog=fn;return
 }
 return fn()
}
async function boot(){
 const [a,d]=await Promise.all([api('status'),api('example')]);
 cap=a;S=fresh(d);tableProposal=null;step=0;dirty=false;voiceMsg='';heard='';noteDraft=null;showHelp=false;render()
}
async function action(code,el){
 const [a,x]=code.split(':'),n=Number(x);
 if(a==='abort'){inFlight?.abort();return}
 if(inFlight)return;
 if(!['mic','cancel-mic','close'].includes(a)&&!checkVoice())return;
 switch(a){
 case 'close':close();break;
 case 'home':if(step===0)return;return go(0);
 case 'new':return guardChange(()=>{close();return work('载入虚构方案…',boot)});
 case 'load':return guardChange(async()=>{const copy=await storage('get',x);if(!copy)throw Error('记录已移除。');S=copy;tableProposal=null;S.permissions=false;showHelp=false;noteDraft=null;step=S.report?3:S.current?2:S.stage===1?1:0;dirty=false;voiceMsg='';heard='';render()});
 case 'erase':confirmDialog('删除本机保存的会谈','此操作无法撤销，当前已打开的会谈仍保留在内存中。','删除',async()=>{await storage('delete',x);if(S.id===x){S.saved=0;dirty=true}return library()});break;
 case 'abandon':close();return oldDialog();
 case 'library':return library();
 case 'confirm':return endAction?.();
 case 'save':return save();
 case 'step':if(n===1&&step===0)return openSandbox();return go(n);
 case 'sample-download':{const a=document.createElement('a');a.href='/v6/example.pptx';a.download='澜序实业-财务共享一期-虚构方案.pptx';a.click();break}
 case 'sample':return upload();
 case 'upload':$('#file').click();break;
 case 'settings':cap=await api('status');settings();break;
 case 'engine':if(S.current||modelCandidate.provider===x)return;tested='';settings({...defaults,provider:x});break;
 case 'fetch-models':return fetchModels();
 case 'probe':return probe();case 'apply-engine':applyEngine();break;
 case 'topics':topicsModal();break;
 case 'topics-save':setTopics();break;
 case 'agenda':return planAction();
 case 'propose-table':return proposeTable();
 case 'review-table':return reviewTable(S.proposalBasis,false);
 case 'accept-table':return acceptTable();
 case 'agenda-list':agendaList();break;
 case 'jump':return jump(x);
 case 'pick':pick(n);break;
 case 'unpick':pick(-1);break;
 case 'page':if(innerWidth<=925&&el?.closest('.intention')){S.page=n;viewer();zoom(n)}else setPage(n);break;
 case 'zoom':zoom(n);break;
 case 'magnify':$('.bigpaper').classList.toggle('scaled');el.innerHTML=ic('search')+($('.bigpaper').classList.contains('scaled')?'适应窗口':'放大');break;
 case 'doc':docMove(n);break;
 case 'pin-note':S.page=large;viewer();noteModal();break;
 case 'note':noteModal();break;
 case 'basis':S.page=q().refs.includes(S.page)?S.page:q().refs[0];viewer();noteModal();break;
 case 'notes':notes();break;
 case 'keep-main':noteCache();noteDraft.opened=[noteDraft.p];noteModal(true);break;
 case 'rebind':noteCache();noteDraft.p=S.page;noteModal(true);break;
 case 'log-note':commitNote(false);break;
 case 'add-note':commitNote(true);break;
 case 'reuse':S.draft=[S.draft,S.notes[n].text].filter(Boolean).join('\n');S.mode='clarify';dirty=true;render(false);$('#draft').focus();break;
 case 'next-seat':case 'prev-seat':{
  const seats=$('.seats');
  seats.scrollBy({left:Math.max(100,seats.clientWidth-106)*(a==='next-seat'?1:-1),behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});break
 }
 case 'person':profile(x);break;
 case 'ask-person':{
  const lead='请教'+who(x).name+'，';
  if(step!==2||S.draft.length+lead.length>3900)return toast('留些空间给这次反问。');
  S.mode='clarify';S.draft= S.draft.startsWith(lead)?S.draft:lead+S.draft;
  dirty=true;render(false);$('#draft').focus();$('#draft').setSelectionRange(S.draft.length,S.draft.length);break
 }
 case 'timeline':timeline();break;
 case 'rights':rights();break;
 case 'compare':return compare();
 case 'keep-comparison':keepComparison();break;
 case 'remove-comparison':keepComparison(true);break;
 case 'hint':showHelp=!showHelp;$('.hint').hidden=!showHelp;el.setAttribute('aria-expanded',String(showHelp));break;
 case 'hints':S.hideHints=!S.hideHints;showHelp=false;render(false);break;
 case 'clarify':S.mode=S.mode==='clarify'?'reply':'clarify';render(false);$('#draft').focus();break;
 case 'mic':mic();break;
 case 'cancel-mic':recognizer?.cancel('已取消听写，麦克风已关闭。');break;
 case 'send':return submit();
 case 'finish':return finish();
 case 'continue':go(2);break;
 case 'export':return exportReport(S,x);
 case 'export-record':return exportTranscript(S);
 case 'again':return boot()
 }
}
document.addEventListener('click',e=>{
 if(e.target===dlg){const rect=dlg.getBoundingClientRect();if(!inFlight&&(e.clientX<rect.left||e.clientX>rect.right||e.clientY<rect.top||e.clientY>rect.bottom))close();return}
 const el=e.target.closest('[data-act]');if(el&&!el.disabled)action(el.dataset.act,el).catch(fail)
});
$('#abort').onclick=()=>inFlight?.abort();
dlg.addEventListener('cancel',e=>{if(inFlight)e.preventDefault()});
document.addEventListener('input',e=>{if(e.target.matches('.api-form input'))invalidateModel(e.target)});
document.addEventListener('change',e=>{
 const el=e.target;
 if(el.id==='file'){const f=el.files?.[0];if(f)upload(f);el.value=''}
 if(el.dataset.jump)action(el.dataset.jump+':'+el.value,el).catch(fail);
 if(el.matches('select[data-person][data-topic]')&&$('#contrast')){counterDraft=null;$('#contrast').textContent='权限已变化，请重新比较。'}
 if(el.matches('.api-form select'))invalidateModel(el)
});
document.addEventListener('keydown',e=>{
 if(!S||inFlight||recognizer?.busy||e.target.closest('input,select,textarea,[contenteditable]')||!['ArrowRight','ArrowLeft'].includes(e.key))return;
 const inc=e.key==='ArrowRight'?1:-1;
 if(dlg.open){
  if(dialogKey==='zoom')docMove(large+inc);if(dialogKey==='note')docMove(S.page+inc)
 }else if([0,2].includes(step))setPage(S.page+inc)
});
window.addEventListener('beforeunload',e=>{if(S&&dirty){e.preventDefault();e.returnValue=true}});
setupVoice();
boot().catch(e=>{root.innerHTML=`<section class="launch"><b>暂时没有打开方案</b><p>${h(e.message)}</p>${b('again','重新载入','primary')}</section>`})


function offerTable(){
 const host=document.createElement('div');host.className='advice-bar between';
 host.innerHTML=`<span id="team-tag">${S.proposalBasis?(S.proposalBasis.edited?'已手工调整 · 可复核最初建议':'已采用模型建议 · 权限仍须你确认'):'可依据原页寻找本场需要参与决策的职能'}</span>
 <div class="actions">${S.proposalBasis?b('review-table','查看原始依据','plain minor'):''}
 ${b('propose-table',ic('people',16)+'请模型建议参会人','plain minor')}</div>`;
 root.prepend(host)
}
function proposeTable(){
 const msg=validateBoard(S.board,S.topics);
 if(msg)return toast(msg);
 if(!remote()||S.current||step!==1||!authorized())return toast('此材料没有可用的外部推理授权。');
 endAction=()=>{
  if(!$('#allow-table')?.checked)return fail(Error('请先核对外发内容和使用范围。'));
  close();
  return work('正在核对各职能与方案原文的联系…',async signal=>{
    const data=await api('stakeholders',{...context(),permissions:true},signal);
    const invalid=validateBoard(data.board,S.topics);if(invalid)throw Error(invalid);
    tableProposal=data;
    remember(data.engine,'会前参会建议');chrome();reviewTable(data,true)
  })
 };
 dialogKey='confirm';
 modal('生成参会建议',`<p>${h(S.engine.model)}　·　${h(S.engine.base)}</p>
 <div class="notice">只向模型发送当前虚构材料的可见页文、会谈目标及议题。现有沙盘与个人预设不会发给模型。此次单独调用可能产生费用。</div>
 <label class="check"><input type="checkbox" id="allow-table">我确认以上信息只含获准外发的虚构内容。</label>
 <p class="fine">建议会先展示。采用前可以核对原句，当前沙盘始终由你决定是否替换。</p>
 <div class="endrow">${b('close','取消','secondary')}${b('confirm','生成建议','primary')}</div>`,'compact')
}
function reviewTable(data,accept){
 if(!data)return;
 dialogKey='team';
 const d=data.board;
 const labels={approve:'拟授批准权',consent:'拟请专业把关'};
 modal('参会人建议 · '+data.engine.actual,`<p>候选人、经验、关系与授权均为模拟假设。引文只解释该职能为何与本场有关。</p>
 <div class="notice">最高决策人　${h(person(d,d.highest)?.name||'场外或待确认')}</div>
 ${d.people.map((p,i)=>{
  const pt=data.grounds.find(a=>a.id===p.id);
  const powers=S.topics.filter(t=>labels[p.powers[t.id]]).map(t=>t.title+' · '+labels[p.powers[t.id]]);
  const page=pt.evidence.p;
  return `<article class="role-suggestion">
  <div class="personIntro">${chip(p,i)}<b>${h(p.name)}　${h(p.title)}</b> ${stance(p.support)}</div>
  <p>${h(pt.rationale)}</p>
  <details><summary>P${page}　${h(pt.evidence.quote)}</summary>${evimg(S.deck,page)}</details>
  <p class="muted">可能会问　${h(p.concerns)}</p>
  <p>${h(p.boundary)}</p>
  <div class="fine">${h(powers.join('　/　')||'只建议参与讨论，不授予批准权')}</div></article>`
 }).join('')}
 ${d.relations.map(r=>`<p class="muted">${h(person(d,r.from).name)} → ${h(person(d,r.to).name)}　${h(r.type)} · ${h(r.note)}</p>`).join('')}
 ${accept?`<div class="notice">采用后将替换当前沙盘。你仍可逐一改动，之前保存的预设不受影响。</div>`:'<p class="fine">这里保留的是最初建议，会议以沙盘最后的手动设置为准。</p>'}
 <div class="endrow">${b('close',accept?'保留当前沙盘':'关闭','secondary')}${accept?b('accept-table','采用建议并核对授权','primary'):''}</div>`)
}
function acceptTable(){
 if(!tableProposal||step!==1||dialogKey!=='team')return;
 S.board=structuredClone(tableProposal.board);
 S.proposalBasis=structuredClone(tableProposal);
 tableProposal=null;S.permissions=false;dirty=true;render();
 toast('已采用建议。请逐项核对批准权与专业把关人。')
}
