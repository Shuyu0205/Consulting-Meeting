// Profile aliases are server-issued. Only a confirmed target leaves this panel.
import {esc as h, icon} from './ui.js';
import {service,signature,roleOverride,assigned} from './route.js';

async function api(path,target,signal){
    const res=await fetch('/api/'+path,{method:'POST',mode:'same-origin',cache:'no-store',redirect:'error',signal,
        headers:{'X-Contra':'615','Content-Type':'application/json'},
        body:JSON.stringify(path==='probe'?{engine:target,confirmBilling:true}:target)});
    const data=await res.json();
    if(!res.ok)throw Error(data.detail||'模型服务没有返回有效结果。');
    return data;
}
const local = {provider:'demo',base:'',credential:'',model:''};
const modelId = /^[a-zA-Z0-9][a-zA-Z0-9:/._@-]{0,98}$/;
// A pasted credential must not become the model ID in a saved meeting.
const looksLikeKey = text => /^(?:sk-(?:(?:proj|admin|svcacct)-|[a-zA-Z0-9_-]{24})|bearer\s+|[A-Z_]+_API_KEY\s*=|https?:\/\/[^/]*@)|[?&](?:api[_-]?key|token)=/i.test(text.trim());
const keyWarning = '请在兼容服务的「独立 API Key」栏输入密钥。';
const baseOf = value => value.trim().replace(/\/$/,'');
const sameProfile = (a,b) => a.provider===b.provider && a.base===b.base && a.credential===b.credential;
const reportedId = (id,expected) => typeof id==='string' &&
  (id===expected||id.startsWith(expected)&&/^-\d{4}-\d{2}-\d{2}$/.test(id.slice(expected.length)));
const providers = [['openai','OpenAI'],['compatible','DeepSeek / 其他兼容服务']];
const stageName = ['会前准备','参会沙盘','正式会谈','离场复盘'];
const strokes = {
  reload:'M20 10a8 8 0 1 0-1 6 M20 4v6h-6',
  link:'M3 12h4l3-7 4 14 3-7h4'
};
const glyph = k => `<svg width="16" height="16" viewBox="0 0 24 24" stroke="currentColor" fill="none" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${strokes[k]}"/></svg>`;

// In-memory evidence of the last explicit probe. Never substitute it for a meeting call.
let lastProbe;

export function openSettings({cap,engine,last=null,pinned='',scope='',stage=0,active=false,busy=false,authorized=false,onCredentials,onApply,session=null,seat='',onScope}){
  if(document.getElementById('settings-dialog'))return;
  const dialog=document.createElement('dialog');
  dialog.id='settings-dialog';
  dialog.setAttribute('aria-labelledby','ms-title');
  const byId = id => dialog.querySelector('#'+id);
  const choices = () => [...dialog.querySelectorAll('[data-provider]')];
  const profiles = cap?.providers||[];
  const current = {...engine};
  // A probe only describes a past request. Discard it on a meeting or profile change.
  if(lastProbe&&(lastProbe.scope!==scope||lastProbe.signature!==signature(current)||!paired(current)?.configured))lastProbe=null;
  const live=!!(last?.live && last.actual);
  const wasLocal=last?.provider==='demo'||(!last&&active&&current.provider==='demo');
  const actual=live?last.actual:(wasLocal?'本地引导':'暂无记录');
  const actor=last?.seat&&session?.board.people.find(p=>p.id===last.seat);
  const actualSource=live?service(last)+(actor?' · '+actor.name:''):wasLocal?'仅本地处理':'尚无会谈推理结果';
  const actualTitle=live?(last.what?'最近调用 · '+last.what:'最近实际调用'):'最近实际调用';
  const individual=!!seat;
  const specific=individual&&roleOverride(session,seat);
  const outside=session?.engine.provider!=='demo';
  const roleOptions=session?.board.people.map(p=>{
    const explicit=roleOverride(session,p.id),m=assigned(session,p.id);
    return `<option value="${h(p.id)}" ${p.id===seat?'selected':''} ${outside?'':'disabled'}>${h(p.name||'未命名')} · ${h(p.title)}　${explicit?h(service(m)+' / '+m.model):'跟随默认'}</option>`
  }).join('');
  let provider=current.provider, submitting=false;
  let catalogue=null, listTask=null, probeTask=null;

  dialog.innerHTML=`
    <header class="ms-head">
      <div class="ms-heading">${icon('settings',20)}<h2 id="ms-title">模型设置</h2></div>
      <div class="ms-stage">${h(stageName[stage]||'会谈')}${busy?' · 请求处理中':''}</div>
      <button type="button" class="ms-close" aria-label="关闭设置" data-dismiss>${icon('close',19)}</button>
    </header>
    <div class="modbody ms-scroll">
      ${session?`<div class="ms-scope">
        <label for="ms-scope">应用于</label>
        <select id="ms-scope" ${busy?'disabled':''}><option value="">会议默认 · ${outside?h(session.engine.model):'本地引导'}</option>${roleOptions}</select>
        ${individual?`<button type="button" id="ms-inherit" ${specific?'':'disabled'}>${specific?'恢复跟随':'跟随默认'}</button>`:''}
       </div>
       <small class="ms-bound" id="ms-bound">${individual?'只更改本席。会议默认模型负责议题分析及未单独指定的席位。':outside?'可在上方选择单个席位。使用同一型号，各席仍独立阅读与判断。':'先应用外部模型，再按席位分配。全场使用本地引导时不作独立推理。'}</small>`:''}
      <div class="ms-route">
        <div><span>${h(actualTitle)}</span><strong id="ms-actual">${h(actual)}</strong><small>${h(actualSource)}</small></div>
        ${icon('right',18)}
        <div class="active-engine"><span id="ms-destination">下次请求</span><strong id="ms-target"></strong><small id="ms-service"></small></div>
      </div>
      <p class="ms-impact" id="ms-impact"></p>
      <fieldset id="ms-controls">
        <legend>服务商</legend>
        <div class="ms-options" role="radiogroup" aria-label="服务商">
         ${providers.map(([key,text])=>`<button type="button" role="radio" data-provider="${key}" data-act="engine:${key}" ${key==='demo'&&(active||individual)?'disabled title="本地引导仅可作为会前整场设置"':''}><i aria-hidden="true"></i>${text}</button>`).join('')}
        </div>
        <div id="ms-form"></div>
      </fieldset>
      <p id="operror" class="ms-error" role="alert" hidden></p>
    </div>
    <footer class="ms-foot">
      <span class="ms-privacy">${icon('lock',14)}<span id="ms-consent"></span></span>
      <button type="button" class="ms-cancel" data-dismiss data-act="close">取消</button>
      <button type="button" class="primary" id="apply-engine" data-act="apply-engine">应用设置</button>
    </footer>`;

  function read(){
    if(provider==='demo')return {...local};
    return {provider,base:baseOf(byId('api-base').value),credential:byId('api-alias').value,model:byId('api-model').value.trim()};
  }
  function paired(m){
    return profiles.find(p=>sameProfile(p,m));
  }
  function validate(action){
    if(busy||submitting)throw Error('当前请求尚未结束。');
    const m=read();
    if(m.provider==='demo'){
      if(active||individual)throw Error('本地引导仅限整场会前设置。');
      return m;
    }
    if(looksLikeKey(m.model)||looksLikeKey(m.base))throw Error(keyWarning);
    const profile=paired(m);
    if(!profile)throw Error('服务地址与凭证未配对。请在服务端绑定独立凭证，或选择已配对的服务。');
    if(!profile.configured)throw Error('此服务的凭证尚未就绪。请先完成绑定。');
    if(action==='catalogue')m.model='';
    else if(!modelId.test(m.model))throw Error('请选择模型或填写有效模型 ID。');
    return m;
  }
  function showError(message=''){
    const alert=byId('operror');
    alert.textContent=message;
    alert.hidden=!message;
    if(message)alert.scrollIntoView({block:'nearest'});
  }
  function showTarget(){
    const m=read(), external=provider!=='demo';
    const changed=signature(m)!==signature(current);
    const granted=typeof authorized==='function'?authorized():authorized;
    const pair=paired(m), draft=external&&!active&&pair&&!pair.configured;
    const locked=!changed&&live&&pinned===last.actual&&last.provider===m.provider&&last.base===m.base;
    byId('ms-target').textContent=external?(m.model||'请选择模型'):'本地引导';
    byId('ms-service').textContent=service(m)+(locked?' · 锁定上次快照':'');
    byId('ms-destination').dataset.pending=String(changed);
    byId('ms-destination').textContent=changed?'待应用 · '+(individual?'本席':'会议默认'):individual?'本席下次调用':session&&outside?'会议默认':'下次请求';
    byId('ms-impact').textContent=busy?'请求结束后可重新打开设置切换模型。':
      !external?(outside&&session&&Object.keys(session.seatModels||{}).length?'选用本地引导将移除已分配的席位模型。':'本地引导仅用于浏览材料、核注与整理意见。'):
      draft?'请先绑定此服务的独立凭证，再选择模型。':
      individual?'每席保留本人的会前判断和会中记忆。只在本席参与时调用，变更后全场需重新授权。':
      active&&current.provider==='demo'?'保留发言稿、原页和会议记录。切换后，在你明确授权前不会发送会谈材料。':
      active?'切换保留发言稿、原页和会议记录。下一次推理使用新模型，失败时不会自动改用其他模型。':
      '选用模型不会发送会谈内容。上方显示上次实际调用。可单独选择每席模型。';
    byId('ms-consent').textContent=!external?'仅在本地处理':draft?'尚未配置凭证':changed?'发送材料前须重新授权':granted?'本场外发已授权':'本场外发待授权';
    byId('apply-engine').textContent=busy?'请求处理中':!changed?(individual&&!specific?'固定本席模型':'完成'):!external?'使用本地引导':draft?'选择模型':active?'确认切换':'选用模型';
    byId('apply-engine').disabled=busy||submitting||!!probeTask;
    if(external){
      const state=byId('ms-pair');
      state.dataset.ok=String(!!pair?.configured);
      state.textContent=pair?.configured?'已配对':pair?'未配置':'未配对';
    }
  }
  function clearPending(){
    listTask?.abort();
    probeTask?.abort();
    listTask=probeTask=null;
  }
  function renderProvider(next){
    clearPending();
    showError();
    if(provider!==next)lastProbe=null;
    provider=next;
    catalogue=null;
    const buttons=choices();
    const tabStop=buttons.find(b=>!b.disabled&&b.dataset.provider===provider)||buttons.find(b=>!b.disabled);
    for(const button of buttons){
      const chosen=button.dataset.provider===provider;
      button.setAttribute('aria-checked',String(chosen));
      button.tabIndex=button===tabStop?0:-1;
    }
    if(provider==='demo'){
      byId('ms-form').innerHTML=`<div class="ms-local">${icon('slide',21)}<div><b>本地原页引导</b><p>可以翻页、记录意见、核对原文和导出复盘。需要客户追问和专业判断时，请选择外部模型。</p></div></div>`;
      showTarget();
      return;
    }
    const openai=provider==='openai';
    const options=profiles.filter(p=>p.provider===provider);
    const starting=provider===current.provider;
    // Do not silently replace an unavailable profile with a different configured one.
    const profile=starting?paired(current):options.find(p=>p.configured)||options[0];
    const base=starting?current.base:profile?.base||'';
    const model=starting?current.model:openai?cap.default||'':'';
    const hint=openai?'由本站服务端连接 OpenAI，密钥不会返回浏览器。':'DeepSeek 默认使用官方地址。其他服务请先改上方地址，再绑定该服务自己的密钥。每个域名独立加密保存一把，可替换或删除。';
    byId('ms-form').innerHTML=`
      <div class="ms-address">
        <label for="api-base">服务地址
          <input id="api-base" value="${h(base)}" ${openai?'readonly':''} placeholder="https://…/v1" type="url" spellcheck="false" autocomplete="off" maxlength="260">
        </label>
        <label for="api-alias"><span>服务端凭证 <small id="ms-pair"></small></span>
          <select id="api-alias"><option value="" disabled ${!profile?'selected':''}>请选择配对凭证</option>
          ${options.map(p=>`<option value="${h(p.credential)}" title="${h(p.base)}" ${profile===p?'selected':''}>${h(p.credential)}${p.configured?'':' · 未配置'}</option>`).join('')}</select>
        </label>
      </div>
      <details id="cred-note" ${!profile?.configured?'open':''}>
        <summary>${openai?"关于 OpenAI 连接":"管理独立 API Key"}</summary>
        <div>${hint}${openai?'':`
         <label for="vault-key">独立 API Key</label>
         <input id="vault-key" type="password" autocomplete="new-password" spellcheck="false" autocapitalize="none" placeholder="粘贴本服务的密钥，仅提交给本站保存">
         <section class="vault-actions"><button type="button" class="primary" id="vault-save">保存并获取模型</button>
         <button type="button" id="vault-delete">删除此凭证</button></section>`}</div>
      </details>
      <div class="ms-models">
        <div class="ms-row">
          <label for="model-list">可用模型</label>
          <button type="button" id="fetch-models" data-act="fetch-models">${glyph('reload')}<span>获取模型</span></button>
        </div>
        <div id="ms-picker">
          <input id="ms-search" type="search" autocomplete="off" spellcheck="false" aria-label="搜索已获取的模型" placeholder="搜索列表" hidden>
          <select id="model-list" disabled aria-describedby="list-info"><option value="">获取列表后选择，或在下方手填</option></select>
        </div>
        <small id="list-info" role="status">查询当前凭证可见的模型，推理可用性须单独测试。</small>
      </div>
      <div class="ms-model">
        <label for="api-model">模型 ID</label>
        <div class="ms-model-entry"><input id="api-model" value="${h(model)}" autocomplete="off" spellcheck="false" autocapitalize="none" placeholder="手填模型 ID" maxlength="99">
        <button type="button" class="secondary" id="probe" data-act="probe">${glyph('link')}<span>测试推理</span></button></div>
        <small id="probe-info" role="status"></small>
      </div>`;
    paintProbe();
    showTarget();
  }
  async function bindKey(remove){
    const target=read(),field=byId('vault-key');
    if(!field||busy||submitting)return;
    const base=target.base;
    if(!base.startsWith('https://')||looksLikeKey(base))throw Error('请先确认服务地址。');
    if(!remove&&!field.value.trim())throw Error('请粘贴此服务的独立密钥。');
    if(!window.confirm(remove?'删除 '+base+' 的密钥，并清除本场授权？':'密钥将仅用于 '+base+' 。保存会替换同域名旧密钥，清除本场授权，并查询模型列表。确认继续？'))return;
    clearPending();submitting=true;byId('ms-controls').disabled=true;
    try{
     const pending=api('credentials',remove?{base,remove}:{base,key:field.value.trim()});
     field.value='';
     const data=await pending;
     profiles.splice(0,profiles.length,...data.providers);
     onCredentials?.();
     lastProbe=null;
     renderProvider('compatible');
     const found=profiles.find(p=>p.base===base);
     if(found){
      byId('api-alias').value=found.credential;
      changeProfile(byId('api-alias'));
     }
     byId('list-info').textContent=remove?'已删除该凭证。':'已加密保存。';
    }finally{submitting=false;byId('ms-controls').disabled=busy;showTarget()}
    if(!remove)await discover();
  }
  function paintProbe(status='',error=false){
    const m=read();
    const same=lastProbe?.signature===signature(m)&&paired(m)?.configured;
    const drift=same&&pinned&&signature(m)===signature(current)&&lastProbe.actual!==pinned;
    const info=byId('probe-info');
    info.dataset.error=String(error||!!drift);
    info.textContent=status||(drift?'样例返回了不同快照 '+lastProbe.actual+'。本场仍锁定 '+pinned+'，如需更换请明确选择新 ID。':
      same?lastProbe.label:'尚未测试。仅手动确认后才发出一次可能计费的样例请求。');
    byId('probe').querySelector('span').textContent=probeTask?'取消等待':'测试推理';
  }
  function cancelProbe(){
    probeTask?.abort();
    probeTask=null;
    lastProbe=null;
    paintProbe('已取消等待，发出的测试请求仍可能计费。');
    showTarget();
  }
  function resetProbe(){
    if(probeTask)cancelProbe();
    else {lastProbe=null;paintProbe()}
  }
  function paintCatalogue(){
    const list=byId('model-list'),search=byId('ms-search'),info=byId('list-info');
    const ids=catalogue?.models||[];
    search.hidden=!ids.length;
    const filter=search.value.trim().toLowerCase();
    const matches=ids.filter(id=>id.toLowerCase().includes(filter));
    const model=read().model;
    const prefix=catalogue?.truncated?'已返回部分模型。':'';
    const label=matches.length?`选择模型 · ${matches.length} 个`:
      listTask?'正在查询模型…':filter?'没有匹配项':catalogue?'列表为空，可手填 ID':'获取列表后选择，或在下方手填';
    list.replaceChildren(new Option(label,''));
    for(const id of matches)list.add(new Option(id,id));
    list.disabled=!matches.length;
    if(matches.includes(model))list.value=model;
    info.textContent=listTask?'正在查询所选服务商…':!catalogue?'查询当前凭证可见的模型，推理可用性须单独测试。':
      !ids.length?'未发现可列出的模型，可手填 ID。':!matches.length?'没有匹配项。请换个关键词或手填 ID。':
      prefix+(model&&!ids.includes(model)?'当前 ID 不在返回列表中，保留手填内容。':'列表仅反映访问范围，推理可用性须单独测试。');
    byId('fetch-models').querySelector('span').textContent=listTask?'取消查询':catalogue?'刷新列表':'获取模型';
  }
  function changeProfile(source){
    showError();
    const base=byId('api-base'),alias=byId('api-alias');
    const options=profiles.filter(p=>p.provider===provider);
    if(byId('vault-key'))byId('vault-key').value='';
    if(source===alias)base.value=options.find(p=>p.credential===alias.value)?.base||'';
    else {
      const matches=options.filter(p=>p.base===baseOf(base.value));
      if(!matches.some(p=>p.credential===alias.value))alias.value=matches.length===1?matches[0].credential:'';
    }
    listTask?.abort();
    listTask=null;
    catalogue=null;
    byId('ms-search').value='';
    byId('api-model').value='';
    resetProbe();
    paintCatalogue();
    showTarget();
  }
  async function discover(){
    showError();
    if(listTask){
      listTask.abort();
      listTask=null;
      paintCatalogue();
      byId('list-info').textContent='已停止查询。';
      return;
    }
    const target=validate('catalogue');
    const task=listTask=new AbortController();
    byId('ms-search').value='';
    catalogue=null;
    paintCatalogue();
    const currentRequest=()=>dialog.open&&task===listTask&&sameProfile(target,read());
    try {
      const res=await api('models',target,task.signal);
      if(!currentRequest())return;
      if(!res||!sameProfile(target,res)||!Array.isArray(res.models)||res.models.some(id=>typeof id!=='string'||!modelId.test(id)||looksLikeKey(id)))
        throw Error('服务返回的模型目录与请求不匹配。');
      catalogue=res;
      listTask=null;
      paintCatalogue();
    }catch(e){
      if(!currentRequest())return;
      listTask=null;
      paintCatalogue();
      byId('list-info').textContent=e.message+(e.message.includes('手填')?'':' 可手填模型 ID。');
    }
  }
  async function probe(){
    showError();
    if(probeTask)return cancelProbe();
    const target=validate('probe');
    if(!window.confirm('将向 '+target.base+' 的 '+target.model+' 发送一次可能计费的样例推理。不会发送会谈内容。确认测试？'))return;
    const task=probeTask=new AbortController();
    lastProbe=null;
    paintProbe('仅使用样例，正在等待一次真实推理…');
    showTarget();
    const currentRequest=()=>dialog.open&&task===probeTask&&signature(target)===signature(read());
    try{
      const result=await api('probe',target,task.signal);
      if(!currentRequest())return;
      if(result.live!==true||result.provider!==target.provider||result.base!==target.base||
        result.requested!==target.model||!reportedId(result.actual,target.model))
        throw Error('实际服务或模型与测试请求不一致。');
      const duration=result.elapsedMs?' · '+(result.elapsedMs/1000).toFixed(1)+' 秒':'';
      const when=new Date().toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
      lastProbe={scope,signature:signature(target),actual:result.actual,label:'上次测试成功 · '+when+' · '+service(result)+' · '+result.actual+duration+'。再次测试可能计费。'};
      probeTask=null;
      paintProbe();
      showTarget();
    }catch(e){
      if(!currentRequest())return;
      probeTask=null;
      paintProbe('测试失败。'+e.message+' 未自动切换模型。',true);
      showTarget();
    }
  }
  function destroy(){
    clearPending();
    if(dialog.open)dialog.close();
    dialog.remove();
  }
  async function apply(inherit=false){
    if(probeTask||submitting||busy)return;
    showError();
    if(!inherit&&signature(read())===signature(current)&&(!individual||specific)){destroy();return}
    const target=inherit?null:validate('select');
    submitting=true;
    byId('ms-controls').disabled=true;
    if(byId('ms-scope'))byId('ms-scope').disabled=true;
    byId('apply-engine').disabled=true;
    try{
      await onApply(target);
      destroy();
    }catch(e){
      submitting=false;
      byId('ms-controls').disabled=false;
      if(byId('ms-scope'))byId('ms-scope').disabled=false;
      showTarget();
      showError(e.message||'没有完成切换，请重试。');
    }
  }
  function switchTo(key){
    if(provider===key||busy||submitting||(key==='demo'&&(active||individual)))return;
    renderProvider(key);
  }
  dialog.addEventListener('click',e=>{
    e.stopPropagation();
    if(submitting)return;
    const button=e.target.closest('button');
    if(e.target===dialog){
      const r=dialog.getBoundingClientRect();
      if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)destroy();
    }
    if(!button||button.disabled)return;
    if(button.hasAttribute('data-dismiss'))return destroy();
    if(button.id==='ms-inherit'&&specific)return apply(true).catch(e=>showError(e.message));
    if(button.dataset.provider)return switchTo(button.dataset.provider);
    const fn={'vault-save':()=>bindKey(false),'vault-delete':()=>bindKey(true),'fetch-models':discover,probe,'apply-engine':apply}[button.id];
    if(fn)fn().catch(err=>showError(err.message));
  });
  dialog.addEventListener('keydown',e=>{
    e.stopPropagation();
    const buttons=choices().filter(b=>!b.disabled);
    const currentButton=buttons.indexOf(e.target);
    if(currentButton===-1)return;
    const delta={ArrowLeft:-1,ArrowUp:-1,ArrowRight:1,ArrowDown:1}[e.key];
    if(!delta)return;
    e.preventDefault();
    const target=buttons[(currentButton+delta+buttons.length)%buttons.length];
    switchTo(target.dataset.provider);
    target.focus();
  });
  dialog.addEventListener('cancel',e=>{e.preventDefault();if(!submitting)destroy()});
  dialog.addEventListener('close',destroy,{once:true});
  dialog.addEventListener('input',e=>{
    e.stopPropagation();
    if(e.target.id==='vault-key')return;
    const rejected=e.target.matches('input')&&looksLikeKey(e.target.value);
    if(rejected)e.target.value='';
    if(e.target.id==='api-base'){changeProfile(e.target);byId('cred-note').open=true}
    else if(e.target.id==='ms-search')paintCatalogue();
    else if(e.target.id==='api-model'){
      showError();
      resetProbe();
      if(catalogue)paintCatalogue();
      showTarget();
    }
    if(rejected)showError(keyWarning);
  });
  dialog.addEventListener('change',e=>{
    e.stopPropagation();
    if(e.target.id==='ms-scope'&&!submitting){
      const id=e.target.value;
      if(id&&(!outside||!session.board.people.some(p=>p.id===id)))return;
      if(signature(read())!==signature(current)){
        e.target.value=seat;
        return showError('当前模型尚未应用。请先应用或取消，再切换设置对象。')
      }
      destroy();
      onScope(id);
      return
    }
    if(e.target.id==='api-alias')changeProfile(e.target);
    if(e.target.id==='model-list'&&e.target.value){
      showError();
      byId('api-model').value=e.target.value;
      resetProbe();
      showTarget();
      byId('list-info').textContent='已填入所选 ID，仍可手动修改。';
    }
  });
  renderProvider(provider);
  byId('ms-controls').disabled=busy;
  document.body.append(dialog);
  dialog.showModal();
  return destroy;
}
