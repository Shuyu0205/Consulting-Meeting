/* 6.13 private candidate. Only the local session host owns committed turns. */
import {esc as h,icon,modal,close,toast,levels,power,pad,download} from './ui.js';
import {room} from './room.js';

const el=id=>document.getElementById(id);
const one=(sel,container=document)=>container.querySelector(sel);
const all=(sel,container=document)=>Array.from(container.querySelectorAll(sel));
const setup=el('prepare'), meeting=el('meeting'), answer=el('answer'), dialog=el('modal');
const topics={scope:'范围与推进',system:'既有能力',staffing:'资源排期',value:'经营成效',mandate:'权责与取舍'};
const views={open:'仍待讨论',reserved:'持保留意见',ready:'接受这项建议',outside:'未表态',unassessed:'未形成意见'};
const trusts=['明显受损','仍有疑虑','尚待观察','初步建立','较为稳固'];
const relations=['协同','汇报','制衡','依赖'];
const rights={approve:'审批权',consent:'会签权',advise:'建议权',inform:'知情权'};
const SESSION_KEY='contra613.workspace.1';
let catalogue,source,board,goal,purpose,model,session='',results=[];
let page=1,spread=false,job='',busy=false,requesting=false,cancelling=false,unconfirmed=false;
let pollTimer,dictation,voiceBase='',progressVersion=0;
const latest=()=>results.at(-1);
const seat=id=>board.people.find(p=>p.id===id);
const role=id=>seat(id)?.title||'会谈记录';
const agenda=()=>el('purpose').selectedOptions[0]?.textContent;
const modelInfo=(key=model)=>catalogue.models.find(x=>x.id===key);
const modelName=r=>r?.modelName||modelInfo(r?.model)?.name||r?.model||'未记录';
const title=s=>String(s||'').replace(/^虚构[｜·\s]+/,'');
const option=(key,label,current,disabled=false)=>`<option value="${h(key)}"${key===current?' selected':''}${disabled?' disabled':''}>${h(label)}</option>`;
const options=(map,current)=>Object.entries(map).map(([k,t])=>option(k,t,current)).join('');
const action=(id,text,kind='',type='button')=>`<button type="${type}" id="${id}" class="${kind}">${text}</button>`;
const row=(term,value)=>`<dt>${h(term)}</dt><dd>${h(value||'未说明')}</dd>`;
const note=msg=>`<p class="note">${h(msg)}</p>`;
const jumpLink=n=>`<button type="button" class="cite" data-ref="${Number(n)}">P${Number(n)}</button>`;
const pagesOf=r=>[...new Set([...(r?.refs||[]),...(r?.basis||[]).map(x=>x.p),
    ...(r?.reactions||[]).flatMap(x=>x.refs||[])].filter(v=>source.pages.some(p=>p.p===v)))];
function problem(id,msg,bad=true){
  const box=el(id);
  box.classList.toggle('error',bad);
  box.textContent=msg;
  box.hidden=!msg;
}
function status(msg='',bad=false){problem('status',msg,bad)}
function prepStatus(msg='本机处理 · 请只使用虚构信息',bad=false){problem('prep-status',msg,bad)}
async function call(path,data){
  const abort=new AbortController(),timeout=setTimeout(()=>abort.abort(),12000);
  try {
    const response=await fetch('/api/'+path,{
      signal:abort.signal,cache:'no-store',mode:'same-origin',redirect:'error',
      method:data?'POST':'GET',
      headers:data?{'X-Contra':'613','Content-Type':'application/json'}:{},
      body:data?JSON.stringify(data):undefined
    });
    const payload=await response.json();
    if(!response.ok) throw Object.assign(Error(typeof payload?.detail==='string'?payload.detail:'请求未通过，请核对输入后重试。'),{code:response.status});
    return payload;
  } catch(e) {
    if(e.code&&e.name==='Error')throw e;
    throw Error('本机会谈服务暂未响应。');
  } finally {clearTimeout(timeout)}
}

// Persist the editable draft and local handle only in this tab. Results are
// reloaded from the host to avoid treating a pending or cancelled bid as a reply.
function remember(){
  if(!session||unconfirmed)return;
  try {
    sessionStorage.setItem(SESSION_KEY,JSON.stringify({session,board,goal,purpose,model,case:source.id,page,spread,
      draft:dictation?.busy?voiceBase:answer.value,job,seq:results.length,pending:busy}));
  } catch {}
}
function recalled(){try{return JSON.parse(sessionStorage.getItem(SESSION_KEY))}catch{return null}}
function forget(){try{sessionStorage.removeItem(SESSION_KEY)}catch{}}
function selectModel(id){
  model=id;
  const item=modelInfo();
  el('model-name').textContent=item?.name||'未选择';
  el('model-settings').title='模型设置 · '+(item?.name||id)+(item?.available?'':' · 暂不可用');
  el('model-settings').classList.toggle('off',!item?.available);
  el('model-settings').disabled=false;
  remember();
}
const modelOptions=id=>catalogue.models.map(m=>option(m.id,m.name+(m.available?'':' · 暂不可用'),id,!m.available)).join('');
function settings(){
  const active=latest();
  modal('模型设置',`<form id="engine-form">
      <p class="well">仅在本机运行。切换只影响下一次发言，保留当前草稿、原页、席位和会谈记录。</p>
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

// Translate company authority into a right, never an action by this meeting.
function powers(container,topic){
  const names=topics[topic]||topics.value;
  for(const btn of all('[data-id]',container)){
    const p=seat(btn.dataset.id),key=p.powers[topic],text=rights[key]||'待确认';
    const old=power[key]||'待确认';
    const caption=one('.cm-power',btn);
    if(caption?.lastChild?.nodeType===3)caption.lastChild.textContent=text;
    const label='公司'+text+' · '+names;
    btn.title=btn.title.replace('本议题'+old,label);
    btn.setAttribute('aria-label',btn.getAttribute('aria-label').replace('本议题'+old,label));
  }
  container.insertAdjacentHTML('beforeend',`<div class="authority"><span>公司权限与影响力 · ${h(names)}</span><span>本次只收意见</span></div>`);
}
function showBoard(){
  el('portraits').innerHTML=room({
    board,positions:board.people.map(p=>({...p,trust:0})),ask:{speaker:'',topic:'value'}
  });
  powers(el('portraits'),'value');
  el('roster').innerHTML=board.people.map(p=>{
    const links=board.relations.filter(l=>l.from===p.id).map(l=>`${l.type} · ${role(l.to)}`);
    const text=(links.length?links.join('，')+'　':'')+(p.interests||p.focus.map(f=>topics[f]).join('、'));
    return `<button class="entry" data-edit="${h(p.id)}" aria-label="编辑${h(p.title)}">
      <strong>${h(p.title)}</strong><span>${h(text)}</span>${icon('note',16)}</button>`;
  }).join('');
  el('highest').innerHTML=option('','暂不指定',board.highest)+board.people.map(p=>option(p.id,p.title,board.highest)).join('');
}
function prepare(item,options={}){
  source=item;board=structuredClone(options.board||item.board);
  el('case').value=item.id;
  el('goal').value=options.goal||item.goal;
  el('purpose').value=options.purpose||item.purpose||'planning';
  el('intro-text').textContent=item.pages[0]?.text;
  el('deck-count').textContent='首页原文 · 共 '+item.pages.length+' 页';
  showBoard();prepStatus();
  el('remove-file').hidden=!item.uploaded;
  el('sample').hidden=!!item.uploaded;
  el('import-info').classList.remove('error');
  el('import-info').textContent=item.uploaded?(item.excerpt?'长材料 · 分席选读，按当轮取舍在全案检索':'原页在本机会话中可用，移除材料将清除关联记录。'):'仅限虚构材料 · 25 MiB 以内 · 最多 60 页';
  document.body.classList.remove('live');
  setup.hidden=false; meeting.hidden=true;el('history').hidden=true;el('end').hidden=true;
}
const related=r=>[...new Set((r?.decision?.anchors||[]).map(a=>a.p))];
const facsimile=p=>`<img alt="第 ${p.p} 页 · ${h(p.title)}" loading="lazy" src="${h(source.views[p.p-1])}">`;
function preview(){
  modal(title(source.title),source.pages.map(p=>`<div class="logline"><div class="meta">原文 P${p.p}</div>
    ${source.views?facsimile(p)+'<details><summary>可引用文字</summary><p>'+h(p.text||'本页不可选取文字')+'</p></details>':'<p>'+h(p.text)+'</p>'}</div>`).join(''),source.views?'full-page':'wide');
}
function enlarge(){
  if(!source.views)return;
  const p=source.pages[page-1];
  modal('P'+p.p+'　'+p.title,facsimile(p)+`<details open><summary>可定位原文</summary><p>${highlight(p)||'本页不可选取文字'}</p></details>`,'full-page');
}
function choices(item){
  el('case').innerHTML=catalogue.cases.map(c=>option(c.id,title(c.title),item.id)).join('');
  prepare(item,{board,purpose:el('purpose').value});
}
async function upload(file){
  if(requesting||session)return;
  const btn=el('model-settings');
  requesting=true;setup.inert=true;btn.disabled=true;
  problem('import-info','正在本机生成原页并核对可见文字…',false);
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
      headers:{'Content-Type':'application/octet-stream','X-Contra':'613','X-Filename':encodeURIComponent(file.name)},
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
  modal('移除这份材料',note('同时清除本机与这份材料关联的会谈。已下载的文件不受影响。')+
    '<div class="actions">'+action('stay','取消','link')+action('erase','确认移除','primary')+'</div>');
  el('stay').onclick=close;
  el('erase').onclick=async()=>{
    el('erase').disabled=true;
    try{await call('discard',{case:source.id})}
    catch(e){if(![404,410].includes(e.code)){close();problem('import-info',e.message);return}}
    catalogue.cases=catalogue.cases.filter(m=>m.id!==source.id);
    close();choices(catalogue.cases[0]);prepStatus('已移除。');
  };
}

function editPerson(id){
  const p=seat(id),others=board.people.filter(v=>v.id!==id);
  const links=others.map(person=>{
    const l=board.relations.find(v=>v.from===id&&v.to===person.id);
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
  modal('席位设置',`<form id="person-form">
      <div class="twocol">
        <div><label for="title">岗位称谓</label><input id="title" maxlength="30" value="${h(p.title)}" required></div>
        <div><label for="support">对整体方案的初始态度</label><select id="support">${levels.map((v,i)=>option(i-2,v,p.support)).join('')}</select></div>
        ${text('interests','经营目标与职责') }${text('concerns','重点顾虑',true)}
        ${text('boundary','职责边界') }${text('background','专业背景（可选）')}
      </div>
      <h3>相关席位</h3>${links}
      <h3>议题权责</h3>
      ${note('勾选主责议题。公司内的权限不改变本次会议只收反馈的定位。')}
      <div class="role-fields"><span class="note">主责</span><span class="note">公司内权限</span><span class="note">议题影响力</span>${matrix}</div>
      <div class="actions"><span class="warn" id="person-error" role="alert"></span>${action('save-seat','保存席位','primary','submit')}</div>
    </form>`,'wide');
  function update(v){
    const sel=el('rel-'+v.id);
    el('detail-'+v.id).disabled=!sel.value;
  }
  others.forEach(v=>{update(v);el('rel-'+v.id).onchange=()=>update(v)});
  el('person-form').onsubmit=e=>{
    e.preventDefault();
    const read=k=>el(k).value.trim();
    const focus=all('[name="focus"]:checked',dialog).map(c=>c.value);
    const err=message=>el('person-error').textContent=message;
    if(!read('title')||!read('concerns'))return err('请填写岗位和重点顾虑。');
    if(others.some(q=>q.title===read('title')))return err('请区分三个岗位称谓。');
    if(!focus.length)return err('请勾选主责议题。');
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
  goal=el('goal').value.trim();purpose=el('purpose').value;
  if(!goal){prepStatus('请写下本次要讨论的管理选择。',true);el('goal').focus();return}
  if(!modelInfo()?.available){prepStatus('当前模型不可用，请在顶部选择可用的本地模型。',true);return}
  requesting=true;setup.inert=true;el('model-settings').disabled=true;
  prepStatus('正在打开会谈室…');
  try{
    const data=await call('open',{case:source.id,board,goal,purpose,model});
    if(!data.session)throw Error('本机会谈未能建立。');
    session=data.session;page=1;spread=false;results=[];answer.value='';
    enter();remember();window.scrollTo(0,0);
  }catch(e){prepStatus(e.message,true)}
  finally{requesting=false;setup.inert=false;el('model-settings').disabled=false}
}


// Page text is supplied verbatim. Highlight only exact substrings in that page.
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
function pages(){
  const n=source.pages.length,refs=pagesOf(latest());
  const offset=Math.max(0,Math.min(page-2,n-3));
  let visible=spread?source.pages.slice(offset,offset+3):[source.pages[page-1]];
  // Prefer other cited pages over neighbours when the sources are far apart.
  if(spread && refs.includes(page)){
    const selected=[...new Set([page,...refs,...visible.map(p=>p.p)])].slice(0,3);
    visible=source.pages.filter(p=>selected.includes(p.p));
  }
  el('sheets').classList.toggle('facsimile',!!source.views);
  el('sheets').classList.toggle('spread',!!spread);
  el('enlarge').hidden=!source.views;
  el('original').textContent=source.views?'方案原页':'方案原文';
  const anchors=related(latest());
  el('sheets').innerHTML=visible.map(p=>{
    if(source.views){
      const state=refs.includes(p.p)?'本轮引文':anchors.includes(p.p)?'相关页 · 待核':p.p===page?'当前页':'';
      return `<button class="page-art" data-ref="${p.p}" ${p.p===page?'aria-current="page"':''}>
        ${facsimile(p)}<span>P${pad(p.p)} <b>${state}</b></span></button>`;
    }
    const inner=`<span class="pagekey">P${pad(p.p)}${p.title?'　'+h(p.title):''}<span class="small">${refs.includes(p.p)?'本轮引文':p.p===page?'当前页':'查看本页'}</span></span>
    <p>${highlight(p)}</p>`;
    if(!spread)return `<section class="sheet single">${inner}</section>`;
    return `<button class="sheet near${p.p===page?' selected':''}" data-ref="${p.p}"${p.p===page?' aria-current="page"':''}>${inner}</button>`;
  }).join('');
  el('refs').innerHTML=refs.length?(busy?'上次依据 ':'发言依据 ')+refs.map(jumpLink).join(''):anchors.length?'相关页 · 待核 '+anchors.slice(0,3).map(jumpLink).join(''):(source.views?'点击原页放大':'虚构方案 · 原文排版');
  const stack=el('sheets');
  if(source.views){
    for(const img of stack.querySelectorAll('img'))img.onerror=()=>{img.replaceWith(document.createTextNode('原页不可用，请重新导入。'))};
    const now=one('[aria-current]',stack);
    if(spread&&now)stack.scrollTop=now.offsetTop;
  }
  el('jump').value=page;el('prev').disabled=page<=1;el('next').disabled=page>=n;
  el('spread').setAttribute('aria-pressed',String(spread));
  el('spread').innerHTML=icon(spread?'slide':'pages',15)+(spread?'单页阅读':'三页连读');
  el('spread').title=spread?'放大当前页':'优先显示当次引用页，空位补相邻页';
  el('input-page').textContent='参照 P'+page;
  el('input-page').hidden=busy||!!dictation?.busy;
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
  modal(role(id),`<dl>
      ${row('全案态度',movement('support',levels))}
      ${row('对顾问信任',movement('trust',trusts))}
      ${r?row('单项判断',active.assessed?(views[active.issue]||'待核实'):'本轮无可核实的新判断'):''}
      ${r&&active.reason?row(active.assessed?'判断依据':'此前依据',active.reason):''}
      ${r&&active.answerQuote?row('对应发言',active.answerQuote):''}
      ${r&&active.trustReason?row('信任依据',active.trustReason):''}
    </dl>
    ${note('模拟判断仅供推演。信任、全案态度与单项意见分别记录。')}
    <h3>本席职责</h3>
    <dl>
      ${row('经营目标',p.interests)}
      ${row('重点顾虑',p.concerns)}
      ${row('职责边界',p.boundary)}
      ${p.background?row('专业背景',p.background):''}
      ${row('主责议题',p.focus.map(k=>topics[k]).join('、'))}
      ${links.length?row('席位关系',links.join('\n')):''}
      ${row('公司内权限',(topics[topic]||'')+' · '+(rights[p.powers[topic]]||'待确认')+(board.highest===id?' · 公司最高决策席':''))}
    </dl>
    ${note('本次汇报仅收反馈，公司权限不构成本次会议授权。')}`);
}


const visible=r=>r?.kind==='floor'&&r.speaker&&r.text;
const replies=r=>visible(r)?(r.reactions||[]).filter(x=>x.text):[];
const noSpeech=r=>r.advisorClosing?'顾问建议结束反馈，未形成新意见。':r.kind==='listen'?'本次听取说明，未新增发言。':'暂无可确认意见';
function floor(changed=false){
  const r=latest(),{positions,past}=meetingPositions();
  el('room').classList.toggle('static',!changed);
  el('room').innerHTML=room({board,positions,past,
    ask:{speaker:visible(r)?r.speaker:'',topic:r?.topic||'value'},animate:!!r&&changed});
  powers(el('room'),r?.topic||'value');
  if(r)for(const z of positions){
    const button=all('#room [data-id]').find(b=>b.dataset.id===z.id);
    if(!button)continue;
    button.dataset.issue=z.assessed?z.issue:'unassessed';
    button.title=button.title+' · '+(z.assessed?(views[z.issue]||'待核实'):'本轮无新判断');
  }
  el('decision').hidden=!r?.decision;
  el('decision').innerHTML=icon('branch')+'当前取舍';
  const response=el('record');
  if(!r){
    response.innerHTML=`<div class="meta"><b>请开始汇报</b></div><p>${h(goal)}</p>
      ${note('首次发言时，三席将各自研读材料。点选席位可查看职责。')}`;
  }else{
    const intro=visible(r)?`<b>${h(role(r.speaker))}</b>${r.phase==='wrap'?'本席意见收束':'发言'}`:
      `<b>${h(noSpeech(r))}</b>`;
    response.innerHTML=`<div class="meta">${intro}<span>${h(modelName(r))}${elapsed(r)}</span>
      <button class="link" id="why">${visible(r)?'发言依据':'查看原因'}</button></div>
      ${visible(r)?`<p>${h(r.text)}</p>`:r.kind==='listen'?'':`<p>本次发言已记录，暂未形成可展示的管理意见。</p>`}
      ${replies(r).map(q=>`<div class="extra"><p><b>${h(role(q.id))} · ${q.kind==='interrupt'?'插话':'补充'}</b>${h(q.text)}${(q.refs||[]).map(jumpLink).join(' ')}</p></div>`).join('')}
      <details class="said"><summary>你的发言 · P${r.page}　${h(r.answer)}</summary></details>`;
    el('why').onclick=()=>modal(visible(r)?'为什么由这席发言':'本轮记录',`<p class="well">${h(r.reason||'没有可确认的新意见。')}</p>
      ${basis(r)}${note('发言及选席理由由本地模型与会议机制产生，不构成实际授权。')}`);
  }
  el('direction').innerHTML=visible(r)&&r.hint?h(r.hint):
    '<b>会前关切</b>'+board.people.map(p=>`<div>${h(p.title)}　${h(p.concerns)}</div>`).join('');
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
    ${note('变动与沿用条件由本机模型识别。仅收反馈，不表示公司授权。')}
    ${basis(r)}
    ${anchors.length?'<h3>取舍相关页 · 待核</h3>'+sources+note('检索到的原句仅供查阅，不能据此认定领导发言成立。'):''}`;
}

function enter(){
  document.body.classList.add('live');
  setup.hidden=true;meeting.hidden=false;el('history').hidden=false;el('end').hidden=false;
  el('subject').textContent=title(source.title);
  el('mandate').textContent=agenda()+' · 只收反馈';
  el('jump').innerHTML=source.pages.map(p=>option(p.p,'P'+p.p,page)).join('');
  el('count').textContent='/ '+source.pages.length;
  el('direction').hidden=true;el('hint').setAttribute('aria-expanded','false');
  status();floor();pages();controls();
}
function objective(){
  modal('汇报目标',`<p class="meta">${h(agenda())} · 仅收反馈</p><p class="well">${h(goal)}</p>
    <h3>会谈范围</h3><p>三席可独立表达意见或保留判断。席位权限仅代表在公司的职责，本次不审批事项。</p>
    ${note('本地推演，材料及参会角色均为虚构。')}`);
}
function exportMinutes(){
  const lines=['CONTRA · 6.13　模拟会谈记录',title(source.title),'虚构材料 · 仅反馈 · 无审批',agenda(),goal,'',
    '参会席位',...board.people.map(p=>p.title+' · '+levels[p.support+2]+' · '+p.interests)];
  for(const r of results){
    lines.push('',`顾问 · P${r.page}  ${r.answer}`,visible(r)?role(r.speaker)+'  '+r.text:noSpeech(r),
      ...(r.decision?['本轮记录 · '+(r.decision.status||'待核'),...(r.decision.acknowledged?['本轮失效 · '+r.decision.acknowledged]:[]),...(r.decision.continuing||[]).map(x=>'相关条件（待核） · '+x)]:[]),
      ...replies(r).map(q=>role(q.id)+' · 补充  '+q.text),
      ...((r.basis||[]).filter(q=>q.quote&&source.pages.find(p=>p.p===q.p)?.text.includes(q.quote))
        .map(q=>`P${q.p}  ${q.quote}`)), '本地 · '+modelName(r)+elapsed(r));
  }
  lines.push('','材料原文',...source.pages.map(p=>`P${p.p}  ${p.text}`));
  download('CONTRA-6.13-模拟会谈.txt',lines.join('\n'),'text/plain;charset=utf-8');
}
function review(ending=false){
  modal(ending?'离场前回看':'会谈记录',`
    <div class="well"><b>${h(title(source.title))}</b><p>${h(goal)}</p>${note('虚构推演 · 本次只收反馈 · 不作决定')}</div>
    ${results.length?results.map(r=>`<section class="logline">
      <div class="meta">${h(topics[r.topic]||agenda())}　·　本地 ${h(modelName(r))}${elapsed(r)}</div>
      <b>顾问　${jumpLink(r.page)}</b>
      <p>${h(r.answer)}</p>
      <p class="sub">${visible(r)?'<b>'+h(role(r.speaker))+'</b>'+h(r.text):h(noSpeech(r))}</p>
      ${replies(r).map(q=>`<p class="sub"><b>${h(role(q.id))} · 补充</b>${h(q.text)}</p>`).join('')}
      <details><summary>查看当时的取舍与依据</summary>${decision(r)}${basis(r)}</details>
      <details><summary>查看当时的立场</summary>
        ${(r.positions||[]).map(z=>`<p><b>${h(role(z.id))}</b>　${h(levels[z.support+2])} · 信任${h(trusts[z.trust+2])}
          · ${h(z.assessed?views[z.issue]||'待核实':'无新判断')}</p>${z.reason?note(z.reason):''}`).join('')}
      </details>
    </section>`).join(''):note('本场还没有已完成的发言。')}
    ${ending?note('返回会前将关闭当前会谈并清空草稿。可先保存记录，或关闭此窗口继续讨论。'):''}
    <div class="actions">${action('save-record',icon('dl')+'保存记录','link')}
      ${ending?action('new-session','返回会前','primary'):action('resume','继续会谈','primary')}</div>`,'wide');
  el('save-record').onclick=exportMinutes;
  if(ending)el('new-session').onclick=()=>{
    if(busy)return;
    close();forget();session='';answer.value='';results=[];unconfirmed=false;
    prepare(source,{board,goal,purpose});window.scrollTo(0,0);
  };
  else el('resume').onclick=close;
}


// Each submission has a single server job. A connection error must never
// create a second submission. Reconcile against the host before enabling retry.
function awaiting(){
  // No new face or quote until the host has completed its checks.
  const r=latest(),{positions}=meetingPositions(),topic=r?.topic||'value';
  el('room').innerHTML=room({board,positions,ask:{speaker:'',topic}});
  powers(el('room'),topic);
  el('decision').innerHTML=icon('branch')+'上次取舍';
  pages();
  el('record').innerHTML=`<div class="meta"><b>发言已提交</b>本地 · ${h(modelInfo()?.name||model)}</div>
    <p>本机处理期间可继续翻阅方案，也可以取消并保留草稿。</p>
    ${note(r?'当前席位沿用上次已记录的判断。':'首次发言包含分别研读、定位取舍、独立判断和逐席核验。本机可能需要数分钟。')}`;
}
function controls(){
  const speaking=!!dictation?.busy;
  answer.readOnly=busy||speaking;
  el('send').disabled=busy||unconfirmed||speaking||!answer.value.trim()||answer.value.length>answer.maxLength;
  el('cancel').hidden=!busy;
  el('cancel').disabled=cancelling||!job;
  el('send').hidden=busy;
  el('mic').disabled=busy||unconfirmed||(speaking&&!dictation?.recording);
  el('mic').hidden=busy;
  el('discard').hidden=!speaking;
  el('input-page').hidden=busy||speaking;
  el('end').disabled=busy||speaking;
  el('history').disabled=speaking;
  el('model-settings').disabled=speaking;
  el('hint').disabled=busy;
  if(busy){el('direction').hidden=true;el('hint').setAttribute('aria-expanded','false')}
  if(dialog.open&&el('save-model')){
    if(!busy&&el('model-status').hidden)el('refresh-models').disabled=false;
    el('model').onchange();
  }
}
function running(state){
  const box=el('status');
  const {stage,completed:n,total,elapsed}=state;
  if(!el('progress')){
    box.hidden=false;box.className='';
    box.innerHTML='<div id="progress"><b></b><progress aria-label="已完成的本地处理"></progress><time></time></div>';
  }
  const bar=one('progress',box);
  const valid=Number.isInteger(n)&&n>=0&&Number.isInteger(total)&&total>0&&total>=n;
  bar.hidden=!valid;
  if(valid){bar.max=total;bar.value=n}
  one('b',box).textContent=cancelling?'正在取消…':stage||'正在本机处理…';
  one('time',box).textContent=(valid?`${n}/${total} 次处理`:'')+
    (Number.isFinite(elapsed)?' · 已用 '+Math.floor(elapsed)+' 秒':'');
}
function unlock(changed=false){
  clearTimeout(pollTimer);progressVersion++;
  busy=false;job='';cancelling=false;unconfirmed=false;
  controls();floor(changed);pages();remember();
}
function apply(state){
  if(state.state==='running'){
    running(state);
    pollTimer=setTimeout(()=>poll(progressVersion),850);
    return;
  }
  if(state.state==='done'&&state.result?.seq===results.length+1){
    const r=state.result;
    results.push(r);answer.value='';
    page=pagesOf(r)[0]||page;
    unlock(true);status();return;
  }
  if(state.state==='cancelled'){
    unlock();status('已取消本次发言，保留草稿。');return;
  }
  if(state.state==='failed'){
    unlock();status(state.detail||'本次未能完成。草稿和会谈记录均已保留，可重新发言。',true);return;
  }
  checkHost();
}
function offline(error){
  unconfirmed=true;cancelling=false;controls();
  status(error+' 草稿已保留，请先确认本轮状态。',true);
  el('status').insertAdjacentHTML('beforeend',action('reconnect','重新连接'));
  el('reconnect').onclick=checkHost;
}
function expired(){
  clearTimeout(pollTimer);progressVersion++;
  busy=false;job='';unconfirmed=true;cancelling=false;controls();forget();
  el('send').disabled=true;el('mic').disabled=true;
  status('本场会谈已失效。可复制草稿、保存已有记录，再返回会前。',true);
  el('status').insertAdjacentHTML('beforeend',action('restart','离场回看'));
  el('restart').onclick=()=>review(true);
}
async function checkHost(){
  const version=++progressVersion;
  clearTimeout(pollTimer);busy=true;
  status('正在核对本场会谈记录…');controls();
  try {
    const state=await call('state/'+encodeURIComponent(session));
    if(version!==progressVersion)return;
    const advanced=state.results.length>results.length;
    results=state.results;
    if(advanced&&latest()?.answer===answer.value.trim()){
      answer.value='';page=pagesOf(latest())[0]||page;
    }
    if(advanced){pages()}
    if(state.job){
      job=state.job;unconfirmed=false;cancelling=false;controls();awaiting();remember();
      await poll(version);
    } else {
      unlock(advanced);
      status(advanced?'已从本机恢复本轮结果。':'服务恢复，未新增结果。可检查草稿后重新发言。');
    }
  } catch(e) {
    if(version!==progressVersion)return;
    if(e.code===410)expired();
    else offline(e.message);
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
  status('正在取消，等待本机确认…');
  try{
    const state=await call('cancel',{job});
    if(version===progressVersion)apply(state);
  }catch(e){
    if(version===progressVersion)checkHost();
  }
}
async function submit(e){
  e.preventDefault();
  if(!session||busy||dictation?.busy||unconfirmed||!answer.value.trim())return;
  if(answer.value.length>answer.maxLength){status('请把发言缩短至 1000 字以内。',true);return}
  if(!modelInfo()?.available){status('本地模型暂不可用，请检查模型设置。',true);return}
  busy=true;controls();remember();
  const version=++progressVersion;
  status('正在提交给 '+modelInfo().name+'…');
  try {
    const result=await call('turn',{session,model,seq:results.length+1,page,answer:answer.value.trim()});
    if(version!==progressVersion)return;
    if(!result.job){checkHost();return}
    job=result.job;remember();controls();awaiting();poll(version);
  } catch(e) {
    if(version!==progressVersion)return;
    if(e.code===410)expired();
    else if(!e.code||e.code===409)checkHost();
    else {unlock();status(e.message+' 草稿已保留。',true)}
  }
}

// The original on-device capture module talks only to the local speech route.
// Never opt in to a browser/cloud recognition fallback, never auto-submit.
function voice(){
  if(catalogue.speech&&window.ContraVoice){
    dictation=new window.ContraVoice({
      onState({state,message,recording}){
        if(state==='cancelled')answer.value=voiceBase;
        el('mic').innerHTML=recording?icon('stop')+'停止听写':icon('mic')+'听写';
        el('mic').setAttribute('aria-pressed',String(recording));
        const over=answer.value.length>answer.maxLength;
        status(over?'听写已超过 1000 字，请在发送前精简。':message,state==='error'||over);
        controls();remember();
      },
      onText(text){
        answer.value=voiceBase+text;answer.scrollTop=answer.scrollHeight;
      }
    });
  }
  el('mic').title=dictation?.supported?'本地普通话听写，内容可在发送前修改':'本地听写不可用，请使用键盘';
  el('mic').onclick=()=>{
    if(busy)return;
    if(!dictation?.supported){
      status('当前环境没有可用的本地听写，请使用键盘。',true);
      answer.focus();return;
    }
    if(dictation.recording){dictation.stop();return}
    voiceBase=answer.value;dictation.start();
  };
  el('discard').onclick=()=>dictation?.cancel();
}

async function init(){
  try {
    catalogue=await call('catalog');
    const old=recalled();
    let expiredUpload=false;
    if(old?.case?.startsWith('u-')){
      try{catalogue.cases.push(await call('material/'+encodeURIComponent(old.case)))}
      catch(e){
        if(e.code!==410)throw e;
        expiredUpload=true;forget();
      }
    }
    const seek=new URLSearchParams(location.search).get('case');
    const item=catalogue.cases.find(c=>c.id===(old?.case||seek))||catalogue.cases[0];
    el('case').innerHTML=catalogue.cases.map(c=>option(c.id,title(c.title),item.id)).join('');
    let snapshot;
    if(old?.session && old.case===item.id) {
      try{snapshot=await call('state/'+encodeURIComponent(old.session))}
      catch(e){if(e.code!==410)throw e}
    }
    selectModel(old?.model||catalogue.defaultModel);
    prepare(item,old?.case===item.id?old:{});
    voice();el('loading').hidden=true;
    if(expiredUpload){
      prepStatus('原材料已失效，请重新导入。'+(old.draft?'上次草稿可在这里复制。':''),true);
      if(old.draft){const t=document.createElement('textarea');t.value=old.draft;t.readOnly=true;el('intro-text').after(t)}
    }
    if(!old?.session||old.case!==item.id)return;
    session=old.session;goal=old.goal;purpose=old.purpose;
    page=old.page;spread=old.spread;answer.value=old.draft;
    if(!snapshot){
      enter();expired();return;
    }
    results=snapshot.results;
    if(old.pending&&old.seq<results.length&&latest()?.answer===answer.value.trim()){
      answer.value='';page=pagesOf(latest())[0]||page;
    }
    job=snapshot.job||'';busy=!!job;
    enter();remember();
    if(job){awaiting();poll(++progressVersion)}
    else if(old.pending&&old.seq===results.length)status('本次未新增会谈结果，保留此前草稿。');
  }catch(e){
    setup.hidden=true;meeting.hidden=true;
    el('loading').hidden=false;
    one('[role="status"]',el('loading')).textContent=e.message;
    el('reload').hidden=false;
  }
}

for(const tag of all('[data-icon]'))tag.innerHTML=icon(tag.dataset.icon);
el('reload').onclick=()=>location.reload();
el('case').onchange=e=>{
  // The sandbox belongs to this session, not to a particular seat preset.
  const next=catalogue.cases.find(c=>c.id===e.target.value);
  const custom=el('goal').value!==source.goal;
  prepare(next,{board,goal:custom?el('goal').value:next.goal,purpose:el('purpose').value});
};
el('highest').onchange=e=>{board.highest=e.target.value;showBoard()};
el('model-settings').onclick=settings;
el('preview').onclick=preview;
el('enlarge').onclick=enlarge;
el('import-file').onclick=()=>el('local-file').click();
el('local-file').onchange=e=>{const f=e.target.files[0];e.target.value='';if(f)upload(f)};
el('sample').onclick=()=>upload(null);
el('remove-file').onclick=removeFile;
el('start').onclick=start;
el('jump').onchange=e=>jump(+e.target.value);
el('prev').onclick=()=>jump(page-1);
el('next').onclick=()=>jump(page+1);
el('spread').onclick=()=>{spread=!spread;pages();remember()};
el('objective').onclick=objective;
el('history').onclick=()=>review();
el('decision').onclick=()=>modal('当前取舍',decision(latest()));
el('hint').onclick=()=>{
  const d=el('direction');d.hidden=!d.hidden;
  el('hint').setAttribute('aria-expanded',String(!d.hidden));
};
el('end').onclick=()=>review(true);
el('compose').onsubmit=submit;
el('cancel').onclick=cancel;
answer.oninput=()=>{
  if(!busy&&!dictation?.busy&&!unconfirmed)status();
  controls();remember();
};
answer.onkeydown=e=>{
  if((e.ctrlKey||e.metaKey)&&e.key==='Enter'&&!e.isComposing){
    e.preventDefault();
    if(!el('send').disabled)el('compose').requestSubmit();
  }
};
document.addEventListener('click',e=>{
  if(dictation?.busy&&e.target.closest('[data-id],#objective,#decision,#why,#modal')){
    dictation.cancel('打开详情前已关闭麦克风，恢复原草稿。');
  }
},true);
document.addEventListener('click',e=>{
  const b=e.target.closest('button');
  if(!b)return;
  if(b.dataset.act==='close')close();
  if(b.dataset.ref){
    if(b.classList.contains('page-art') && +b.dataset.ref===page){enlarge();return}
    if(dialog.open)close();
    jump(+b.dataset.ref);
    if(window.innerWidth<=760)el('original').scrollIntoView({block:'start'});
  }
  if(b.dataset.edit)editPerson(b.dataset.edit);
  if(b.dataset.id){
    if(session)describe(b.dataset.id);
    else editPerson(b.dataset.id);
  }
});
init();
