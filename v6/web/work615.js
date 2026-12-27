/* 6.15 private meeting. Only the local session host owns committed turns. */
import {esc as h,icon,modal,close,toast,levels,power,pad,download} from './ui.js';
import {table} from './table615.js';
import {sample} from './sample614.js';
import {lines,practice} from './practice615.js';

const el=id=>document.getElementById(id);
const one=(sel,container=document)=>container.querySelector(sel);
const all=(sel,container=document)=>Array.from(container.querySelectorAll(sel));
const setup=el('prepare'), meeting=el('meeting'), answer=el('answer'), dialog=el('modal');
const topics={scope:'范围与推进',system:'既有能力',staffing:'资源排期',value:'经营成效',mandate:'权责与取舍'};
const views={open:'仍待讨论',reserved:'持保留意见',ready:'接受这项建议',outside:'未表态',unassessed:'未形成意见'};
const trusts=['明显受损','仍有疑虑','尚待观察','初步建立','较为稳固'];
const relations=['协同','汇报','制衡','依赖'];
const rights={approve:'审批权',consent:'会签权',advise:'建议权',inform:'知情权'};
const SESSION_KEY='contra615.workspace.2';
let catalogue,source,board,goal,purpose,model,session='',results=[];
let page=1,spread=false,job='',busy=false,requesting=false,cancelling=false,unconfirmed=false;
let pollTimer,dictation,voiceBase='',progressVersion=0;
const latest=()=>results.at(-1);
const seat=id=>board.people.find(p=>p.id===id);
const role=id=>seat(id)?.title||'会谈记录';
const agenda=()=>el('purpose').selectedOptions[0]?.textContent;
const modelInfo=(key=model)=>remoteMode()&&key==='remote'?remoteInfo():catalogue.models.find(x=>x.id===key);
// A capability stays only in this tab's memory. No API key is read or saved here.
let routing=null,lease=null,workload=0;
const remoteMode=()=>!!catalogue?.externalInference;
function remoteInfo(){
 const m=routing?.engine;
 const ready=o=>o&&o.model&&catalogue.providers.some(p=>p.configured&&p.provider===o.provider&&p.base===o.base&&p.credential===o.credential);
 return {name:m?((m.provider==='openai'?'OpenAI':m.base.split('/')[2])+' · '+m.model):'选择模型',
   available:!!ready(m)&&Object.values(routing.seatModels).every(ready)};
}
function routes(){
 const valid=Object.fromEntries(board.people.filter(p=>Object.hasOwn(routing.seatModels,p.id)).map(p=>[p.id,routing.seatModels[p.id]]));
 return {engine:routing.engine,seatModels:valid};
}
function granted(){
 return !!lease&&lease.session===session&&lease.until>Date.now()&&lease.route===JSON.stringify(routes());
}
function reflectRelease(){
 const a=el('release');
 if(!a)return;
 a.hidden=demo||!remoteMode()||!session;
 if(a.hidden)return;
 a.disabled=busy||dictation?.busy||unconfirmed;
 a.textContent=granted()?'外发已授权':'外发关闭';
 a.classList.toggle('approved',granted());
 a.onclick=()=>permission();
}
async function revoke(){
 if(!session||!lease)return;
 await call('permission',{session,enabled:false});
 lease=null;reflectRelease();
}
function currentPlan(){
 const c=routes(),groups=new Map();
 const add=(m,name)=>{
   const label=(m.provider==='openai'?'OpenAI':m.base)+' · '+m.model;
   if(!groups.has(label))groups.set(label,[]);
   groups.get(label).push(name);
 };
 add(c.engine,'议题分析');
 board.people.forEach(p=>add(c.seatModels[p.id]||c.engine,p.title));
 return [...groups.entries()].map(([k,v])=>`<li><b>${h(k)}</b><br>${h(v.join('、'))}</li>`).join('');
}
function permission(proceed=null){
 if(busy||!session||demo||!remoteMode())return;
 const enabled=granted();
 const sid=session,targets=routes(),count=results.length?1+2*board.people.length:workload;
 modal('本场材料与模型授权',`<div class="outbound">
   <div class="well"><b>${h(title(source.title))}</b> · ${source.pages.length} 页<br>${h(goal)}</div>
   <ul>${currentPlan()}</ul>
   <p>各席会独立研读可提取的方案文字，后续使用相关原文、会议目标、角色资料、已提交发言和此前判断。原文件、图片、录音、私人标注与未发草稿不发送。</p>
   <p>${count?'下一轮预计 '+count+' 次模型请求。':''}按服务商实际用量计费，长方案和更多席位会增加费用。取消无法撤回已发请求。</p>
   <p class="note">仅本次会谈有效，最长两小时。换材料或模型需重新确认。可随时在两轮之间关闭外发。</p>
   ${enabled?'':`<label class="release-check"><input type="checkbox" id="approve-send">我有权将本场内容发送给以上模型，并确认会产生 API 费用。</label>`}
   <p role="alert" class="error" id="release-error" hidden></p>
   <div class="actions">${action('release-back','返回','link')}${action('release-models','更改模型','link')}${action('confirm-release',enabled?'关闭外发':proceed?'授权并提交本次发言':'仅授权，暂不发送','primary')}</div></div>`);
 const btn=el('confirm-release'),check=el('approve-send');
 if(check){btn.disabled=true;check.onchange=()=>btn.disabled=!check.checked}
 el('release-back').onclick=close;
 el('release-models').onclick=()=>{close();settings()};
 btn.onclick=async()=>{
   if(sid!==session||busy||check&&!check.checked)return;
   btn.disabled=true;
   try{
     if(enabled){await revoke();close();toast('已停止本场后续外发');return}
     const data=await call('permission',{session,enabled:true,confirmBilling:true,targets});
     if(!data.enabled||!data.token||session!==sid||el('confirm-release')!==btn||!dialog.open||JSON.stringify(targets)!==JSON.stringify(routes()))return;
     lease={session,token:data.token,until:Date.now()+data.seconds*1000-3000,route:JSON.stringify(targets)};
     reflectRelease();close();
     if(proceed)proceed();else toast('已授权，提交发言后才调用模型。');
   }catch(e){
     if(el('confirm-release')===btn){btn.disabled=false;problem('release-error',e.message)}
   }
 };
}
async function providerSettings(id=''){
 if(!remoteMode()||demo||requesting)return;
 const last=results.flatMap(t=>t.inference||[]).reverse().find(m=>!id?m.phase==='plan':m.seat===id);
 const config={...routes(),board};
 const current=config.seatModels[id]||config.engine;
 try{
   const {openSettings}=await import('./providers615.js');
   const info=await call('providers');
   Object.assign(catalogue,info);indicator();
   if(demo||requesting)return;
   openSettings({cap:catalogue,session:config,engine:current,seat:id,stage:session?2:0,
     last,scope:session||source.id,active:!!session,busy:busy||unconfirmed,authorized:granted,
     onScope:key=>providerSettings(key),onApply:async next=>{
       if(busy||unconfirmed)throw Error('本轮结束后再切换。');
       if(next?.provider==='demo')throw Error('正式会谈不使用本地模型。');
       if(lease)await revoke();
       routing=routes();
       if(!id)routing.engine=next;
       else if(next)routing.seatModels[id]=next;
       else delete routing.seatModels[id];
       indicator();remember();
       if(!session)prepStatus();
       toast(session?'设置已更新，下一次发言前请确认授权。':'模型已选定。进入会谈不会自动发出请求。');
     }});
 }catch(e){toast(e.message||'无法加载模型设置，请刷新后重试。')}
}


const modelName=r=>r?.modelName||modelInfo(r?.model)?.name||r?.model||'未记录';
const title=s=>String(s||'').replace(/^虚构[｜·\s]+/,'');
const option=(key,label,current,disabled=false)=>`<option value="${h(key)}"${key===current?' selected':''}${disabled?' disabled':''}>${h(label)}</option>`;
const options=(map,current)=>Object.entries(map).map(([k,t])=>option(k,t,current)).join('');
const action=(id,text,kind='',type='button')=>`<button type="${type}" id="${id}" class="${kind}">${text}</button>`;
const row=(term,value)=>`<dt>${h(term)}</dt><dd>${h(value||'未说明')}</dd>`;
const note=msg=>`<p class="note">${h(msg)}</p>`;
const jumpLink=n=>`<button type="button" class="cite" data-ref="${Number(n)}">P${Number(n)}</button>`;
const pagesOf=r=>[...new Set([...(r?.refs||[]),...(r?.basis||[]).map(x=>x.p),
    ...replies(r).flatMap(x=>x.refs||[])].filter(v=>source.pages.some(p=>p.p===v)))];
const PORTABLE=Boolean(document.body.hasAttribute('data-portable'));
const asideAnswer=el('aside-answer');
let demo=true,plan,interrupted=null,entryPending=null, sideTimer,composing=false,heard=[],notes=[],micBox=null;
let pickups={main:0,aside:0},mainSelection,lecturePage,stall=false;
const linkMode=()=>demo?'情景演示 · 虚构脚本':remoteMode()?'正式会谈 · 模型独立判断':catalogue.official?'正式会谈 · 本机推理':'本机会谈';
const rootOf=(r=latest())=>r?.lane==='aside'?results.find(z=>z.seq===r.replyTo):r;
const injected=r=>r?.reactions?.find(q=>q.kind==='interrupt'&&q.id!==r.speaker&&q.text);
const visible=r=>r?.kind==='floor'&&r.speaker&&r.text;
const replies=r=>visible(r)?(r.reactions||[]).filter(x=>x.text&&(x.kind!=='interrupt'||heard.includes(r.seq))):[];
// A director can settle their own interruption without closing the main discussion.
const wrapsMain=r=>r?.lane==='aside'?r.resume?.kind==='closed':r?.phase==='wrap';
const extra=r=>replies(r).filter(x=>x.kind!=='interrupt');
const inAside=()=>!!interrupted?.show;
const writer=()=>inAside()?asideAnswer:answer;
const laneName=lane=>({opening:'开场陈述',main:'顾问发言',aside:'回应插问'}[lane]||'顾问发言');
const openingGuide=()=>Math.min(5000,Math.round(plan.openingMinutes*210));
const lengthOf=s=>Array.from(s.replace(/\s+/gu,'')).length;
const tabMessage=()=>demo?'虚构脚本展示插问与席位变化。自由输入只记录，不进行模型判断。':
  remoteMode()?(remoteInfo().available?'上传和进会不会外发。首次提交发言前，请确认模型、材料授权及费用。':'模型凭证未就绪。可先导入方案，在右上角检查服务端连接。'):'各席在当前工作区独立研读和回应。首轮可能需要几分钟，不调用外部模型。';
// Agenda windows are illustrative. Committed meeting events alone move the bar.
// A pending or answered aside remains part of its main discussion.
function showAgenda(){
 const {totalMinutes:total,openingMinutes:opening}=plan;
 const review=Math.min(5,Math.ceil(total/12),total-opening-1);
 const divide=total-review;
 const phase=!results.length?0:wrapsMain(latest())?2:1;
 const track=el('stage'),key=[total,opening,phase].join('/');
 if(track.dataset.window===key)return;
 track.dataset.window=key;
 const steps=[['自由陈述',0,opening],['议题讨论',opening,divide],['意见回顾',divide,total]];
 track.innerHTML=steps.map(([name,start,end],index)=>{
   const range=start===end?'离场前':start+'–'+end+' 分钟';
   const state=index===phase?'aria-current="step"':index<phase?'class="past"':'';
   return `<li ${state}><span>${name}</span><small>${range}</small></li>`;
 }).join('');
}

function problem(id,msg,bad=true){
  const box=el(id);
  box.classList.toggle('error',bad);
  box.textContent=msg;
  box.hidden=!msg;
}
function status(msg='',bad=false){problem('status',msg,bad)}
function prepStatus(msg=tabMessage(),bad=false){problem('prep-status',msg,bad)}
async function call(path,data){
  const abort=new AbortController(),timeout=setTimeout(()=>abort.abort(),12000);
  try {
    const response=await fetch('/api/'+path,{
      signal:abort.signal,cache:'no-store',mode:'same-origin',redirect:'error',
      method:data?'POST':'GET',
      headers:data?{'X-Contra':'615','Content-Type':'application/json'}:{},
      body:data?JSON.stringify(data):undefined
    });
    const payload=await response.json();
    if(!response.ok) throw Object.assign(Error(typeof payload?.detail==='string'?payload.detail:'请求未通过，请核对输入后重试。'),{code:response.status});
    return payload;
  } catch(e) {
    if(e.code&&e.name==='Error')throw e;
    throw Error('会谈服务暂未响应。');
  } finally {clearTimeout(timeout)}
}
// Only the draft for the submitted lane is cleared on a matching committed turn.
// Microphone partials and private page notes never enter a model call on their own.
function remember(){
 if(!session||!plan||el('expired'))return;
 const saved=box=>dictation?.busy&&micBox===box?voiceBase:box.value;
 const data={pickups,session,board,goal,purpose,model,routing:remoteMode()?routes():undefined,case:source.id,page,spread,notes,plan,demo,interrupted,mainSelection,heard,
   lecturePage,draft:saved(answer),asideDraft:saved(asideAnswer),pending:entryPending,seq:results.length,
   results:demo?results:undefined};
 try{sessionStorage.setItem(SESSION_KEY,JSON.stringify(data))}
 catch{if(!stall){stall=true;toast('浏览器未开放会话存储，关闭或刷新前请保存记录。')}}
}
function recalled(){try{return JSON.parse(sessionStorage.getItem(SESSION_KEY))}catch{return null}}
function forget(){try{sessionStorage.removeItem(SESSION_KEY)}catch{}}
function indicator(){
 el('model-name').textContent=demo?'情景演示':remoteMode()?('模型设置 · '+remoteInfo().name+(Object.keys(routing.seatModels).length?' · 分席':'')):('本机 · '+(modelInfo()?.name||'选择模型'));
 el('model-settings').title=demo?'查看演示说明及模型设置':remoteMode()?'模型设置 · '+remoteInfo().name:'模型设置 · 本机 '+modelName({model});
 reflectRelease();
 el('model-settings').disabled=false;
 el('model-settings').classList.toggle('off',!demo&&!modelInfo()?.available);
 document.body.classList.toggle('scenario',demo);
 el('guided').setAttribute('aria-pressed',String(demo));
 el('local').setAttribute('aria-pressed',String(!demo));
}
function selectModel(id){model=id;indicator();remember()}
function settings(){
 if(demo){
  modal('情景演示',`<p class="well">演示包含一段预先编写的虚构会谈。开场后试写主稿，遇到插问可以单独回应。只有沿用示例才展示对应的态度变化。</p>
    <h3>这次没有运行模型</h3><p>你可以调整沙盘、试写发言和保存笔记。自由输入会进入演示纪要，不会得到模型判断。${PORTABLE?'导入自己的材料、使用听写和自由推理需运行源码版。':'切换会谈模式后可导入方案，选择模型并启用听写。'}</p>
    <div class="actions">${session||PORTABLE?'':action('use-local',catalogue.official?'切换到正式会谈':'切换到本机会谈','link')}${action('understood','知道了','primary')}</div>`);
  el('understood').onclick=close;if(el('use-local'))el('use-local').onclick=()=>{close();setMode(false)};
  return;
 }
 if(remoteMode())return providerSettings();
 configureModel();
}

const modelOptions=id=>catalogue.models.map(m=>option(m.id,m.name+(m.available?'':' · 暂不可用'),id,!m.available)).join('');
function configureModel(){
  const active=latest();
  modal('模型设置',`<form id="engine-form">
      <p class="well">模型仅在当前工作区运行。切换只影响下一次发言，保留当前草稿、原页、席位和会谈记录。</p>
      <label class="field" for="model">下一次使用的本地模型</label>
      <select id="model">${modelOptions(model)}</select>
      <p id="model-status" class="note" role="status" hidden></p>
      ${note('运行失败将保留草稿，不自动切换模型。')}
      ${active?`<h3>上次实际运行</h3><p>${h(modelName(active))}${elapsed(active)}</p>`:''}
      ${busy?note('本次正在处理，完成或取消后才可切换。'):''}
      <div class="actions">${action('refresh-models','检查可用性','link')}${action('save-model','应用','primary','submit')}</div>
    </form>`);
  const refreshing=el('refresh-models');
  const check=()=>{
    el('save-model').disabled=busy||refreshing.disabled||!modelInfo(el('model').value)?.available;
    el('model').disabled=busy||refreshing.disabled;
  };
  refreshing.disabled=busy;
  refreshing.onclick=async()=>{
    refreshing.disabled=true;check();
    problem('model-status','正在检查本地模型…',false);
    try{
      const found=await call('catalog');
      if(!dialog.open||el('refresh-models')!==refreshing)return;
      catalogue.models=found.models;
      el('model').innerHTML=modelOptions(el('model').value);
      selectModel(model);
      problem('model-status','已检查连接，当前配置未改变。',false);
    } catch(e){
      if(el('refresh-models')===refreshing)problem('model-status',e.message);
    } finally {
      if(el('refresh-models')===refreshing){refreshing.disabled=false;check()}
    }
  };
  el('model').onchange=check; check();
  el('engine-form').onsubmit=e=>{
    e.preventDefault();
    if(busy||!modelInfo(el('model').value)?.available)return;
    selectModel(el('model').value);close();toast('下次使用 '+modelInfo().name);
    if(!session)prepStatus();
  };
}
// Presets are editable starting points. Nothing here assigns a model vote.
const seats615=[
 ['客户负责人','对主要客户的持续经营负责。','主业务的客户承诺会受怎样的影响？','提出客户影响和保留条件，不决定投资。','客户关系与续约','value','scope',0],
 ['项目牵头人','协调各部门，把项目目标落实到首期成果。','哪些部分能先走，哪些要等外部条件明确？','提出调整建议，不代表其他部门承诺。','跨部门规划协调','scope','mandate',1],
 ['法务负责人','把意向与正式承诺分清。','哪些约定尚不具备成立条件？','只就合同条件提供意见。','合同与合作安排','mandate','scope',-1],
 ['人力负责人','平衡重点业务和新项目对核心人员的需求。','阶段安排是否挤占关键资源？','核实资源约束，不替用人部门承诺。','组织与人才规划','staffing','mandate',0],
 ['市场负责人','拓展新客并控制首期经营风险。','初期投入能否试出有效的新客来源？','提出市场选择，不确认收入。','市场拓展与合作','value','system',1],
 ['技术负责人','复用已有投入，保障整体规划协调。','现有能力和新增投入的边界。','提出复用路径并评估资源冲突。','架构与能力规划','system','staffing',-1],
 ['财务总监','区分业务机会与可承诺成果。','经营计划是否反映实际风险？','对经营口径提出专业意见。','财务管理','value','scope',0],
 ['运营负责人','确保服务连续。','新安排是否影响已有服务？','协调执行资源。','业务运营','staffing','system',0],
 ['总裁','综合经营价值与投入顺序。','今年优先保住什么？','公司内统筹，会议只收反馈。','公司经营管理','mandate','scope',0],
 ['自定义岗位','','','','','scope','value',0]
];
function choosePerson(){
 if(session||board.people.length>=8)return;
 const options=seats615.map(([t,,c],i)=>seatByTitle(t)?'':`<button type="button" class="pick-role" data-preset="${i}"><b>${h(t)}</b><span>${h(c||'自行填写职责和专业关注')}</span>${icon('right',14)}</button>`).join('');
 modal('新增席位',note('选择起点，所有职责、立场和关系均可修改。')+options);
 for(const b of all('[data-preset]',dialog))b.onclick=()=>{
   const [t,interests,concerns,boundary,background,a,c,support]=seats615[+b.dataset.preset];
   let i=1;while(seat('S'+i))i++;
   const id='S'+i,name=t==='自定义岗位'?'':t;
   const p={id,name,title:name,background,interests,concerns,boundary,support,focus:[a,c],powers:{},influence:{}};
   for(const k of Object.keys(topics)){p.powers[k]='advise';p.influence[k]=k===a?3:k===c?2:1}
   editPerson(id,p);
 };
}
function seatByTitle(t){return board.people.find(p=>p.title===t)}
function removePerson(p){
 if(session||board.people.length<=3)return;
 const chair=p.id===board.highest;
 modal('移除'+p.title,note('一并移除与本席有关的关系，其他席位的立场不变。')+
   (chair?'<label for="successor">请指定新的最高决策席</label><select id="successor">'+option('','选择席位','')+board.people.filter(q=>p.id!==q.id).map(q=>option(q.id,q.title,'')).join('')+'</select>':'')+
   '<div class="actions">'+action('keep-seat','取消','link')+action('confirm-remove','确认移除','primary')+'</div>');
 el('keep-seat').onclick=close;
 el('confirm-remove').onclick=()=>{
  if(chair){if(!el('successor').value){el('successor').focus();return}board.highest=el('successor').value}
  board.relations=board.relations.filter(e=>e.from!==p.id&&e.to!==p.id);
  board.people=board.people.filter(q=>q.id!==p.id);showBoard();close();prepStatus();
 };
}
function network(){
 const top=latest()?.topic||'value';
 const p=board.people.find(q=>q.id===board.highest);
 modal('席位与权责','<div class="well">'+(p?'公司最高决策席　'+h(p.title):'未指定最高决策席')+note('当前按「'+topics[top]+'」展示影响力。本次只听取意见。')+'</div>'+
 board.people.map(s=>`<div class="seat-memo"><button class="link" data-id="${h(s.id)}">${h(s.title)} ${icon('right',13)}</button><span>${rights[s.powers[top]]} · ${['','参考','重要','关键'][s.influence[top]]}</span>
 ${board.relations.filter(l=>l.from===s.id).map(l=>`<p>${h(s.title)}　<b>${h(l.type)} ${l.type==='协同'?'↔':'→'}</b>　${h(role(l.to))}${l.note?'　'+h(l.note):''}</p>`).join('')}</div>`).join(''),'wide');
}
function targetName(id){return id==='@advisor'?'顾问':id==='@all'?'全席':role(id)}
function address(a,fallback){return a?.link?a.link.kind+' → '+targetName(a.link.target):fallback}
function coach(guide,r,names){
 const q=inAside()?injected(r):guide;
 const present=extra(r)[0];
 const who=q?.id||q?.speaker;
 const focus=who&&(q.hint||seat(who)?.concerns);
 const item=focus?'<b>'+h(role(who))+'</b>　'+h(focus):names;
 const aside=present?'<div class="handoff"><b>'+h(role(present.id))+'</b>　'+h(present.text)+'<br>可以承接这项意见，再说明你仍保留的条件。</div>':'';
 return '<div class="coach-note">仅供顾问参考 · 不进入会谈</div>'+item+aside;
}
function signalsFor(r){
 const saved=r?.decision?.alignments;
 if(saved)return saved.signals;
 return (r?.positions||[]).filter(p=>p.assessed).map(p=>({...p,power:seat(p.id)?.powers[r.topic],chair:p.id===board.highest}));
}
function summaryLines(r){
 const parts=signalsFor(r).filter(p=>['ready','reserved','open'].includes(p.issue));
 return parts.map(p=>role(p.id)+'　'+(views[p.issue]||'尚无意见')+(p.power==='consent'?'（公司内须会签）':'')+(p.seq&&p.seq<r.seq?' · 上次意见':''));
}
function showDiscussion(r){
 const box=el('discussion'), marks=signalsFor(r);
 const current=marks.filter(z=>['ready','reserved'].includes(z.issue));
 const lead=marks.find(z=>z.id===board.highest);
 box.hidden=false;
 const groups=['reserved','ready'].map(k=>{
   const group=current.filter(z=>z.issue===k);
   if(!group.length)return '';
   return '<p class="signal-'+k+'"><b>'+(k==='ready'?'接受此项':'仍有保留')+'</b>'+group.map(z=>`<button class="link" data-id="${h(z.id)}">${h(role(z.id))}${z.seq&&z.seq<r?.seq?' (此前)':''}</button>`).join('')+'</p>';
 }).join('');
 box.innerHTML='<div class="between"><h2>'+icon('people')+'议题立场</h2><button class="link" id="see-links">权责关系</button></div>'+
 (groups||'<p class="note">暂无已确认的单项意见。</p>')+
 '<small>'+h(role(board.highest))+' · '+h(lead?views[lead.issue]:'尚无单项判断')+'　仅收反馈</small>';
 el('see-links').onclick=network;
}


function showBoard(){
 const size=board.people.length;
 el('seat-count').textContent=size+' 席';
 el('add-person').disabled=size>=8;
 el('add-person').title=size>=8?'已设 8 席，点击席位可移除':'可设 3 至 8 席';
 el('roster').classList.toggle('dense',size>4);
 el('portraits').dataset.count=size;

 el('portraits').innerHTML=table({board,positions:prior(),ask:{speaker:'',topic:'value'},past:[],animate:false});
 el('roster').innerHTML=board.people.map(p=>`<button class="entry" data-edit="${h(p.id)}" aria-label="编辑${h(p.title)}">
   <strong>${h(p.title)}</strong><span>${h(p.interests||p.concerns)}</span>${icon('note',16)}</button>`).join('');
 el('highest').innerHTML=option('','未指定',board.highest)+board.people.map(p=>option(p.id,p.title,board.highest)).join('');
}
const topicsInput=()=>({board,goal:el('goal').value,purpose:el('purpose').value,plan:readPlan()});
const readPlan=()=>({totalMinutes:+el('total').value,openingMinutes:+el('opening').value,
  constraint:el('constraint').value.trim(),outcome:el('outcome').value.trim()});
const cache={};
function setMode(next){
 if(session||requesting||next===demo)return;
 if(PORTABLE&&!next){settings();return}
 cache[demo]={...topicsInput(),item:source};
 demo=next;
 const back=cache[next];
 const item=back?.item||sample;
 prepare(item,back||{...(source.id===sample.id?topicsInput():{}),board});
}
function prepare(item,options={}){
 source=item;board=structuredClone(options.board||item.board);
 if(remoteMode())routing=routes();
 const cards=demo?[sample]:catalogue.cases;
 el('case').innerHTML=cards.map(c=>option(c.id,title(c.title),item.id)).join('');
 el('case').disabled=demo;
 el('goal').value=options.goal??item.goal;
 el('purpose').value=options.purpose||item.purpose||'planning';
 el('outcome').value=options.plan?.outcome??item.outcome??'';
 el('constraint').value=options.plan?.constraint??item.constraint??'';
 if(options.plan){el('total').value=options.plan.totalMinutes;el('opening').value=options.plan.openingMinutes}
 el('deck-count').textContent=(source.views?'原页':'原文')+' · '+item.pages.length+' 页';
 el('preview').innerHTML=source.views?facsimile(source.pages[0]):icon('doc',28);
 el('rescue').replaceChildren();
 showBoard();indicator();prepStatus();
 el('remove-file').hidden=demo||!item.uploaded;
 el('import-file').hidden=demo||!!item.uploaded;
 el('import-file').innerHTML=icon('upload')+(catalogue.official?'导入方案':'导入');
 el('fiction').textContent=item.uploaded?'自行导入':'虚构材料';
 el('import-info').classList.remove('error');
 el('import-info').textContent=demo?(PORTABLE?'下载版内置四页方案。导入文件和自由推理请使用本机版。':'演示使用固定材料。请切换模式后导入 PPTX 或 PDF。'):item.uploaded?(item.excerpt?'各席分段研读可提取原句，再按议题检索。长材料耗时较多。':'已在当前工作区生成原页，移除时同时清除关联会谈。'):'PPTX 或带文字的 PDF · 最多 100 页、25 MiB';
 document.body.classList.remove('live','has-aside');
 setup.hidden=false;meeting.hidden=true;el('history').hidden=true;el('end').hidden=true;
}

const related=r=>[...new Set((r?.decision?.anchors||[]).map(a=>a.p))];
const facsimile=p=>`<img alt="第 ${p.p} 页 · ${h(p.title)}" loading="lazy" src="${h(source.views[p.p-1])}">`;
function preview(){
  modal(title(source.title),source.pages.map(p=>`<div class="logline"><div class="meta">原文 P${p.p}</div>
    ${source.views?facsimile(p)+'<details><summary>可引用文字</summary><p>'+h(p.text||'本页不可选取文字')+'</p></details>':'<p>'+h(p.text)+'</p>'}</div>`).join(''),source.views?'full-page':'wide');
}
function choices(item){
  el('case').innerHTML=catalogue.cases.map(c=>option(c.id,title(c.title),item.id)).join('');
  const prior=topicsInput();
  for(const key of ['constraint','outcome'])if(prior.plan[key]===(source[key]||''))prior.plan[key]=item[key]||'';
  if(prior.goal===source.goal)prior.goal=item.goal;
  if(JSON.stringify(board)===JSON.stringify(source.board))prior.board=item.board;
  prepare(item,prior);
}
async function upload(file){
  if(requesting||session)return;
  const btn=el('model-settings');
  requesting=true;setup.inert=true;btn.disabled=true;
  problem('import-info','正在当前工作区生成原页并核对可见文字…',false);
  const ctrl=new AbortController(),timeout=setTimeout(()=>ctrl.abort(),120000);
  try{
    if(!file){
      const loaded=await fetch('/api/sample',{signal:ctrl.signal,mode:'same-origin',redirect:'error',cache:'no-store'});
      if(!loaded.ok)throw Error('未能读取内置样例。');
      file=new File([await loaded.blob()],'巡展规划.pdf');
    }
    if(!/\.(pdf|pptx)$/i.test(file.name)||file.size>25*1024*1024||!file.size)
      throw Error('请使用 25 MiB 以内的非空 PPTX 或 PDF。');
    const response=await fetch('/api/import',{
      method:'POST',signal:ctrl.signal,mode:'same-origin',redirect:'error',cache:'no-store',
      headers:{'Content-Type':'application/octet-stream','X-Contra':'615','X-Filename':encodeURIComponent(file.name)},
      body:file
    });
    const item=await response.json();
    if(!response.ok)throw Error(item.detail||'原页转换失败。');
    catalogue.cases.push(item);choices(item);
    prepStatus('已导入 '+item.pages.length+' 页。请确认本次希望讨论的取舍。');
  }catch(e){
    problem('import-info',e.name==='AbortError'?'原页生成超时。请缩小文件重试。':(e.message||'导入失败，保留原方案。'));
  }finally{clearTimeout(timeout);requesting=false;setup.inert=false;btn.disabled=false}
}
function removeFile(){
  if(session||requesting||!source.uploaded)return;
  modal('移除这份材料',note('同时清除当前工作区与这份材料关联的会谈。已下载的文件不受影响。')+
    '<div class="actions">'+action('stay','取消','link')+action('erase','确认移除','primary')+'</div>');
  el('stay').onclick=close;
  el('erase').onclick=async()=>{
    el('erase').disabled=true;
    try{await call('discard',{case:source.id})}
    catch(e){if(![404,410].includes(e.code)){close();problem('import-info',e.message);return}}
    catalogue.cases=catalogue.cases.filter(m=>m.id!==source.id);
    close();choices(sample);prepStatus('已移除。');
  };
}

function editPerson(id,adding=null){
  const p=adding||seat(id),others=board.people.filter(v=>v.id!==id);
  const links=others.map(person=>{
    const l=board.relations.find(v=>v.from===id&&v.to===person.id)||(adding&&person.id===board.highest?{type:'汇报'}:null);
    return `<div class="person-link"><label for="rel-${person.id}">对${h(person.title)}</label>
      <select id="rel-${person.id}">${option('','未设定',l?.type||'')}${relations.map(k=>option(k,k,l?.type)).join('')}</select>
      <input id="detail-${person.id}" maxlength="100" aria-label="与${h(person.title)}的关联说明" placeholder="关系说明（可选）" value="${h(l?.note||'')}"></div>`;
  }).join('');
  const text=(key,label,required=false)=>`<div>
    <label for="${key}">${label}</label>
    <textarea id="${key}" rows="2" maxlength="150" ${required?'required':''}>${h(p[key])}</textarea></div>`;
  const matrix=Object.entries(topics).map(([key,label])=>`<label><input type="checkbox" name="focus" value="${key}"${p.focus.includes(key)?' checked':''}>${label}</label>
    <select id="power-${key}" aria-label="${label}的公司权限">${options(rights,p.powers[key])}</select>
    <select id="influence-${key}" aria-label="${label}的影响力">${options({1:'参考',2:'重要',3:'关键'},String(p.influence[key]))}</select>`).join('');
  modal(adding?'新增席位':'席位设置',`<form id="person-form">
      <div class="twocol">
        <div><label for="title">岗位称谓</label><input id="title" maxlength="30" value="${h(p.title)}" required></div>
        <div><label for="support">对整体方案的初始态度</label><select id="support">${levels.map((v,i)=>option(i-2,v,p.support)).join('')}</select></div>
        ${text('interests','经营目标与职责') }${text('concerns','重点顾虑',true)}
        ${text('boundary','职责边界') }${text('background','专业背景（可选）')}
      </div>
      <details class="edit-links"><summary>与其他席位的关系 <span>本席向谁汇报、与谁协同</span></summary>${links}</details>
      <h3>议题权责</h3>
      ${note('勾选主责议题。公司内的权限不改变本次会议只收反馈的定位。')}
      <div class="role-fields"><span class="note">主责</span><span class="note">公司内权限</span><span class="note">议题影响力</span>${matrix}</div>
      <div class="actions">${!adding&&board.people.length>3?action('remove-person','移除席位','remove'):''}<span class="warn" id="person-error" role="alert"></span>${action('save-seat','保存席位','primary','submit')}</div>
    </form>`,'wide');
  function update(v){
    const sel=el('rel-'+v.id);
    el('detail-'+v.id).disabled=!sel.value;
  }
  others.forEach(v=>{update(v);el('rel-'+v.id).onchange=()=>update(v)});
  if(el('remove-person'))el('remove-person').onclick=()=>removePerson(p);
  el('person-form').onsubmit=e=>{
    e.preventDefault();
    const read=k=>el(k).value.trim();
    const focus=all('[name="focus"]:checked',dialog).map(c=>c.value);
    const err=message=>el('person-error').textContent=message;
    if(!read('title')||!read('concerns'))return err('请填写岗位和重点顾虑。');
    if(others.some(q=>q.title===read('title')))return err('请为每席使用不同的岗位称谓。');
    if(!focus.length)return err('请勾选主责议题。');
    if(adding){
      if(board.people.length>=8||seat(id))return err('席位已变化，请重新选择。');
      board.people.push(p);
    }
    p.title=p.name=read('title');p.support=+read('support');
    p.focus=focus;
    for(const k of ['interests','boundary','background','concerns'])p[k]=read(k);
    for(const key of Object.keys(topics)){
      p.powers[key]=read('power-'+key);p.influence[key]=+read('influence-'+key);
    }
    board.relations=board.relations.filter(link=>link.from!==id);
    for(const q of others){
      const type=read('rel-'+q.id);
      if(type) board.relations.push({from:id,to:q.id,type,note:read('detail-'+q.id)});
    }
    showBoard();close();prepStatus();
  };
}
async function start(){
 if(requesting)return;
 goal=el('goal').value.trim();purpose=el('purpose').value;plan=readPlan();
 function bad(field,message){prepStatus(message,true);el(field).focus()}
 if(!board.highest)return bad('highest','请选择公司最高决策席。');
 if(!goal)return bad('goal','请写下这次需要判断的管理取舍。');
 if(!Number.isInteger(plan.totalMinutes)||plan.totalMinutes<5||plan.totalMinutes>480)return bad('total','会议时长可填 5 到 480 的整数分钟。');
 if(!Number.isInteger(plan.openingMinutes)||plan.openingMinutes<1||plan.openingMinutes>60||plan.openingMinutes>=plan.totalMinutes)
   return bad('opening','开场请填 1 到 60 的整数分钟，并为讨论留出时间。');
 if(!demo&&!remoteMode()&&!modelInfo()?.available){prepStatus('所选模型不可用，可在顶部查看可用模型，或手动选择情景演示。',true);return}
 requesting=true;setup.inert=true;el('model-settings').disabled=true;
 try{
   const data=demo?{session:'practice-'+Date.now()}:await call('open',{case:source.id,board,goal,purpose,model,...plan});
   if(!data.session)throw Error('会谈未能建立。');
   session=data.session;workload=data.workload||0;lease=null;page=1;spread=false;results=[];answer.value=asideAnswer.value='';
   pickups={main:0,aside:0};notes=[];interrupted=null;heard=[];entryPending=null;mainSelection=null;lecturePage=0;
   clearTimeout(sideTimer);
   enter();remember();window.scrollTo(0,0);
 }catch(e){prepStatus(e.message,true)}
 finally{requesting=false;setup.inert=false;el('model-settings').disabled=false}
}
function refsFor(){
 const r=latest();
 return [...new Set([...(inAside()?injected(r)?.refs||[]:[]),...pagesOf(r),...(r?.lane==='aside'?pagesOf(rootOf()):[])])];
}
function excerpt(p){
 return [...(latest()?.basis||[]),...replies(latest()).flatMap(q=>q.basis||[])].filter(v=>v.p===p.p&&v.quote&&p.text.includes(v.quote)).map(v=>v.quote);
}
function reviewPage(n=page){
 jump(n);
 const p=source.pages[n-1], accepted=excerpt(p);
 const text=p.text.split('\n').filter(s=>s.trim());
 const list=text.map((q,i)=>{
   const saved=notes.some(m=>m.page===n&&m.quote===q);
   const supported=accepted.some(line=>q.includes(line)||line.includes(q));
   return `<div class="quote-line${supported?' sourced':''}"><p>${h(q)}</p><div>
     <button type="button" data-take="${i}" class="link" ${busy||dictation?.busy?'disabled':''}>引用</button>
     <button type="button" data-pin="${i}" aria-pressed="${saved}" class="link">${icon('pin',14)}${saved?'已标注':'标注'}</button>
     </div></div>`
 }).join('');
 modal('P'+p.p+'　'+p.title,
   `<div class="page-switch">
     <button type="button" id="turn-left" ${n<=1?'disabled':''}>${icon('prev')}上一页</button>
     <span>${n} / ${source.pages.length}</span>
     <button type="button" id="turn-right" ${n===source.pages.length?'disabled':''}>下一页${icon('next')}</button>
     ${source.views?action('zoom-page',icon('expand')+'原图','link'):''}</div>
   ${source.views?'<div id="zoom-area">'+facsimile(p)+'</div>':''}
   <div class="page-legend"><b>原页文字</b><span>标注仅供自己查看，引用会写入${inAside()?'插问回复':'当前草稿'}。</span></div>
   <div id="quote-lines">${list||note('本页没有可提取的可见文字。')}</div>`,'full-page');
 el('turn-left').onclick=()=>reviewPage(n-1);
 el('turn-right').onclick=()=>reviewPage(n+1);
 if(el('zoom-page'))el('zoom-page').onclick=()=>{const large=el('zoom-area').classList.toggle('large');el('zoom-page').innerHTML=icon('expand')+(large?'适应窗口':'原图')};
 el('quote-lines').onclick=e=>{
    const b=e.target.closest('button');if(!b)return;
    if(b.dataset.pin!=null){
      const quote=text[+b.dataset.pin];
      const at=notes.findIndex(q=>q.page===n&&q.quote===quote);
      if(at<0)notes.push({page:n,quote});else notes.splice(at,1);
      b.setAttribute('aria-pressed',at<0);b.innerHTML=icon('pin',14)+(at<0?'已标注':'标注');pages();remember();
    }else if(b.dataset.take!=null)insertQuote(n,text[+b.dataset.take]);
 };
}
function insertQuote(n,q){
 if(busy||dictation?.busy||unconfirmed||!source.pages[n-1]?.text.includes(q))return;
 const box=writer(),v=`（P${n}）“${q}”`;
 if(box.value.length+v.length>box.maxLength){toast('这段引文超过草稿上限。');return}
 if(dialog.open)close();
 const focus=box.selectionEnd;box.setRangeText(v,focus,focus,'end');
 box.focus();box.dispatchEvent(new Event('input'));
}
function pages(){
 const n=source.pages.length, refs=refsFor();
 const offset=Math.max(0,Math.min(page-2,n-3));
 const set=spread?source.pages.slice(offset,offset+3):[source.pages[page-1]];
 const stack=el('sheets');stack.classList.toggle('spread',spread);
 stack.innerHTML=set.map(p=>`<button type="button" class="page-art" data-page="${p.p}" ${p.p===page?'aria-current="page"':''} aria-label="放大第${p.p}页">
    ${source.views?facsimile(p):'<p>'+highlight(p)+'</p>'}
    <span>P${pad(p.p)}${notes.some(x=>x.page===p.p)?' · 已标注':''}</span></button>`).join('');
 for(const img of all('img',stack))img.onerror=()=>{img.replaceWith(document.createTextNode('原页不可用，请重新导入。'))};
 el('original').textContent=source.views?'方案原页':'方案原文';
 el('jump').value=page;el('prev').disabled=page<=1;el('next').disabled=page>=n;
 el('spread').disabled=n<2;el('spread').setAttribute('aria-pressed',String(spread));
 el('spread').innerHTML=icon(spread?'slide':'pages',15)+(spread?'单页':'三页连读');
 el('input-page').textContent='参照 P'+page;el('pocket').textContent='原页 P'+page;
 el('refs').innerHTML=refs.length?'发言依据　'+refs.map(jumpLink).join(''):
     related(latest()).length?'待核原页　'+related(latest()).slice(0,4).map(jumpLink).join(''):
     '点开原页，选择原句标注或引用';
 const marks=notes.map((v,i)=>`<div class="pin-row">${jumpLink(v.page)}<button data-ins="${i}" title="引用到发言稿" ${busy||dictation?.busy?'disabled':''}>${h(v.quote)}</button><button data-unpin="${i}" aria-label="取消标注">${icon('close',15)}</button></div>`);
 el('marked').innerHTML=marks.join('');el('marked').hidden=!marks.length;
 if(spread){const chosen=one('[aria-current]',stack);if(chosen)stack.scrollTop=Math.max(0,chosen.offsetTop-16)}
}

function highlight(p){
  const quotes=[...(latest()?.basis||[]),...replies(latest()).flatMap(q=>q.basis||[])].filter(v=>v.p===p.p&&v.quote).map(v=>v.quote);
  let start=0,html='';
  while(start<p.text.length) {
    const match=quotes.map(q=>({q,at:p.text.indexOf(q,start)}))
      .filter(x=>x.at>=0).sort((a,b)=>a.at-b.at||b.q.length-a.q.length)[0];
    if(!match)break;
    html+=h(p.text.slice(start,match.at))+'<mark>'+h(match.q)+'</mark>';
    start=match.at+match.q.length;
  }
  return html+h(p.text.slice(start));
}
function jump(n){
  if(!source.pages.some(p=>p.p===n))return;
  page=n;pages();remember();
}
function elapsed(r){
  return Number.isFinite(r?.seconds)?' · '+Number(r.seconds.toFixed(1))+' 秒':'';
}
function prior(){
  return board.people.map(p=>({id:p.id,support:p.support,trust:0,issue:'unassessed'}));
}
function meetingPositions(){
  const r=latest(),past=results.at(-2)?.positions||prior();
  const positions=board.people.map(p=>r?.positions?.find(z=>z.id===p.id)||prior().find(z=>z.id===p.id));
  return {positions,past};
}
function describe(id){
  const p=seat(id),r=latest(),{positions,past}=meetingPositions();
  const active=positions.find(z=>z.id===id),before=past.find(z=>z.id===id);
  const movement=(k,labels)=>[...new Set([before?.[k],active[k]])].filter(Number.isInteger).map(v=>labels[v+2]).join(' → ');
  const topic=r?.topic||'value';
  const links=board.relations.filter(q=>q.from===id||q.to===id).map(q=>
    role(q.from)+' → '+role(q.to)+' · '+q.type+(q.note?'　'+q.note:''));
  const utterances=results.flatMap(t=>[
       ...(visible(t)&&t.speaker===id?[{text:t.text,seq:t.seq,refs:t.refs,kind:'主发言'}]:[]),
       ...replies(t).filter(u=>u.id===id).map(u=>({...u,seq:t.seq,kind:extraLabel(u)}))]);
  const last=utterances.at(-1);
  const latestView=last?`<div class="spoken-note"><div class="between"><b>${r?.seq===last.seq?'本轮':'此前'}${h(last.kind)}</b><span>${(last.refs||[]).map(jumpLink).join(' ')}</span></div><p>${h(last.text)}</p></div>`:'';
  modal(role(id),`<div class="point-of-view">
      <div class="meta"><b>${active.assessed&&active.reason?'当前判断':'会前关注'}</b>${h(topics[topic])}</div>
      <p>${h(active.assessed&&active.reason?active.reason:p.concerns)}</p>
    </div>
    ${active.influencedBy?'<h3>本席参考的席间意见</h3>'+note(active.influencedBy.role+'　'+active.influencedBy.text):''}
    ${latestView}
    <h3>本席立场</h3><dl>
      ${row('全案态度',movement('support',levels))}
      ${row('对顾问信任',movement('trust',trusts))}
      ${r?row('单项判断',active.assessed?(views[active.issue]||'待核实'):'本轮无可核实的新判断'):''}
      ${r&&active.reason&&!active.assessed?row('此前依据',active.reason):''}
      ${r&&active.answerQuote?row('对应发言',active.answerQuote):''}
      ${r&&active.trustReason?row('信任依据',active.trustReason):''}
    </dl>
    ${note(demo?'情景演示中的立场变化来自预设脚本。':'信任、全案态度与单项意见分别记录。')}
    <h3>本席职责</h3>
    <dl>
      ${row('经营目标',p.interests)}
      ${active.assessed&&active.reason?row('会前关注',p.concerns):''}
      ${row('职责边界',p.boundary)}
      ${p.background?row('专业背景',p.background):''}
      ${row('主责议题',p.focus.map(k=>topics[k]).join('、'))}
      ${row('当前影响力',topics[topic]+' · '+['','参考','重要','关键'][p.influence[topic]])}
      ${links.length?row('席位关系',links.join('\n')):''}
      ${row('公司内权限',(topics[topic]||'')+' · '+(rights[p.powers[topic]]||'待确认')+(board.highest===id?' · 公司最高决策席':''))}
    </dl>
    ${note('本次汇报仅收反馈，公司权限不构成本次会议授权。')}`);
}

const noSpeech=r=>r?.demo&&!r.example?'自由记录 · 未执行模型判断':r.advisorClosing?'顾问建议结束反馈，未形成新意见。':r.kind==='listen'?'本次听取说明，未新增发言。':'暂无可确认意见';
function tableView(change=false){
 const r=latest(),{positions,past}=meetingPositions();
 const who=!busy&&visible(r)?r.speaker:'',next=inAside()&&!busy?interrupted.id:'';
 el('room').dataset.count=board.people.length;
 el('room').innerHTML=table({board,positions,past,ask:{speaker:who,topic:r?.topic||'value',target:(next?injected(r)?.link:r?.link)?.target,extra:extra(r)[0]?.id,kind:extra(r)[0]?.link?.kind},interrupt:next,animate:!!r&&change});
 const mark=all('#room [data-id]').find(b=>b.dataset.id===who);
 const area=el('room').getBoundingClientRect(),rect=mark?.getBoundingClientRect();
 el('record').style.setProperty('--speaker-x',rect&&area.width?((rect.x-area.x+rect.width/2)/area.width*100)+'%':'50%');
}
function showMovements(r){
 const changes=el('movements'),{positions,past}=meetingPositions();
 const rows=positions.map(z=>{
   const before=past.find(p=>p.id===z.id);
   if(!before||!z.assessed||!z.reason)return '';
   const metrics=[];
   if(z.support!==before.support)metrics.push('方案　'+levels[before.support+2]+' → '+levels[z.support+2]);
   if(z.trust!==before.trust&&z.trustReason)metrics.push('信任　'+trusts[before.trust+2]+' → '+trusts[z.trust+2]);
   if(!metrics.length)return '';
   return `<button class="stance-link" type="button" data-id="${h(z.id)}"><span>${h(role(z.id))}${icon('right',14)}</span>${metrics.map(x=>'<small>'+h(x)+'</small>').join('')}</button>`;
 }).filter(Boolean);
 changes.hidden=!rows.length;
 changes.innerHTML=rows.length?`<h2>本轮变化<span>${demo?'示例':'查看依据'}</span></h2>${rows.join('')}`:'';
}
function drawPickup(r){
 const lane=inAside()?'aside':'main', seq=pickups[lane];
 const q=seq&&extra(results[seq-1])[0];
 for(const l of ['aside','main']){
   const label=el(l+'-pickup');
   label.hidden=!(q&&lane===l);
   if(q&&lane===l){
     label.textContent='承接 '+role(q.id)+'　「'+q.text.slice(0,13)+(q.text.length>13?'…':'')+'」　×';
     label.title=q.text+'（点此取消承接）';
     label.onclick=()=>{pickups[lane]=0;drawPickup(r);remember()};
   }
 }
 const btn=el('pickup');
 if(btn){
   btn.disabled=busy||unconfirmed;
   btn.textContent=r.seq===seq?'取消承接':'承接这句';
   btn.onclick=()=>{
     if(dictation?.busy||busy||unconfirmed)return;
     pickups[lane]=r.seq===pickups[lane]?0:r.seq;
     drawPickup(r);remember();writer().focus({preventScroll:true});
   };
 }
}
function floor(change=false){
 const r=latest(),base=rootOf(),after=r?.lane==='aside';
 tableView(change);
 el('decision').hidden=!r?.decision;
 el('decision').innerHTML=icon('branch')+'当前取舍'+icon('right',14);
 el('decision-box').hidden=!r?.decision;
 showMovements(r);showDiscussion(r);
 el('meeting').classList.toggle('resume-main',!!after);
 const box=el('record');box.classList.toggle('spoken',!!visible(r));
 const detailButton='<button class="link" id="why">'+(visible(r)?'发言依据':'查看原因')+'</button>';
 const names=board.people.map(p=>`<div><b>${h(p.title)}</b>　${h(p.concerns)}</div>`).join('');
 if(!r){
   box.innerHTML=`<div class="meta"><b>请开始汇报</b><span>陈述完毕后，点击「结束开场」</span></div><p>${h(goal)}</p>`;
 }else{
   const intro=visible(r)?`<b>${h(role(r.speaker))}</b><span>${inAside()?'主问题':r.phase==='wrap'?'本席收束':h(address(r,'发言'))}</span>`:`<b>${h(noSpeech(r))}</b>`;
   let carry='';
   if(after){
     const next=r.resume?.kind||'continue';
     const label={closed:'本席已收束',reframe:'主议题已更新',continue:'回到主议题'}[next];
     const message=next==='continue'?base?.text:r.resume?.text;
     const last=base&&base.text&&r.text!==base.text;
     const retained=next==='continue'&&last;
     const priorLink=!retained&&last?`<button type="button" id="before-aside" class="link">插问前的讨论${icon('history',14)}</button>`:'';
     carry=`<div class="carry"><strong>${label}</strong>${message&&message!==r.text?h(message):next==='closed'?'原稿保留，可补充或离场。':'主稿已保留。'}${priorLink}</div>`;
   }
   box.innerHTML=`<div class="meta">${intro}${r.demo?'':'<span class="runtime">'+h(modelName(r))+elapsed(r)+'</span>'}${detailButton}</div>
    ${visible(r)?'<p>'+h(r.text)+'</p>':r.demo?'<p>本段已记入纪要。使用正式会谈，可以让各席根据你的发言独立判断。</p>':r.kind==='listen'?'':'<p>保留发言记录，未推定席位同意。</p>'}
    ${extra(r).map(q=>`<div class="extra"><b>${h(role(q.id))} · ${h(address(q,'补充'))}</b>${h(q.text)}<span class="extra-src">${(q.refs||[]).map(jumpLink).join(' ')}<button id="pickup" class="link" type="button">承接这句</button></span></div>`).join('')}${carry}`;
   const trace=el('before-aside');
   if(trace)trace.onclick=()=>{
     const query=replies(base).find(q=>q.kind==='interrupt');
     const lead=(name,text,pages)=>`<div class="thread-turn"><div class="between"><b>${h(name)}</b><span>${(pages||[]).map(jumpLink).join(' ')}</span></div><p>${h(text)}</p></div>`;
     modal('插问前后的讨论',lead(role(base.speaker)+' · 原发言',base.text,base.refs)+
       extra(base).map(m=>lead(role(m.id)+' · '+address(m,'补充'),m.text,m.refs)).join('')+
       (query?lead(role(query.id)+' · 插问',query.text,query.refs):'')+lead('顾问 · 回应插问',r.answer,[r.page])+
       (visible(r)?lead(role(r.speaker)+' · 接续',r.text,r.refs):'')+
       note(demo?'本段为情景演示。未提交的主稿不属于会议发言。':'仅展示席间已公开的内容。'));
   };
   el('why').onclick=()=>modal(visible(r)?'发言依据':'本轮记录',`<p class="well">${h(r.reason||'暂无可确认的新意见。')}</p>${basis(r)}${note(r.demo?'演示角色与发言为预设，不代表模型推理。':'各席独立推演，仅作为规划意见，不构成批准。')}`);
 }
 const guide=after&&r.resume?.kind==='continue'?base:r;
 el('direction').innerHTML=coach(guide,r,names);
 el('writer').textContent=!r?'自由陈述':inAside()?'主回答 · 原稿保留':after&&r.resume?.kind!=='closed'?'继续主回答':r.phase==='wrap'?'补充说明':'你的回应';
 answer.maxLength=r?1000:5000;answer.rows=r?2:3;
 answer.placeholder=!r?'介绍你的建议、依据和希望各位判断的取舍…':after?'接着刚才的思路，补充或调整建议…':'说明建议、澄清前提，或反问一位领导…';
 el('send').innerHTML=(!r?'结束开场':wrapsMain(r)?'补充发言':'发言')+icon('arrow');
 el('notice').textContent=demo?(!r?'演示发言与态度来自虚构脚本。点「填入示例」即可体验开场，自由输入只做记录。':
      !r.example?'已记下自由发言。离场后可重新开始示例会谈。':inAside()?'情景演示 · 这次只提交下方插问回复。填入示例可查看席位变化，主稿仍会保留。':r.lane==='opening'?'写一段主稿后稍作停顿，留意另一席的意见。示例以外的输入只做记录。':'情景演示 · 发言来自虚构脚本。自由输入只做记录。'):remoteMode()?'仅发出已授权的会谈内容，未发草稿与私人标注留在当前标签页。':'本机模拟 · 仅已提交的发言参与判断。未发送的草稿与标注只在当前标签页保存。';
 if(inAside()){
   const q=injected(r);
   el('aside-by').textContent=role(interrupted.id)+' · 插问'+(q.link?.target?' → '+targetName(q.link.target):'');
   el('aside-text').textContent=q.text;
   el('aside-refs').innerHTML=(q.refs||[]).map(jumpLink).join('');
 }
 drawPickup(r);
 el('interjection').hidden=!inAside();
 document.body.classList.toggle('has-aside',inAside());
 showAgenda();
}

function basis(r){
  const supported=[...(r?.basis||[]),...replies(r).flatMap(q=>q.basis||[])].filter(b=>b.quote&&source.pages.find(p=>p.p===b.p)?.text.includes(b.quote));
  if(!supported.length)return note('暂无可逐字定位的原文引句。');
  return '<h3>材料依据</h3>'+supported.map(b=>`<p>${jumpLink(b.p)}　${h(b.quote)}</p>`).join('');
}
function decision(r){
  const d=r?.decision;
  if(!d)return '';
  const pending=d.status==='更新对象待核';
  const anchors=(d.anchors||[]).filter(x=>x.quote&&source.pages[x.p-1]?.text.includes(x.quote));
  const group=new Map();
  for(const a of anchors)group.set(a.p,[...(group.get(a.p)||[]),a.quote]);
  const sources=[...group].map(([p,quotes])=>'<div class="source-line">'+jumpLink(p)+'<p>'+quotes.map(h).join('<br>')+'</p></div>').join('');
  return `<h3>正在讨论的取舍 · ${h(d.track)}</h3>
    <p class="well">${h(d.current)}</p>
    <dl>
      ${d.previousChoice?row('上一轮原话',d.previousChoice):''}
      ${row('变动识别',pending?'所指未核清，未取消原建议':[d.change,d.status].join(' · '))}
      ${d.delta&&d.delta!==d.current?row('变化原句',d.delta):''}
      ${d.possibleChange?row('待核旧片段',d.possibleChange):''}
      ${d.requestedClose?row('会谈意图','顾问希望结束反馈，未推定共识'):''}
      ${d.acknowledged?row('本轮失效',d.acknowledged):''}
      ${d.continuing?.length?row('相关条件待核',d.continuing.join(' / ')):''}
    </dl>
    ${note(r.demo?'演示方案 · 本次仅收反馈，未推定批准。':'变动与沿用条件由所选模型识别。仅收反馈，不表示公司授权。')}
    ${basis(r)}
    ${anchors.length?'<h3>取舍相关页 · 待核</h3>'+sources+note('检索到的原句仅供查阅，不能据此认定领导发言成立。'):''}`;
}

function enter(){
  document.body.classList.add('live');
  setup.hidden=true;meeting.hidden=false;el('history').hidden=false;el('end').hidden=false;
  el('subject').textContent=title(source.title);el('subject').title=title(source.title);
  el('mandate').textContent=agenda()+' · 只收反馈';
  el('jump').innerHTML=source.pages.map(p=>option(p.p,'P'+p.p,page)).join('');
  el('count').textContent='/ '+source.pages.length;
  el('direction').hidden=true;el('hint').setAttribute('aria-expanded','false');
  el("key-goal").textContent=goal;status();floor();pages();controls();
}
function objective(){
 modal('审议目标',`<div class="meta">${h(agenda())} · 计划 ${plan.totalMinutes} 分钟，含自由陈述 ${plan.openingMinutes} 分钟</div><p class="well">${h(goal)}</p>
   <h3>前提与边界</h3><p>${h(plan.constraint||'未填写')}</p>
   <h3>希望带走的意见</h3><p>${h(plan.outcome||'未填写')}</p>
   ${results.length?'<h3>顾问开场原话</h3><p>'+h(results[0].answer)+'</p>':''}
   ${note('本次只收反馈，不授权审批。'+tabMessage())}`);
}
function extraLabel(q){return q.kind==='interrupt'?'插问'+(q.link?' → '+targetName(q.link.target):''):address(q,'补充')}
function turnTitle(r){
 const picked=r.pickup&&results.find(v=>v.seq===r.pickup);
 return laneName(r.lane)+(r.lane==='aside'?' · '+role(r.asideSeat):'')+(picked?' · 承接'+role(extra(picked)[0]?.id)+'「'+extra(picked)[0].text.slice(0,12)+(extra(picked)[0].text.length>12?'…':'')+'」':'');
}
function callLines(r){
 const steps={read:'会前研读',plan:'议题分析',seat:'独立意见',check:'证据核验'};
 return (r.inference||[]).map(c=>{
   const usage=c.tokens&&Number.isFinite(c.tokens.input)&&Number.isFinite(c.tokens.output)?
      ' · 输入 '+c.tokens.input+' / 输出 '+c.tokens.output+' tokens':'';
   return [c.seat?role(c.seat):'会议默认',steps[c.phase],c.provider==='openai'?'OpenAI':c.base,c.actual].join(' · ')+usage;
 });
}
function exportMinutes(){
 const lines=['CONTRA 中国好客户 · 6.15　会谈纪要',title(source.title),linkMode()+(source.uploaded?' · 导入方案':' · 虚构材料')+' · 不作批准',
   '会议定位　'+agenda(),'计划会期 '+plan.totalMinutes+' 分钟 · 自由陈述 '+plan.openingMinutes+' 分钟',
   '审议目标　'+goal,'前提边界　'+(plan.constraint||'未填写'),'期望意见　'+(plan.outcome||'未填写'),'',
   '参会席位',...board.people.map(p=>p.title+' · 初始'+levels[p.support+2]+' · '+p.interests)];
 if(demo)lines.push('演示发言和示例态度来自虚构脚本。自由输入只做记录，未经模型判断。');
 for(const r of results){
   lines.push('',turnTitle(r)+' · P'+r.page+'　'+r.answer,
     visible(r)?role(r.speaker)+(r.link?' · '+address(r,'发言'):'')+'　'+r.text:noSpeech(r),
     ...replies(r).map(q=>role(q.id)+' · '+extraLabel(q)+'　'+q.text),
     ...(r.resume?['主议题　'+({continue:'回到原问题',closed:'本席已收束',reframe:'已调整'}[r.resume.kind])+' '+(r.resume.text!==r.text?r.resume.text:'')]:[]),
     ...((r.basis||[]).concat(replies(r).flatMap(q=>q.basis||[]))).filter(q=>q.quote&&source.pages.find(p=>p.p===q.p)?.text.includes(q.quote))
       .map(q=>'P'+q.p+'　'+q.quote),
     ...(r.positions||[]).filter(z=>z.assessed).map(z=>role(z.id)+' · '+levels[z.support+2]+' · '+(views[z.issue]||'未确认')+'　'+(z.reason||'')),
     ...(!demo?[modelName(r)+elapsed(r),...callLines(r)]:[]));
 }
 if(results.length)lines.push('','当前议题 · 仅收反馈',...summaryLines(latest()),'公司最高决策席　'+role(board.highest)+'（本次无批准）');
 if(notes.length)lines.push('','个人标注 · 未提交席位',...notes.map(x=>'P'+x.page+'　'+x.quote));
 lines.push('','材料原文',...source.pages.map(p=>'P'+p.p+'　'+p.text));
 download('CONTRA-中国好客户-6.15-'+linkMode().split(' ')[0]+'.txt',lines.join('\n'),'text/plain;charset=utf-8');
}
function review(ending=false){
 modal(ending?'离场前回看':'会谈记录',`
  <div class="well"><b>${h(title(source.title))}</b><p>${h(goal)}</p>${note(linkMode()+' · 仅收反馈，未作决定')}</div>
  ${demo?note('示例中的对话和态度来自预设脚本，非模型判断。'):''}
  ${results.length?results.map(r=>`<section class="logline">
   <div class="meta">${h(turnTitle(r))}　·　${h(modelName(r))}${elapsed(r)}</div>
   <b>顾问　${jumpLink(r.page)}</b><p>${h(r.answer)}</p>
   <p class="sub">${visible(r)?'<b>'+h(role(r.speaker))+' · '+h(address(r,'发言'))+'</b>'+h(r.text):h(noSpeech(r))}</p>
   ${replies(r).map(q=>`<p class="sub"><b>${h(role(q.id))} · ${h(extraLabel(q))}</b>${h(q.text)} ${q.refs?.map(jumpLink).join(' ')||''}</p>`).join('')}
   ${r.resume?note(({continue:'回到原问题',closed:'本席已收束',reframe:'主议题已更新'}[r.resume.kind])+'　'+(r.resume.text!==r.text?r.resume.text:'')):''}
   <details><summary>取舍与材料依据</summary>${decision(r)||basis(r)}</details>
   ${r.inference?.length?`<details><summary>实际模型与用量 · ${r.inference.length} 次请求</summary>${callLines(r).map(note).join('')}</details>`:''}
   <details><summary>当时的立场</summary>
    ${(r.positions||[]).map(z=>`<p><b>${h(role(z.id))}</b>　${h(levels[z.support+2])} · 信任${h(trusts[z.trust+2])}
      · ${h(z.assessed?views[z.issue]||'待核实':'无新判断')}</p>${z.reason?note(z.reason):''}`).join('')}
   </details></section>`).join(''):note('本场还没有已完成的发言。')}
  ${notes.length?'<h3>我的标注</h3>'+notes.map(n=>'<p>'+jumpLink(n.page)+h(n.quote)+'</p>').join(''):''}
  ${ending?note('返回会前将清空未发送的草稿和标注。需要留存的内容请先保存。'):''}
  <div class="actions">${action('save-record',icon('dl')+'保存纪要','link')}
    ${ending?action('new-session','返回会前','primary'):action('resume','继续会谈','primary')}</div>`,'wide');
 el('save-record').onclick=exportMinutes;
 if(ending)el('new-session').onclick=async()=>{
   if(busy)return;
   if(lease){try{await revoke()}catch(e){if(e.code!==410){toast(e.message);return}lease=null}}
   close();clearTimeout(sideTimer);forget();session='';answer.value=asideAnswer.value='';results=[];notes=[];
   interrupted=null;heard=[];unconfirmed=false;entryPending=null;
   prepare(source,{board,goal,purpose,plan});window.scrollTo(0,0);
 };
 else el('resume').onclick=close;
}
function waiting(){
 tableView();pages();
 el('record').classList.remove('spoken');
 el('record').innerHTML=`<div class="meta"><b>${h(laneName(entryPending?.lane))}已提交</b>${h(modelInfo()?.name||model)}</div>
  <p>${results.length?'正在形成各席判断。上一轮立场保留至本轮完成。':'各席将分别研读材料和开场，再就本次取舍形成意见。'}</p>`;
}
function progressHint(){
 if(!plan)return;
 const len=lengthOf(answer.value),opening=!results.length,guide=openingGuide();
 el('wordcount').textContent=opening?(len.toLocaleString('zh-CN')+' 字 · '+(guide>=5000?'单次上限 5,000 字':'建议约 '+guide.toLocaleString('zh-CN')+' 字')):len+' / 1,000';
}
function controls(){
 const speaking=!!dictation?.busy,secondary=inAside(),blocked=busy||unconfirmed||speaking;
 answer.readOnly=busy||speaking||secondary;
 asideAnswer.readOnly=busy||speaking;
 el('send').disabled=blocked||secondary||!answer.value.trim()||answer.value.length>answer.maxLength;
 el('aside-send').disabled=blocked||!secondary||!asideAnswer.value.trim()||asideAnswer.value.length>asideAnswer.maxLength;
 el('cancel').hidden=!busy;el('cancel').disabled=cancelling||!job;
 el('main-tools').hidden=secondary||busy;el('aside-send').hidden=busy;
 for(const id of ['mic','aside-mic']){
   el(id).disabled=busy||unconfirmed||(speaking&&!dictation?.recording);
   el(id).hidden=busy;
 }
 el('defer').disabled=blocked;
 el('discard').hidden=!speaking;
 el('return-aside').hidden=secondary||!interrupted;
 el('return-aside').disabled=blocked;
 el('end').disabled=busy||speaking;
 el('history').disabled=speaking;
 el('model-settings').disabled=speaking;
 reflectRelease();
 el('example-line').hidden=!demo||latest()?.lane==='main'||latest()?.example===false;
 el('example-line').textContent=latest()?.lane==='aside'?'补入示例结语':latest()?.lane==='opening'?'试写示例主稿':'填入示例';
 el('aside-example').hidden=!demo;
 for(const id of ['example-line','aside-example'])el(id).disabled=blocked;
 el('hint').disabled=busy;
 if(busy){el('direction').hidden=true;el('hint').setAttribute('aria-expanded','false')}
 if(dialog.open&&el('save-model')){
    if(!busy&&el('model-status').hidden)el('refresh-models').disabled=false;
    el('model').onchange();
 }
 progressHint();
}

function running(state){
  const box=el('status');
  const {stage,completed:n,total}=state;
  if(!el('progress')){
    box.hidden=false;box.className='';
    box.innerHTML='<div id="progress"><b></b><progress aria-label="已完成的会谈处理"></progress><span></span></div>';
  }
  const bar=one('progress',box);
  const valid=Number.isInteger(n)&&n>=0&&Number.isInteger(total)&&total>0&&total>=n;
  bar.hidden=!valid;
  if(valid){bar.max=total;bar.value=n}
  one('b',box).textContent=cancelling?'正在取消…':stage||'正在处理…';
  one('span',box).textContent=valid?`${n}/${total} 次处理`:'';
}
function setLane(show){
 if(!session||busy||unconfirmed||dictation?.busy||composing)return;
 clearTimeout(sideTimer);
 const q=injected(latest());
 if(!q||!visible(latest())||latest().lane==='aside'||latest().phase==='wrap')return;
 if(show){
   mainSelection=[answer.selectionStart,answer.selectionEnd];lecturePage=page;
   if(!interrupted){
     asideAnswer.value='';heard.push(latest().seq);
   }
   interrupted={id:q.id,seq:latest().seq,show:true,page:interrupted?.page};
   if(interrupted.page||q.refs?.[0])page=interrupted.page||q.refs[0];
 }else{
   if(!interrupted)return;
   interrupted.page=page;interrupted.show=false;page=lecturePage||page;
 }
 status();floor(true);controls();pages();remember();
 if(show){
   asideAnswer.focus({preventScroll:true});
   el('interjection').scrollIntoView({block:'nearest',behavior:'instant'});
 }else{
   answer.focus({preventScroll:true});restoreCaret();answer.scrollIntoView({block:'nearest'});
 }
}
function restoreCaret(){
 if(mainSelection)answer.setSelectionRange(...mainSelection);
}
function scheduleAside(){
 clearTimeout(sideTimer);
 const r=latest();
 if(busy||unconfirmed||interrupted||composing||dictation?.busy||!r||!visible(r)||r.lane==='aside'||r.phase==='wrap'||!injected(r))return;
 const text=answer.value.trim();
 // A pause is an opportunity to deliver an already qualified question, never a
 // signal to generate a new question, send a draft or change a seat's position.
 const end=/[。！；？!?.…;]$/u.test(text);
 if(lengthOf(text)<(end?4:14))return;
 sideTimer=setTimeout(()=>{
   if(dialog.open||document.hidden||!session||latest()!==r||answer.value.trim()!==text||document.activeElement!==answer)return;
   setLane(true);
 },end?850:1850);
}
function unlock(changed=false){
 clearTimeout(pollTimer);progressVersion++;
 busy=false;job='';cancelling=false;unconfirmed=false;entryPending=null;
 floor(changed);pages();controls();remember();
}
function matches(record,pending){
 return record&&pending&&record.seq===pending.seq&&record.lane===pending.lane&&
     record.replyTo===pending.replyTo&&record.answer===pending.answer&&(record.pickup||0)===(pending.pickup||0)&&
     (record.asideSeat||'')===(pending.asideSeat||'');
}
function clearSent(r){
 pickups[r.lane]=0;
 if(r.lane==='aside'){
   // The main editor has never been rebound, rewritten or sent.
   asideAnswer.value='';page=lecturePage||page;
 }else{
   answer.value='';asideAnswer.value='';page=pagesOf(r)[0]||page;
   mainSelection=null;
 }
 interrupted=null;lecturePage=0;
}
function afterSubmit(r){
 if(r.lane==='aside'){
   restoreCaret();
   if(!dialog.open){
     answer.focus({preventScroll:true});
     el('compose').scrollIntoView({block:'nearest'});
   }
   status();
 }else{
   status();
   if(!dialog.open)el('record').scrollIntoView({block:'nearest'});
 }
}
function apply(state){
 if(state.state==='running'){
   running(state);pollTimer=setTimeout(()=>poll(progressVersion),850);return;
 }
 if(state.state==='done'&&state.result?.seq===results.length+1&&matches(state.result,entryPending)){
   const r=state.result;
   results.push(r);clearSent(r);unlock(true);afterSubmit(r);return;
 }
 if(state.state==='cancelled'){if(remoteMode()){lease=null;reflectRelease()}unlock();status('已取消本次发言，保留全部草稿。已发出的请求可能计费。');return}
 if(state.state==='failed'){if(remoteMode()){lease=null;reflectRelease()}unlock();status(state.detail||'处理失败，草稿已保留。',true);return}
 if(!demo)checkHost();else{unlock();status('演示未记录本次发言，草稿已保留。',true)}
}
function syncState(state,currentLength){
 const r=state.results.at(-1);
 const advanced=state.results.length>currentLength;
 const committed=advanced&&matches(r,entryPending);
 results=state.results;
 for(const t of results)if(t.heardAside&&t.replyTo&&!heard.includes(t.replyTo))heard.push(t.replyTo);
 if(committed)clearSent(r);
 if(advanced&&!committed){
   if(interrupted&&interrupted.seq!==r?.seq){
     recoverOther(asideAnswer.value);interrupted=null;
   }
   status('会谈已从另一处更新，请核对草稿。');
 }
 return committed;
}
function recoverOther(value){
 if(!value)return;
 modal('插问已结束',note('另一处提交更新了会谈。这份未发送的插问草稿可复制保存。')+
   `<textarea readonly rows="4">${h(value)}</textarea>`);
}

function offline(error){
  unconfirmed=true;cancelling=false;controls();
  status(error+' 草稿已保留，请先确认本轮状态。',true);
  el('status').insertAdjacentHTML('beforeend',action('reconnect','重新连接'));
  el('reconnect').onclick=checkHost;
}
function expired(){
  clearTimeout(pollTimer);progressVersion++;
  busy=false;job='';unconfirmed=true;cancelling=false;controls();
  el('send').disabled=true;el('mic').disabled=true;
  status('本场会谈已失效。可复制草稿、保存已有记录，再返回会前。',true);
  el('status').insertAdjacentHTML('beforeend',action('restart','离场回看'));
  el('restart').onclick=()=>review(true);
}
async function checkHost(){
 const version=++progressVersion;
 clearTimeout(pollTimer);busy=true;
 status('正在核对本场会谈记录…');controls();
 try{
   const state=await call('state/'+encodeURIComponent(session));
   if(version!==progressVersion)return;
   const committed=syncState(state,results.length);
   if(state.job){
     job=state.job;unconfirmed=false;cancelling=false;controls();waiting();remember();await poll(version);
   }else{
     unlock(committed);
     if(committed)afterSubmit(latest());else status('会谈已恢复，保留未提交的草稿。');
   }
 }catch(e){
   if(version!==progressVersion)return;
   if(e.code===410)expired();else offline(e.message);
 }
}

async function poll(version){
  if(!busy||!job||version!==progressVersion)return;
  try {
    const state=await call('job/'+encodeURIComponent(job));
    if(version===progressVersion)apply(state);
  } catch(e){
    if(version!==progressVersion)return;
    if(e.code===404||e.code===410)checkHost();
    else offline(e.message);
  }
}
async function cancel(){
  if(!busy||!job||cancelling)return;
  clearTimeout(pollTimer);cancelling=true;controls();
  const version=++progressVersion;
  status('正在取消，等待服务确认…');
  try{
    const state=await call('cancel',{job});
    if(version===progressVersion)apply(state);
  }catch(e){
    if(version===progressVersion)checkHost();
  }
}
async function submit(side=false,discardAside=false){
 if(!session||busy||side!==inAside()||dictation?.busy||unconfirmed||composing)return;
 const input=writer(),text=input.value.trim();
 if(!text||input.value.length>input.maxLength)return;
 if(!demo&&!modelInfo()?.available){status('请先在右上角选择可用的模型。',true);settings();return}
 if(!side&&interrupted&&asideAnswer.value.trim()&&!discardAside){
   modal('插问还有草稿',note('先回应插问可保留上下文。只发送主稿会结束这次插问并丢弃未发的插问草稿。')+
       '<div class="actions">'+action('ignore-side','只发送主稿','link')+action('back-side','先回应插问','primary')+'</div>');
   el('ignore-side').onclick=()=>{close();submit(false,true)};
   el('back-side').onclick=()=>{close();setLane(true)};
   return;
 }
 if(!demo&&remoteMode()&&!granted()){
   clearTimeout(sideTimer);permission(()=>submit(side,discardAside));return;
 }
 clearTimeout(sideTimer);
 const lane=side?'aside':results.length?'main':'opening';
 const context={lane,replyTo:rootOf()?.seq||0,asideSeat:side?interrupted.id:'',heardAside:!!interrupted};
 const body={session,model,seq:results.length+1,page,answer:text,...context,pickup:pickups[lane]||0};
 entryPending={...body};busy=true;controls();remember();
 const version=++progressVersion;
 if(demo){
   try{
     const row=practice(body,results,board);row.pickup=body.pickup;
     if(!body.heardAside&&latest()?.reactions)latest().reactions=extra(latest());
     apply({state:'done',result:row});
   }catch{unlock();status('演示未完成，草稿已保留。',true)}
   return;
 }
 status('正在提交给 '+modelInfo().name+'…');
 try{
   const result=await call('turn',remoteMode()?{...body,releaseToken:lease.token,targets:routes()}:body);
   if(version!==progressVersion)return;
   if(!result.job){checkHost();return}
   job=result.job;remember();controls();waiting();poll(version);
 }catch(e){
   if(version!==progressVersion)return;
   if(e.code===410)expired();
   else if(e.code===403&&remoteMode()){lease=null;unlock();reflectRelease();status(e.message,true)}
   else if(!e.code||e.code===409)checkHost();
   else{unlock();status(e.message+' 草稿已保留。',true)}
 }
}
function voice(){
 if(!PORTABLE&&catalogue.speech&&window.ContraVoice){
   dictation=new window.ContraVoice({
     onState({state,message,recording}){
       const target=micBox;if(!target)return;
       if(state==='cancelled')target.value=voiceBase;
       const b=el(target===answer?'mic':'aside-mic');
       b.innerHTML=recording?icon('stop')+'停止听写':icon('mic')+'听写';
       b.setAttribute('aria-pressed',String(recording));
       const over=target.value.length>target.maxLength;
       status(over?'听写超过 '+target.maxLength+' 字，请在发送前精简。':message,state==='error'||over);
       controls();remember();
       if(state==='ready'&&target===answer){answer.focus({preventScroll:true});scheduleAside()}
     },
     onText(text){
       if(micBox){micBox.value=voiceBase+text;micBox.scrollTop=micBox.scrollHeight;progressHint()}
     }
   });
 }
 for(const id of ['mic','aside-mic']){
   el(id).title=dictation?.supported?'本机听写普通话，可在发送前修改':'此处听写不可用，请使用键盘';
   el(id).onclick=()=>{
     if(busy)return;
     if(!dictation?.supported){
       status(PORTABLE?'下载版没有听写服务。可用键盘，或在本机会谈中启用听写。':'当前环境没有本地听写服务，请使用键盘。',true);
       writer().focus();return;
     }
     if(dictation.recording){dictation.stop();return}
     if(dictation.busy)return;
     clearTimeout(sideTimer);micBox=writer();voiceBase=micBox.value;dictation.start();
   };
 }
 el('discard').onclick=()=>dictation?.cancel();
}
function lostWorkspace(old){
  // A missing host is not an invitation to submit the draft as a new opening.
  // Leave a copy in this browser until its owner explicitly leaves the page.
  clearTimeout(sideTimer);clearTimeout(pollTimer);progressVersion++;
  busy=false;job='';unconfirmed=true;cancelling=false;
  const scraps=[['主稿副本',old.draft],['插问草稿副本',old.asideDraft],
     ['个人标注',old.notes?.map(q=>'P'+q.page+'　'+q.quote).join('\n')]].filter(x=>x[1]);
  setup.hidden=true;meeting.hidden=true;el('end').hidden=true;el('history').hidden=true;el('model-settings').disabled=true;
  document.body.classList.remove('live','has-aside');
  const rescue=document.createElement('section');
  rescue.id='expired';rescue.className='card';
  rescue.innerHTML='<h1>会谈连接已过期</h1><p>本机已无法恢复这场会谈。下方仅供复制，不能作为已提交的发言或纪要。</p>'+
     scraps.map(([label,v],i)=>`<label for="rescue-${i}">${h(label)}</label><textarea id="rescue-${i}" rows="3" readonly></textarea>`).join('')+
     '<div class="actions">'+(scraps.length?action('take-copy','保存草稿副本','link'):'')+action('return-prep','返回会前','primary')+'</div>';
  meeting.after(rescue);
  scraps.forEach(([_,v],i)=>el('rescue-'+i).value=v);
  if(el('take-copy'))el('take-copy').onclick=()=>download('CONTRA-草稿副本.txt','非纪要 · 仅供恢复草稿\n\n'+scraps.map(([label,v])=>label+'\n'+v).join('\n\n'),'text/plain;charset=utf-8');
  el('return-prep').onclick=()=>{
    if(scraps.length){
      modal('返回会前',note('继续会清除这份草稿副本。需要留存的内容请先保存。')+
         '<div class="actions">'+action('keep-copy','回去保存','link')+action('forget-copy','清除并返回','primary')+'</div>');
      el('keep-copy').onclick=close;el('forget-copy').onclick=()=>{close();forget();location.reload()};
    }else{forget();location.reload()}
  };
}
async function init(){
 try{
   const old=recalled(),seek=new URLSearchParams(location.search);
   catalogue=PORTABLE?{models:[],cases:[sample],defaultModel:'',speech:false}:await call('catalog');
   const seeds=catalogue.cases.filter(x=>x.id!==sample.id);
   catalogue.cases=[sample,...seeds];
   // A live tab always wins. A new official meeting opens on the working server.
   const initialMode=seek.get('mode')||catalogue.defaultMode;
   demo=PORTABLE||(old?.session?!!old.demo:!['local','remote'].includes(initialMode));
   if(catalogue.official){
     el('local').textContent='正式会谈';
     el('guided').textContent='情景演示';
     el('import-file').title='选择 PPTX 或带文字的 PDF';
   }
   if(PORTABLE){el('local').hidden=true;el('guided').textContent='离线情景演示';el('guided').onclick=settings}
   let expiredUpload=false;
   if(!demo&&old?.case?.startsWith('u-')){
     try{catalogue.cases.push(await call('material/'+encodeURIComponent(old.case)))}
     catch(e){if(e.code!==410)throw e;expiredUpload=true;forget()}
   }
   const item=demo?sample:catalogue.cases.find(c=>c.id===(old?.case||seek.get('case')))||sample;
   let snapshot;
   if(old?.session&&old.case===item.id&&demo===old.demo){
     if(demo)snapshot={results:old.results||[]};
     else try{snapshot=await call('state/'+encodeURIComponent(old.session))}catch(e){if(e.code!==410)throw e}
   }
   if(remoteMode()){
     const p=catalogue.providers.find(x=>x.provider==='openai');
     routing=old?.routing||{engine:{base:p.base,provider:p.provider,credential:p.credential,model:catalogue.default},seatModels:{}};
     workload=snapshot?.workload||0;
   }
   selectModel(remoteMode()?'remote':old?.model||catalogue.defaultModel);
   prepare(item,old?.case===item.id?old:{});
   voice();el('loading').hidden=true;
   if(expiredUpload||(!snapshot&&old?.session&&old.demo===demo)){lostWorkspace(old);return}
   if(!old?.session||old.case!==item.id||old.demo!==demo)return;
   ({session,goal,purpose,page,spread,plan,interrupted,heard,mainSelection,lecturePage,notes}=old);
   pickups=old.pickups||{main:0,aside:0};answer.value=old.draft||'';asideAnswer.value=old.asideDraft||'';entryPending=old.pending;
   if(!snapshot){lostWorkspace(old);return}
   const committed=syncState(snapshot,old.seq);
   job=snapshot.job||'';busy=!!job;if(!busy)entryPending=null;
   enter();remember();
   if(job){waiting();poll(++progressVersion)}
   else if(committed)afterSubmit(latest());
   else if(old.pending&&old.seq===results.length)status('未新增会谈结果，保留此前的草稿。');
   else if(!interrupted&&answer.value&&injected(latest())){
     answer.focus({preventScroll:true});scheduleAside();
   }
 }catch(e){
   setup.hidden=true;meeting.hidden=true;el('loading').hidden=false;
   one('[role="status"]',el('loading')).textContent=e.message;el('reload').hidden=false;
 }
}

function example(side){
 if(!demo||busy||side!==inAside()||dictation?.busy)return;
 const target=writer(),resume=latest()?.lane==='aside';
 const text=side?lines.aside:!results.length?lines.opening:resume?lines.resume:lines.main;
 function fill(){
   if(resume&&target.value.trim().endsWith(text)){target.focus();return}
   const v=(resume&&target.value?target.value+'\n':'')+text;
   if(v.length>target.maxLength){status('请先精简发言，保留原稿。',true);return}
   target.value=v;target.focus({preventScroll:true});target.setSelectionRange(v.length,v.length);
   target.dispatchEvent(new Event('input'));
 }
 if(!resume&&target.value.trim()&&target.value!==text){
   modal('替换当前草稿？',note('使用预设的演示发言会覆盖这个输入框中的文字。')+
      '<div class="actions">'+action('keep-text','保留草稿','link')+action('replace-text','填入示例','primary')+'</div>');
   el('keep-text').onclick=close;el('replace-text').onclick=()=>{close();fill()};
 }else fill();
}
for(const tag of all('[data-icon]'))tag.innerHTML=icon(tag.dataset.icon);
el('reload').onclick=()=>location.reload();
el('guided').onclick=()=>setMode(true);el('local').onclick=()=>setMode(false);
el('case').onchange=e=>{
 const next=catalogue.cases.find(c=>c.id===e.target.value);
 const goal=el('goal').value!==source.goal?el('goal').value:next.goal;
 const edited=JSON.stringify(board)!==JSON.stringify(source.board);
 prepare(next,{board:edited?board:next.board,goal,purpose:el('purpose').value});
};
el('add-person').onclick=choosePerson;
el('network').onclick=network;
el('highest').onchange=e=>{board.highest=e.target.value;showBoard()};
el('model-settings').onclick=settings;
el('preview').onclick=el('open-deck').onclick=preview;
el('pocket').onclick=el('enlarge').onclick=el('annotate').onclick=()=>reviewPage();
el('import-file').onclick=()=>el('local-file').click();
el('local-file').onchange=e=>{const f=e.target.files[0];e.target.value='';if(f)upload(f)};
el('remove-file').onclick=removeFile;
el('start').onclick=start;
for(const key of ['opening','total','goal']){
  el(key).addEventListener('input',()=>{
    const a=readPlan();
    if(el('prep-status').classList.contains('error')&&el('goal').value.trim()&&
       el('opening').validity.valid&&el('total').validity.valid&&a.openingMinutes>0&&
       a.totalMinutes>=5&&a.openingMinutes<a.totalMinutes)prepStatus();
  });
}
el('jump').onchange=e=>jump(+e.target.value);
el('prev').onclick=()=>jump(page-1);el('next').onclick=()=>jump(page+1);
el('spread').onclick=()=>{spread=!spread;pages();remember()};
el('objective').onclick=objective;el('history').onclick=()=>review();
el('decision').onclick=()=>modal('当前取舍',decision(latest()));
el('hint').onclick=()=>{
 const d=el('direction');d.hidden=!d.hidden;
 el('hint').setAttribute('aria-expanded',String(!d.hidden));
};
el('end').onclick=()=>review(true);
el('compose').onsubmit=e=>{e.preventDefault();if(!inAside())submit(false)};
el('cancel').onclick=cancel;
el('aside-send').onclick=()=>submit(true);
el('return-aside').onclick=()=>setLane(true);el('defer').onclick=()=>setLane(false);
el('example-line').onclick=()=>example(false);el('aside-example').onclick=()=>example(true);
for(const box of [answer,asideAnswer]){
 box.addEventListener('compositionstart',()=>{composing=true;clearTimeout(sideTimer)});
 box.addEventListener('compositionend',()=>{composing=false;remember();if(box===answer)scheduleAside()});
 box.oninput=()=>{
   if(!busy&&!dictation?.busy&&!unconfirmed)status();
   controls();remember();if(box===answer)scheduleAside();
 };
 box.addEventListener('paste',e=>{
   const s=e.clipboardData?.getData('text/plain');if(!s)return;
   if(s.length+box.value.length-(box.selectionEnd-box.selectionStart)>box.maxLength){
     e.preventDefault();status('这段文字超过 '+box.maxLength+' 字上限。保留原稿，请分段粘贴。',true);
   }
 });
 box.onkeydown=e=>{
   if((e.ctrlKey||e.metaKey)&&e.key==='Enter'&&!e.isComposing&&!composing&&!e.repeat){
     e.preventDefault();if(box===writer())submit(box===asideAnswer);
   }
 };
}
answer.onfocus=scheduleAside;
document.addEventListener('click',e=>{
 if(dictation?.busy&&e.target.closest('[data-id],#objective,#decision,#why,#modal,#annotate,#enlarge,[data-page]'))
    dictation.cancel('打开详情前已关闭麦克风，恢复原草稿。');
},true);
document.addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b||b.disabled)return;
 if(b.dataset.act==='close')close();
 if(b.dataset.ref){
   if(dialog.open)close();jump(+b.dataset.ref);
   if(window.innerWidth<=870)reviewPage();
 }
 if(b.dataset.page)reviewPage(+b.dataset.page);
 if(b.dataset.ins!=null){const m=notes[+b.dataset.ins];insertQuote(m.page,m.quote)}
 if(b.dataset.unpin!=null){notes.splice(+b.dataset.unpin,1);pages();remember()}
 if(b.dataset.edit)editPerson(b.dataset.edit);
 if(b.dataset.id){if(session)describe(b.dataset.id);else editPerson(b.dataset.id)}
});
document.addEventListener('keydown',e=>{
 if(!dialog.open||!el('turn-left')||e.metaKey||e.ctrlKey||e.altKey)return;
 if(e.key==='ArrowLeft')el('turn-left').click();if(e.key==='ArrowRight')el('turn-right').click();
});
window.addEventListener('pagehide',()=>{clearTimeout(sideTimer);if(dictation?.busy)dictation.cancel();remember()});
document.addEventListener('visibilitychange',()=>{if(document.hidden&&dictation?.busy)dictation.cancel('页面已隐藏，已关闭麦克风。')});
init();
