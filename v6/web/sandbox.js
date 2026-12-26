/* Meeting setup. The map and the matrix share one board.
 * Nothing here sends data or persists a draft. Saving a named preset is explicit. */
const defaults = [
  ['scope','建设范围'], ['system','整体规划'], ['staffing','组织与分工'], ['value','投入与成效'], ['mandate','授权与后续安排']
].map(([id,title])=>({id,title}));
const powers = {approve:'批准', consent:'专业同意', advise:'建议', inform:'知悉'};
const influence = {1:'参考',2:'重要',3:'关键'};
const support = ['明确反对','质疑','中立','倾向支持','主动支持'];
const kinds = ['协同','汇报','制衡','依赖'];
const limits = {name:24,title:40,background:160,interests:160,concerns:160,boundary:160,note:120};
const LOCAL = 'contra.expense61.presets.1';
const h = v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
const copy = v => JSON.parse(JSON.stringify(v));
const perTopic = values => Object.fromEntries(defaults.map(({id},i)=>[id,values[i]]));
const titleOf = p => p?.name.trim() || '新参会人';
const keyOk = k=>typeof k==='string' && /^[a-zA-Z0-9_-]{1,48}$/.test(k) && !['__proto__','prototype','constructor'].includes(k);
const stance = v=>support[Number(v)+2]||'中立';
const tone = v=>v>0?'for':v<0?'against':'open';
const avatar = p=>'<i aria-hidden="true" class="sd-initial">'+h(Array.from(p?.name.trim()||'新')[0])+'</i>';
const getOption = (value,label,active)=>'<option value="'+h(value)+'"'+(String(value)===String(active)?' selected':'')+'>'+h(label)+'</option>';
const choices = (opts,val)=>Object.entries(opts).map(([id,label])=>getOption(id,label,val)).join('');
const label = (value)=>'aria-label="'+h(value)+'" title="'+h(value)+'"';
const button = (action,html,attrs='',cls='')=>'<button type="button" data-sd="'+action+'" class="'+cls+'" '+attrs+'>'+html+'</button>';
const pickState = value=>'aria-pressed="'+Boolean(value)+'"';
const personIcon = {
  plus:'M12 5v14M5 12h14', back:'M20 12H4m7-7-7 7 7 7', next:'M4 12h16m-7-7 7 7-7 7',
  remove:'M4 6h16M9 6V3h6v3m-9 0 1 15h10l1-15m-8 4v7m4-7v7',
  graph:'M12 8v4M5 16v-4h14v4M9 3h6v5H9zM2 16h6v5H2zM16 16h6v5h-6z',
  grid:'M3 4h18v16H3zM3 10h18M3 15h18M10 4v16M16 4v16', down:'m6 9 6 6 6-6',
  close:'m6 6 12 12m0-12L6 18', save:'M6 3h12v18l-6-4-6 4zM9 8h6M12 5v6',
  presets:'M3 6h7l2 2h9v12H3zM3 6V4h7l2 2h7', arrow:'m9 6 6 6-6 6',
  group:'M3 20v-1a6 6 0 0 1 12 0v1M9 11a4 4 0 1 1 0-8 4 4 0 0 1 0 8M16 4a4 4 0 0 1 0 7m2 3a6 6 0 0 1 3 5v1',
  person:'M4 20a8 7 0 0 1 16 0M12 11a4 4 0 1 1 0-8 4 4 0 0 1 0 8',
  check:'m4 13 5 5L20 6', link:'M10 13a5 5 0 0 0 7 .3l3-3a5 5 0 0 0-7-7l-2 2M14 11a5 5 0 0 0-7-.3l-3 3a5 5 0 0 0 7 7l2-2',
  move:'M3 7h18l-5-5M21 17H3l5 5', warn:'M12 9v4m0 4h.01M12 3 2 21h20z', undo:'M4 4v7h7m-7 0a9 8 0 1 1 4 9',
  edit:'M13 6l5 5M3 21l5-1L21 7l-4-4L4 16z', pen:'M9 5H4v15h15v-5M9 15l1-4 9-9 3 3-9 9z'
};
const icon=(k,n=17)=>'<svg aria-hidden="true" width="'+n+'" height="'+n+'" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round" viewBox="0 0 24 24"><path d="'+personIcon[k]+'"/></svg>';

export function presetBoard(index=0) {
  const review = Number(index)===1;
  return {
    highest: review?'':'president',
    people:[
      {id:'president',name:'陆衡',title:'总裁',background:'曾任东厂厂长，负责两厂合并经营与售后服务承诺。',interests:'希望把共享带来的改善落实到集团整体成本和经营效率上。',concerns:'售后不能因为等报销耽误派工。两厂还要确认工时，算上留在厂里的活，值不值得移交？',boundary:review?'本次只汇总专业意见，试点与投资均需另报。':'可在授权内定试点范围，正式移交和新增投资须单独审议。',focus:['scope','value','mandate'],support:review?-1:0,powers:perTopic(Array(5).fill(review?'advise':'approve')),influence:perTopic([3,2,2,3,3])},
      {id:'cfo',name:'林澄',title:'首席财务官',background:'从核算和财务运营起步，负责过集团月结提速。',interests:'支持先把差旅审核收进一个池。希望在月结前核清跨厂分摊与借款余额。',concerns:'怕补审吃掉高峰容量，也担心核定金额变了，借款仍按原单冲销。',boundary:'对核算口径和交接条件提出专业意见，无权单独调整编制或批准投资。',focus:['scope','staffing','value'],support:review?0:2,powers:perTopic(['consent','advise','consent','consent','advise']),influence:perTopic([3,2,3,3,2])},
      {id:'cto',name:'周屿',title:'首席技术官',background:'负责现有费控、ERP 与司库整合，曾处理付款结果延迟造成的重复催办。',interests:'保留有效的记账通路，把投资留给现有平台确实做不到的事。',concerns:'工作池能管派单，但补不了上游缺失的工时版本和付款结果。什么缺口值得单独建系统？',boundary:'可对系统复用和接入条件给出专业意见，无权改变财务授权。',focus:['system','mandate'],support:review?1:-1,powers:perTopic(['advise','consent','advise','advise','advise']),influence:perTopic([2,3,1,2,2])},
      {id:'service',name:'唐乔',title:'售后服务总监',background:'负责两厂现场服务派工，跨厂维修常由同一名工程师完成。',interests:'一次交齐材料，工时有争议由两厂协调，不把往返催办留给一线。',concerns:'工程师在外垫着钱。两厂分摊谈不拢或者住宿超标时，员工看得到进度吗？等待算谁的时间？',boundary:'对两厂服务工时认定与业务接收条件提出意见。不能批准政策外住宿、资金支付或新增编制。',focus:['scope','mandate'],support:0,powers:perTopic(['advise','advise','inform','advise','consent']),influence:perTopic([3,2,1,2,3])}
    ],
    relations:[
      {from:'service',to:'cfo',type:'协同',note:'共同核实退补时长与工时分歧，不让中心时效掩盖员工等待。'},
      {from:'cfo',to:'president',type:'汇报',note:'财务牵头报送试点成效，需说明中心和属地合计投入。'},
      {from:'cto',to:'president',type:'汇报',note:'技术条线独立说明复用空间和新增投入。'},
      {from:'cfo',to:'cto',type:review?'协同':'制衡',note:review?'共同验证原有通路能否满足试点需要。':'财务要求尽快试行，技术希望在追加投资前先说明现有通路的缺口。'}
    ]
  };
}

// Newly uploaded material starts without facts, identities or case assumptions
// from the example. Each office is a suggested remit, editable before the meeting.
export function planningBoard(index=0){
 const review=Number(index)===1;
 const keys=['president','cfo','cto','service'];
 const focus=[['scope','value','mandate'],['value','staffing','scope'],['system','mandate'],['scope','staffing']];
 const influence=[[3,2,2,3,3],[3,2,3,3,2],[2,3,1,2,2],[3,1,3,2,1]];
 const people=keys.map((id,i)=>({id,focus:focus[i],support:(review?[-1,0,1,0]:[0,2,-1,0])[i],
    powers:perTopic(Array(5).fill(i===0&&!review?'approve':'advise')),influence:perTopic(influence[i])}));
 const relations=[[3,1,'协同'],[1,0,'汇报'],[2,0,'汇报'],[1,2,'协同']].map(([i,j,type])=>({from:keys[i],to:keys[j],type}));
 const b={highest:review?'':'president',people,relations};
 const initial=[
   ['总经理','经营决策负责人','统筹经营表现与资源分配。','希望投入能改变业务结果。','为什么现在值得投入，哪些结果会改变下一阶段的决定？'],
   ['财务负责人','财务负责人','统筹财务、内控与资源安排。','希望收益和控制边界可以复核。','新增的属地工作和过渡成本是否会抵消收益？'],
   ['信息负责人','信息负责人','负责系统规划与投资复用。','希望优先复用现有能力。','现有平台的缺口会怎样限制试点，新增投入有什么依据？'],
   ['业务负责人','业务负责人','对一线客户和业务连续性负责。','希望组织调整也能改善业务体验。','集中后仍要留在前线的工作，如何影响承诺的成效？']
 ];
 b.people.forEach((p,i)=>{
   const [name,title,background,interests,concerns]=initial[i];
   Object.assign(p,{name,title,background,interests,concerns});
 });
 b.people[0].boundary=index?'收集各方意见，另行报审。':'按本次授权审议资源安排。';
 b.people[1].boundary='提出财务意见，核实管理成效。';
 b.people[2].boundary='判断现有能力与规划的衔接，提供专业意见。';
 b.relations[3].note='共同评估现有能力和投资需求。';
 b.people[3].boundary='代表一线说明业务影响和采用条件，无单独审批权限。';
 b.relations[0].note='共同核算业务变化和保留在一线的工作。';
 b.relations[1].note='汇报预期收益与集团整体资源影响。';
 b.relations[2].note='说明可复用能力与新增建设的必要性。';
 return b
}

function issue(b,t) {
  const people=b?.people;
  if (!Array.isArray(people)||people.length<2||people.length>8) return {msg:'请设置 2 至 8 位参会人。'};
  const ids=new Set();
  for (const p of people) {
    if (!keyOk(p?.id)||ids.has(p.id)) return {msg:'人员标识无法区分，请重新选择预设。'};
    ids.add(p.id);
    const id=p.id;
    if (typeof p.name!=='string'||!p.name.trim()) return {id,field:'name',msg:'请填写参会人姓名或代称。'};
    for (const [field,name] of [['title','职务'],['concerns','项目顾虑']]) {
      if (typeof p[field]!=='string'||!p[field].trim()) return {id,field,msg:'请填写'+titleOf(p)+'的'+name+'。'};
    }
    for (const k of ['name','title','background','interests','concerns','boundary']) {
      if (p[k]!=null&&(typeof p[k]!=='string'||p[k].length>limits[k])) return {id,field:k,tab:k==='boundary'?'power':'profile',msg:titleOf(p)+'的资料超出栏位限制，请缩短。'};
    }
    if (!Number.isInteger(p.support)||Math.abs(p.support)>2) return {id,msg:'请设置'+titleOf(p)+'的初始立场。'};
    if (!Array.isArray(p.focus)||!p.focus.length||p.focus.length>t.length||p.focus.some(k=>!t.some(x=>x.id===k))) return {id,tab:'power',field:'focus',msg:'请为'+titleOf(p)+'至少选择一个关注议题。'};
    for(const {id:k,title} of t){
      if (typeof p.powers?.[k]!=='string'||!Object.hasOwn(powers,p.powers[k])||!Number.isInteger(p.influence?.[k])||!(p.influence[k] in influence)) return {id,tab:'power',msg:'请补齐'+titleOf(p)+'在“'+title+'”的权限和影响力。'};
    }
  }
  if (b.highest!==''&&!ids.has(b.highest)) return {msg:'请重新选择最高决策人。'};
  if (!Array.isArray(b.relations)||b.relations.length>56||b.relations.some(r=>!r||r.from===r.to||!ids.has(r.from)||!ids.has(r.to)||typeof r.type!=='string'||!r.type.trim()||r.type.length>24||typeof(r.note??'')!=='string'||r.note?.length>limits.note)) return {msg:'存在无效工作关系，请重新设置关联人。'};
  return null;
}

export function validateBoard(board,topics=defaults) {
  return issue(board,topics)?.msg||'';
}

const basePresets=[
  ['经营班子审议','总裁有批准权。财务主动支持，技术对新增投入持质疑态度。'],
  ['跨部门预审','最终决策人在场外。技术倾向支持，财务中立，总裁持质疑态度。']
];

const fieldText=[
  ['background','专业背景','过往职责、相关项目经历'],
  ['interests','项目利益','这项工作能给本部门或公司带来什么'],
  ['concerns','项目顾虑','最担心哪项代价、风险或承诺'],
];
const field=(p,[key,name,hint])=>'<label class="sd-field"><span>'+name+(['name','title','concerns'].includes(key)?'<i aria-hidden="true">*</i>':'')+'</span>'+
  (['name','title'].includes(key)?'<input value="'+h(p[key])+'"':'<textarea rows="2"')+
  ' data-field="'+key+'" aria-label="'+name+'" maxlength="'+limits[key]+'" placeholder="'+hint+'" '+(['name','title','concerns'].includes(key)?'required':'')+' autocomplete="off">'+
  (['name','title'].includes(key)?'':h(p[key])+'</textarea>')+'</label>';

function roleNode(p,t,active,highest){
  return button('person',avatar(p)+'<span class="sd-who"><b>'+h(titleOf(p))+'</b><small>'+h(p.title||'待填写职务')+'</small></span>'+
    '<span class="sd-role-meta"><span class="sd-power sd-'+h(p.powers[t])+'">'+h(powers[p.powers[t]])+'</span><em class="sd-stance sd-'+tone(p.support)+'">'+stance(p.support)+'</em></span>',
    'data-pid="'+h(p.id)+'" '+pickState(active)+' '+label([titleOf(p),p.title,highest?'最高决策人':'',powers[p.powers[t]],influence[p.influence[t]]+'意见',stance(p.support)].filter(Boolean).join(' · ')),
    'sd-person'+(highest?' sd-chief':''));
}
function gridSeat(p,t,selected,topic){
  const level=p.powers[t.id];
  return button('cell','<strong>'+powers[level]+'</strong><small>'+influence[p.influence[t.id]]+'</small>',
    'data-pid="'+h(p.id)+'" data-topic="'+h(t.id)+'" '+pickState(selected&&t.id===topic)+' '+label(titleOf(p)+'的'+t.title+'，'+powers[level]+'，'+influence[p.influence[t.id]]+'意见'),
    'sd-cell sd-'+h(level));
}
function boardSummary(board,topic){
  const list=power=>board.people.filter(p=>p.powers[topic]===power).map(titleOf);
  const owners=list('approve'),co=list('consent'),hasOwner=owners.length>0;
  const senior=board.people.find(p=>p.id===board.highest);
  const text=hasOwner ? '需'+owners.join('、')+(owners.length>1?'联批':'批准') :
    senior?'本项需上提，由'+titleOf(senior)+'转呈':'需上提场外审批';
  return '<div class="sd-outcome '+(!hasOwner?'sd-missing':'')+'">'+icon(hasOwner?'graph':'warn',19)+'<div><b>'+h(text)+'</b><span>'+h(co.length?'还需'+co.join('、')+'专业同意':'本项未设专业同意要求')+'</span></div>'+button('editPower','调整权责'+icon('arrow',14),'','sd-minor')+'</div>';
}
function layoutRows(people,active,highest,compact) {
  const count=people.length;
  const arranged=[...people];
  const key=count>4?active:highest;
  const i=arranged.findIndex(p=>p.id===key);
  if(i>0) arranged.unshift(arranged.splice(i,1)[0]);
  if(compact && count>3) return arranged.map(p=>[p]);
  if(count===2)return [arranged];
  if(count===3)return [[arranged[0]],arranged.slice(1)];
  if(count===4)return [arranged.slice(0,2),arranged.slice(2)];
  const pivot=arranged.shift();
  const n=Math.ceil(arranged.length/2);
  return [arranged.slice(0,n),[pivot],arranged.slice(n)];
}

// Lines use the actual displayed node bounds, not fixed screen coordinates.
function paintLinks(map,board,active) {
  const layer=map.querySelector('.sd-edges');
  if (!layer) return;
  const frame=map.getBoundingClientRect();
  if(!frame.width || !frame.height || map.classList.contains('sd-list'))return;
  const rects = new Map([...map.querySelectorAll('.sd-person')].map(el=>{
    const r=el.getBoundingClientRect();
    return [el.dataset.pid,{x:r.left-frame.left+r.width/2,y:r.top-frame.top+r.height/2,hw:r.width/2,hh:r.height/2}];
  }));
  const segments=[],labels=[],centers=[];
  const dense=board.people.length>4 || board.relations.length>4;
  board.relations.forEach((r,i)=>{
    const selected=active===r.from||active===r.to;
    if(dense&&!selected)return;
    const a=rects.get(r.from), b=rects.get(r.to);
    if(!a||!b)return;
    const dx=b.x-a.x,dy=b.y-a.y,len=Math.hypot(dx,dy);
    if(!len)return;
    const xx=dx/len, yy=dy/len;
    const edge=n=>Math.min(n.hw/Math.abs(xx||1e-6),n.hh/Math.abs(yy||1e-6));
    const x1=a.x+xx*(edge(a)+4), y1=a.y+yy*(edge(a)+4);
    const x2=b.x-xx*(edge(b)+4), y2=b.y-yy*(edge(b)+4);
    const dist=Math.max(0,len-edge(a)-edge(b)-8);
    let midX=(x1+x2)/2,midY=(y1+y2)/2;
    const width= Math.min(Array.from(r.type).length,5)*13+22;
    const bend= Math.abs(dy)<2 && dist<width ? (a.y<frame.height/2 ? -1:1) * (a.hh+21):0;
    let path='M'+x1+' '+y1+' L'+x2+' '+y2;
    if (bend) {
      const from=a.x+xx*(a.hw-26),to=b.x-xx*(b.hw-26);
      const sy=a.y+Math.sign(bend)*(a.hh+3);
      midY=a.y+bend;
      path='M'+from+' '+sy+' Q'+from+' '+midY+' '+(from+xx*16)+' '+midY+' L'+(to-xx*16)+' '+midY+' Q'+to+' '+midY+' '+to+' '+sy;
    }
    const color=selected?'#7fa99f':'#a5bab4';
    const arrow=r.type==='汇报'||r.type==='依赖';
    segments.push('<path d="'+path+'" stroke="'+color+'" '+(r.type==='制衡'||r.type==='协同'?'stroke-dasharray="5 4"':'')+'/>');
    if(arrow&&bend){
      const end=b.x-xx*(b.hw-26),y=a.y+Math.sign(bend)*(a.hh+3);
      segments.push('<path d="M'+(end-4)+' '+(y+Math.sign(bend)*6)+' L'+end+' '+y+' L'+(end+4)+' '+(y+Math.sign(bend)*6)+'" stroke="'+color+'"/>');
    }else if(arrow){
      segments.push('<path d="M'+(x2-xx*6-yy*4)+' '+(y2-yy*6+xx*4)+' L'+x2+' '+y2+' L'+(x2-xx*6+yy*4)+' '+(y2-yy*6-xx*4)+'" stroke="'+color+'"/>');
    }
    const noSpace=centers.some(([x,y])=>Math.abs(x-midX)<width+3 && Math.abs(y-midY)<25)||[...rects.values()].some(c=>Math.abs(c.x-midX)<c.hw+width*.46 && Math.abs(c.y-midY)<c.hh+10);
    if(noSpace||midY<11||midY>frame.height-11)return;
    centers.push([midX,midY]);
    const from=board.people.find(p=>p.id===r.from);
    const to=board.people.find(p=>p.id===r.to);
    const desc=titleOf(from)+(arrow?' → ':' 与 ')+titleOf(to)+' · '+r.type+' '+(r.note||'');
    labels.push(button('relation',h(r.type),'data-rel="'+i+'" style="left:'+midX.toFixed(2)+'px;top:'+midY.toFixed(2)+'px" '+label(desc),'sd-link'+(selected?' is-on':'')));
  });
  layer.innerHTML='<svg viewBox="0 0 '+frame.width+' '+frame.height+'" fill="none" stroke-width="1.4" stroke-linecap="round" aria-hidden="true">'+segments.join('')+'</svg>'+labels.join('');
}

function readLocal(topics){
  const saved=JSON.parse(localStorage.getItem(LOCAL)||'[]');
  if(!Array.isArray(saved))throw Error('Unexpected saved preset format');
  return saved.filter(x=>x&&typeof x.name==='string'&&x.name.trim().length&&x.name.length<=40&&!validateBoard(x.board,topics));
}
function setLocal(value){
  localStorage.setItem(LOCAL,JSON.stringify(value));
}
function nextId(people){
  let n=1;
  while(people.some(p=>p.id==='guest_'+n))n++;
  return 'guest_'+n;
}

export function mountSandbox(root,{boardPresets=null,presetLabels=null,board=planningBoard(),topics=defaults,discussion,goal,choice=()=>'',onBack=()=>{},onNext=()=>{},onChange=()=>{}}={}) {
  const presets=presetLabels||basePresets;
  const abort=new AbortController(), events={signal:abort.signal};
  const host=document.createElement('section');
  host.className='sd-root';
  host.setAttribute('aria-label','参会人沙盘');
  root.replaceChildren(host);
  const $=s=>host.querySelector(s);
  const small=()=>window.matchMedia('(max-width: 940px)').matches;
  const snapshot=()=>copy(state);
  const found=id=>state.people.find(p=>p.id===id);
  const who=()=>found(selected);
  const topicTitle=()=>topics.find(t=>t.id===topic)?.title||'';
  let state=copy(board), selected=state.highest||state.people[0].id;
  const inRoom=topics.filter(t=>!discussion||discussion.includes(t.id));
  const summary=goal||'设定各方的初始立场及决策边界。会中立场可随讨论变化。';
  const tabName=t=>h(t.title)+(inRoom.includes(t)?'':'<small class="sd-extra">备选</small>');
  let view='map',tab='profile',topic=(inRoom[0]||topics[0]).id;
  let undone=null,compact=false,busy=false,reveal=false,activeLink=-1;
  let pendingDelete=null;
  host.innerHTML='<header class="sd-head"><div class="sd-heading">'+
    button('back',icon('back',19),label('返回会前准备'),'sd-round')+
    '<div><h1>参会人沙盘</h1><p title="'+h(summary)+'">'+h(summary)+'</p></div></div>'+
    '<div class="sd-actions">'+button('presets',icon('presets')+'场景预设'+icon('down',14),'aria-haspopup="dialog"','sd-outline')+
    button('save',icon('save')+'存为预设','aria-haspopup="dialog"','sd-outline')+
    button('next','进入会议'+icon('next',18),'id="enterMeeting"','sd-go')+
    '</div></header>'+
    '<div class="sd-message" aria-live="polite" hidden></div>'+
    '<div class="sd-grid"><section class="sd-board" aria-label="决策关系与权责">'+
    '<div class="sd-nav"></div><div class="sd-board-body"></div><div class="sd-high"></div>'+
    '</section><section class="sd-detail" aria-label="当前参会人资料"></section></div>'+
    '<div class="sd-mobile"><span></span></div>'+
    '<dialog class="sd-dialog" aria-label="沙盘设置"></dialog>';
  const dialog=$('.sd-dialog');
  const enterButton=$('#enterMeeting');
  const mobileScreen=window.matchMedia('(max-width: 940px)');
  const moveNext=()=>$(mobileScreen.matches?'.sd-mobile':'.sd-actions').appendChild(enterButton);
  mobileScreen.addEventListener('change',moveNext,events);
  moveNext();
  const setMessage=(message='',undo=false)=>{
    const target=$('.sd-message');
    target.hidden=!message;
    target.innerHTML='<span>'+h(message)+'</span>'+(undo?button('undo',icon('undo',15)+'撤销','','sd-minor'):'')+button('dismiss',icon('close'),label('关闭提示'),'sd-minor');
  };
  const detailTop=()=>{
    if(small())$('.sd-detail').scrollIntoView({block:'start'});
  };
  const refresh = (commit=false,reset=false)=>{
    const problem=issue(state,topics);
    const el=$('.sd-feedback');
    el.hidden=!problem||!reveal;
    el.textContent=problem?.msg||'';
    const mobile=$('.sd-mobile span');
    mobile.textContent=problem&&reveal?problem.msg:state.people.length+' 位参会人 · '+inRoom.length+' 项议题';
    mobile.classList.toggle('is-error',!!problem&&reveal);
    host.querySelectorAll('[aria-invalid=true]').forEach(e=>e.removeAttribute('aria-invalid'));
    if(problem?.id===selected&&reveal){
      const field=problem.field==='focus'?$('.sd-focus'):$('[data-field="'+problem.field+'"]');
      field?.setAttribute('aria-invalid','true');
    }
    if(commit)onChange(snapshot(),reset);
  };
  const commit=(preserve=false,reset=false)=>{
    if(!preserve){undone=null;setMessage();}
    refresh(true,reset);
  };
  function stopForIssue(){
    const problem=issue(state,topics);
    if(!problem)return false;
    if(problem.id)selected=problem.id;
    tab=problem.tab||'profile';
    reveal=true;
    render();
    const field=$('[data-field="'+problem.field+'"]')||$('.sd-detail [data-sd="focus"]')||$('.sd-feedback');
    field.scrollIntoView({block:'center'});
    field.focus({preventScroll:true});
    return true;
  }
  function renderNav(){
    const n=state.people.length;
    $('.sd-nav').innerHTML='<div class="sd-tabs" aria-label="查看方式">'+
      button('map',icon('graph')+'决策关系',pickState(view==='map'))+
      button('table',icon('grid')+'权责一览',pickState(view==='table'))+
      '</div>'+button('add',icon('plus',16)+'添加参会人','data-count="'+n+'" '+(n>=8?'disabled title="最多 8 位参会人"':''),'sd-minor sd-add');
  }
  function renderHighest(){
    const top=found(state.highest),canApprove=state.people.some(p=>p.powers[topic]==='approve');
    const guidance=top
      ? (top.powers[topic]==='approve'?'有本项批准权。初始立场不代表决议。'
        :canApprove?'最高决策人无本项批准权，按专项授权审议。':'本项未获授权，最高决策人只能转呈。')
      :canApprove?'本项可由场内获授权者审议。':'场内只能形成建议，需提请场外审批。';
    $('.sd-high').innerHTML='<div><label for="sd-highest">最高决策人</label><small>'+guidance+'</small></div>'+
      '<select id="sd-highest" data-highest aria-label="最高决策人">'+getOption('','场外决策人',state.highest)+
      state.people.map(p=>getOption(p.id,titleOf(p)+' · '+(p.title||'待填写职务'),state.highest)).join('')+'</select>';
  }
  function renderBoard(){
    const content=$('.sd-board-body');
    const scroll=content.querySelector('.sd-matrix')?.scrollLeft||0;
    const vScroll=content.querySelector('.sd-list')?.scrollTop||0;
    compact=content.getBoundingClientRect().width<525;
    const count=state.people.length;
    let body='';
    if(view==='map'){
      const rows=layoutRows(state.people,selected,state.highest,compact);
      const list=compact&&count>3;
      const max=Math.max(...rows.map(r=>r.length));
      body='<div class="sd-issue" aria-label="查看议题">'+topics.map(t=>button('topic',tabName(t),pickState(t.id===topic)+' data-topic="'+h(t.id)+'"')).join('')+'</div>'+
        '<div class="sd-map sd-cols-'+max+(list?' sd-list':'')+'" data-size="'+rows.length+'">'+
        '<div class="sd-edges"></div>'+rows.map(row=>'<div class="sd-nrow">'+row.map(p=>roleNode(p,topic,p.id===selected,p.id===state.highest)).join('')+'</div>').join('')+'</div>';
      if(list&&state.relations.length){
        body+='<div class="sd-relations" aria-label="席位关系">'+state.relations.map((edge,i)=>{
          const caption=titleOf(found(edge.from))+' '+edge.type+' '+titleOf(found(edge.to));
          return button('relation',h(caption),'data-rel="'+i+'" '+label(caption),'sd-mobile-link')
        }).join('')+'</div>';
      }
      const edges=state.relations.filter(r=>r.from===selected||r.to===selected);
      const edge=edges.find(r=>r===state.relations[activeLink])||edges.find(r=>r.type==='制衡')||edges[0];
      const direction=edge&&['依赖','汇报'].includes(edge.type)?' → ':' · ';
      const show=edge?'<strong>'+h(titleOf(found(edge.from)))+direction+h(titleOf(found(edge.to)))+'　'+h(edge.type)+'</strong><span>'+h(edge.note||'补充这段关系对项目的影响')+'</span>':'<span>为'+h(titleOf(who()))+'设置与其他参会人的工作关系</span>';
      body+=button('worklinks',icon('link',16)+'<div>'+show+'</div>'+icon('arrow',14),'','sd-context');
    }else{
      body='<div class="sd-matrix"><table><thead><tr><th scope="col">参会人</th>'+topics.map(t=>'<th scope="col">'+button('topic',tabName(t),'data-topic="'+h(t.id)+'" '+pickState(t.id===topic))+'</th>').join('')+'</tr></thead><tbody>'+
        state.people.map(p=>'<tr><th scope="row">'+button('person','<b>'+h(titleOf(p))+'</b><small class="sd-stance sd-'+tone(p.support)+'">'+stance(p.support)+'</small>','data-pid="'+h(p.id)+'" '+pickState(p.id===selected))+'</th>'+
          topics.map(t=>'<td>'+gridSeat(p,t,p.id===selected,topic)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>'+
          '<p class="sd-help">选择单元格可修改权限或影响力。多位批准人为联批，无人有批准权时需上提。</p>';
    }
    content.innerHTML=body+'<div class="sd-decision"><small>'+h(topicTitle())+'</small>'+boardSummary(state,topic)+'</div>';
    const map=$('.sd-map');
    if(map){
      paintLinks(map,state,selected);
      if(map.classList.contains('sd-list')){
        map.scrollTop=vScroll;
        const active=map.querySelector('[aria-pressed=true]');
        if(active&&active.offsetTop<map.scrollTop)map.scrollTop=active.offsetTop-8;
        if(active&&active.offsetTop+active.offsetHeight>map.scrollTop+map.clientHeight)map.scrollTop=active.offsetTop+active.offsetHeight-map.clientHeight+8;
      }
    }
    if(view==='table')$('.sd-matrix').scrollLeft=scroll;
    renderHighest();
  }

  function profile(p){
    return '<div class="sd-pair">'+field(p,['name','姓名或代称','如 林澄'])+field(p,['title','职务','如 首席财务官'])+'</div>'+
      '<div class="sd-field"><span>初始立场</span><div class="sd-levels" role="group" aria-label="初始立场">'+support.map((s,i)=>button('level',s,'data-value="'+(i-2)+'" '+pickState(p.support===i-2),'sd-'+tone(i-2))).join('')+'</div></div>'+
      choice(p.id)+fieldText.map(d=>field(p,d)).join('')+
      button('editPower','设置关注议题与权责'+icon('arrow',14),'','sd-minor sd-profile-more');
  }
  function policy(p){
    return '<div class="sd-field"><span>关注议题<i aria-hidden="true">*</i><small>可多选</small></span><div class="sd-focus" role="group" aria-label="关注议题">'+
      topics.map(t=>button('focus',(p.focus.includes(t.id)?icon('check',14):'')+h(t.title),'data-topic="'+h(t.id)+'" '+pickState(p.focus.includes(t.id)))).join('')+'</div></div>'+
      '<div class="sd-policy"><div class="sd-prow"><span>议题</span><span>权限</span><span>影响力</span></div>'+topics.map(t=>{
        const sel=(k,n,options)=>'<select data-param="'+k+'" data-topic="'+h(t.id)+'" aria-label="'+h(t.title+n)+'">'+choices(options,p[k][t.id])+'</select>';
        return '<div class="sd-prow '+(t.id===topic?'is-cur':'')+'">'+button('topic',h(t.title),'data-topic="'+h(t.id)+'" '+pickState(t.id===topic))+sel('powers','权限',powers)+sel('influence','影响力',influence)+'</div>';
      }).join('')+'</div>'+
      '<p class="sd-help">专业同意是推进条件。影响力决定意见分量，不授予批准权。</p>'+
      field(p,['boundary','权责边界','他能承诺什么，哪些事项要另行报批']);
  }
  function connected(a,b,r){return r.from===a&&r.to===b||r.to===a&&r.from===b;}
  function openPeers(){
    return state.people.filter(p=>p.id!==selected && !state.relations.some(r=>connected(selected,p.id,r)));
  }
  function contacts(p){
    let html='<p class="sd-help">同一段关系由双方共用。汇报和依赖按箭头方向生效，可交换双方。</p>';
    const free=openPeers();
    if(free.length)html+='<div class="sd-add-link"><select aria-label="选择关联人" data-peer>'+free.map(q=>getOption(q.id,titleOf(q)+' · '+q.title,'')).join('')+'</select>'+button('pair',icon('plus')+'添加关系','','sd-outline')+'</div>';
    const rows=state.relations.map((r,i)=>{
      if (r.from!==p.id&&r.to!==p.id)return '';
      const names=found(r.from),dest=found(r.to),directed=r.type==='汇报'||r.type==='依赖';
      return '<div class="sd-relationship '+(activeLink===i?'sd-current':'')+'" data-ri="'+i+'">'+
        '<div class="sd-rel-nav"><b>'+h(titleOf(names))+'</b>'+
        (directed?button('flip',icon('move',16),label('交换关系方向')+' data-rel="'+i+'"','sd-flip'):'<span>与</span>')+
        '<b>'+h(titleOf(dest))+'</b>'+button('unlink',icon('remove',16),label('移除这段关系')+' data-rel="'+i+'"','sd-round')+'</div>'+
        '<div class="sd-rel-type">'+
          '<select aria-label="关系类型" data-type="'+i+'">'+[...new Set([...kinds,r.type])].map(s=>getOption(s,s,r.type)).join('')+'</select>'+
          '<span>'+h(directed?(titleOf(names)+(r.type==='汇报'?'向'+titleOf(dest)+'汇报':'依赖'+titleOf(dest))):'双方互相'+r.type)+'</span>'+
        '</div><textarea aria-label="关系说明" data-note="'+i+'" maxlength="'+limits.note+'" rows="2" placeholder="例如 两方对试点节奏的要求不同">'+h(r.note)+'</textarea></div>';
    }).join('');
    return html+(rows||'<p class="sd-help">尚未设定工作关系。可按实际情况补充，也可留空。</p>');
  }
  function showPerson(){
    const p=who(), target=$('.sd-detail');
    target.innerHTML='<div class="sd-profile-head">'+avatar(p)+'<div><h2>'+h(titleOf(p))+'</h2><small>'+h(p.title||'待填写职务')+'</small></div>'+
      button('remove',icon('remove',16),label(state.people.length===2?'至少保留两位参会人':'移除参会人')+(state.people.length===2?' disabled':''),'sd-round')+'</div>'+
      '<div class="sd-dtabs" aria-label="参会人设置">'+[['profile','人员档案'],['power','议题与权责'],['links','工作关系']].map(([v,n])=>button('tab',n,'data-tab="'+v+'" '+pickState(v===tab))).join('')+'</div>'+
      '<div class="sd-feedback" tabindex="-1" role="alert" hidden></div><div class="sd-form">'+(tab==='profile'?profile(p):tab==='power'?policy(p):contacts(p))+'</div>';
  }
  function render(){
    renderNav();renderBoard();showPerson();refresh();
  }
  const openDialog=(heading,content)=>{
    dialog.innerHTML='<header><h2>'+h(heading)+'</h2>'+button('close',icon('close'),label('关闭'),'sd-round')+'</header><div class="sd-dbody">'+content+'</div><p class="sd-d-error" role="alert" hidden></p>';
    if(!dialog.open)dialog.showModal();
  };
  const dialogError=message=>{
    const el=$('.sd-d-error');el.hidden=!message;el.textContent=message;
  };
  function confirmDelete(person){
    const count=state.relations.filter(r=>r.from===person.id||r.to===person.id).length;
    openDialog('从本场移除'+titleOf(person)+'？','<p>'+h([count?'会一并清除与此人有关的 '+count+' 条关系。':'',state.highest===person.id?'移除后，最高决策人暂设为场外。':'','其余人员的权限保持不变。'].join(''))+'</p>'+
      '<footer>'+button('close','取消','','sd-outline')+button('removeYes','确认移除','','sd-go sd-remove')+'</footer>');
  }
  function choosePreset(){
    let saved=[],warn='';
    try{saved=readLocal(topics);}catch{warn='当前浏览器无法读取本机预设。';}
    let html=presets.map(([name,info],i)=>button('usePreset','<div><b>'+h(name)+'</b><small>'+h(info)+'</small></div>'+icon('arrow',16),'data-built="'+i+'"','sd-scenario')).join('');
    if(saved.length){
      html+='<h3>本机预设</h3>'+saved.map(({name,board:b})=>'<div class="sd-local">'+button('useLocal','<div><b>'+h(name)+'</b><small>'+h(b.people.map(titleOf).join('、'))+'</small></div>'+icon('arrow',16),'data-preset="'+h(name)+'"','sd-scenario')+
        button('deleteLocal',icon('remove',17),label('删除预设 '+name)+' data-preset="'+h(name)+'"','sd-round')+'</div>').join('');
    }
    openDialog('选择场景预设',html+'<p class="sd-help">预设仅替换本场的人员、立场、关系与授权。不会更改会议材料。</p>');
    if(warn)dialogError(warn);
  }
  function setPreset(name,b,local=false){
    undone=state;
    state=copy(b);selected=state.highest||state.people[0].id;
    tab='profile';reveal=false;activeLink=-1;
    dialog.close();
    commit(true,true);render();setMessage('已载入“'+name+'”。'+(local?'请核对沿用的权责是否适合本场议题。':''),true);
  }
  function savePreset(){
    if(stopForIssue())return;
    openDialog('存为本机预设','<form class="sd-saving"><label>预设名称<input name="presetName" autocomplete="off" maxlength="40" placeholder="例如 制造板块联合预审" required autofocus></label>'+
      '<p class="sd-help">姓名、关注点、工作关系及权责将保存在这台设备的浏览器中。建议使用代称，避免在共享设备保存真实资料。不会保存方案文件和会谈记录。</p><footer>'+
      button('close','取消','','sd-outline')+'<button type="submit" class="sd-go">保存预设</button></footer></form>');
    dialog.querySelector('input').focus();
  }
  function saveLocal(name){
    if(!name)return dialogError('请先为预设命名。');
    try{
      const all=readLocal(topics);
      if(all.some(item=>item.name===name)||presets.some(row=>row[0]===name))return dialogError('名称已存在，请换一个名称。');
      if(all.length>=20)return dialogError('已保存 20 个预设。请先删除不再使用的预设。');
      setLocal([{name,board:snapshot()},...all]);
      dialog.close();setMessage('已保存本机预设“'+name+'”。');
    }catch{dialogError('浏览器禁止存储或空间不足，本次没有保存。');}
  }
  function restoreFocus(attr,value){
    const el=[...host.querySelectorAll('['+attr+']')].find(e=>e.getAttribute(attr)===String(value));
    el?.focus({preventScroll:true});
  }
  function focusPolicy(){
    if(tab==='power')$('.sd-policy').querySelectorAll('[data-param="powers"]').forEach(el=>{
      if(el.dataset.topic===topic)el.focus({preventScroll:true});
    });
  }
  function setPerson(id,newTab=tab){
    if(!found(id))return;
    selected=id;tab=newTab;activeLink=-1;
    renderBoard();showPerson();refresh();
    detailTop();
  }
  function seePower(){
    tab='power';showPerson();refresh();detailTop();focusPolicy();
  }
  async function submit(){
    if(busy||stopForIssue())return;
    busy=true;
    const buttons=host.querySelectorAll('.sd-go:not(.sd-dialog .sd-go)');
    buttons.forEach(btn=>{btn.disabled=true;btn.setAttribute('aria-busy','true');});
    try {await onNext(snapshot());}
    catch(e){setMessage(e?.message||'未能进入会谈，请保留本次设置后重试。');}
    finally{
      busy=false;
      buttons.forEach(btn=>{btn.disabled=false;btn.removeAttribute('aria-busy');});
    }
  }

  host.addEventListener('click',event=>{
    const btn=event.target.closest('button[data-sd]');
    if(!btn||!host.contains(btn)||busy)return;
    const {sd,pid,rel,value,preset}=btn.dataset;
    const r=state.relations[Number(rel)];
    switch(sd){
      case 'back':return onBack();
      case 'next':return void submit();
      case 'close':return dialog.close();
      case 'dismiss':return setMessage();
      case 'undo':
        if(undone){
          state=undone;selected=state.highest||state.people[0].id;
          activeLink=-1;tab='profile';render();commit();
        }
        return;
      case 'map':case 'table':
        view=sd;renderNav();renderBoard();return restoreFocus('data-sd',view);
      case 'person':{
        const keep=tab;
        setPerson(pid,view==='table'?'profile':keep);
        return;
      }
      case 'cell':
        topic=btn.dataset.topic;
        setPerson(pid,'power');return focusPolicy();
      case 'topic':{
        topic=btn.dataset.topic;
        const from=btn.closest('.sd-policy')?'.sd-policy':view==='map'?'.sd-issue':'.sd-matrix thead';
        renderBoard();
        if(tab==='power'){showPerson();refresh();}
        [...$(from).querySelectorAll('button')].find(b=>b.dataset.topic===topic)?.focus({preventScroll:true});
        return;
      }
      case 'tab':
        tab=btn.dataset.tab;
        showPerson();refresh();return restoreFocus('data-tab',tab);
      case 'editPower':return seePower();
      case 'add':{
        if(state.people.length>=8)return;
        const id=nextId(state.people);
        state.people.push({id,name:'',title:'',background:'',interests:'',concerns:'',boundary:'',focus:[topic],support:0,
          powers:Object.fromEntries(topics.map(t=>[t.id,'advise'])),influence:Object.fromEntries(topics.map(t=>[t.id,2]))});
        renderNav();setPerson(id,'profile');commit();$('[data-field="name"]').focus({preventScroll:true});
        return;
      }
      case 'remove':
        if(state.people.length>2)confirmDelete(who());
        return;
      case 'removeYes':
        if(state.people.length<=2)return;
        state.people=state.people.filter(p=>p.id!==selected);
        state.relations=state.relations.filter(v=>v.from!==selected&&v.to!==selected);
        if(state.highest===selected)state.highest='';
        selected=state.highest||state.people[0].id;tab='profile';activeLink=-1;
        dialog.close();render();commit();return;
      case 'worklinks':case 'relation':
        tab='links';
        if(r){
          activeLink=Number(rel);
          if(selected!==r.to&&selected!==r.from)selected=r.from;
        }
        renderBoard();showPerson();refresh();detailTop();
        if(r) $('.sd-current')?.scrollIntoView({block:'nearest'});
        return;
      case 'flip':
        if(r){[r.from,r.to]=[r.to,r.from];activeLink=Number(rel);renderBoard();showPerson();commit();}
        return;
      case 'unlink':
        state.relations.splice(Number(rel),1);activeLink=-1;
        renderBoard();showPerson();commit();return;
      case 'pair':{
        const peer=$('[data-peer]').value;
        if(!openPeers().some(p=>p.id===peer))return;
        activeLink=state.relations.length;
        state.relations.push({from:selected,to:peer,type:kinds[0],note:''});
        renderBoard();showPerson();commit();
        $('.sd-current [data-type]')?.focus();
        return;
      }
      case 'level':
        who().support=Number(value);
        host.querySelectorAll('[data-sd="level"]').forEach(b=>b.setAttribute('aria-pressed',String(b===btn)));
        renderBoard();commit();return;
      case 'focus':{
        const p=who(),k=btn.dataset.topic;
        p.focus=p.focus.includes(k)?p.focus.filter(x=>x!==k):[...p.focus,k];
        showPerson();commit();
        [...host.querySelectorAll('[data-sd="focus"]')].find(b=>b.dataset.topic===k)?.focus({preventScroll:true});
        return;
      }
      case 'save':return savePreset();
      case 'presets':return choosePreset();
      case 'usePreset':{
        const i=Number(btn.dataset.built);
        return setPreset(presets[i][0],boardPresets?.[i]?structuredClone(boardPresets[i]):boardPresets?planningBoard(i):presetBoard(i));
      }
      case 'useLocal':
        try{
          const item=readLocal(topics).find(s=>s.name===preset);
          if(item)return setPreset(item.name,item.board,true);
          choosePreset();dialogError('没有找到该预设，可能已在其他窗口删除。');
        }catch{dialogError('无法读取本机预设。');}
        return;
      case 'deleteLocal':
        pendingDelete=preset;
        return openDialog('删除本机预设？','<p>将从这台设备删除“'+h(preset)+'”，本场设置保持不变。</p><footer>'+
          button('presets','取消','','sd-outline')+button('deleteConfirmed','删除预设','','sd-go sd-remove')+'</footer>');
      case 'deleteConfirmed':
        try{setLocal(readLocal(topics).filter(s=>s.name!==pendingDelete));pendingDelete=null;choosePreset();}
        catch{dialogError('删除失败，请检查浏览器的存储权限。');}
        return;
    }
  },events);
  host.addEventListener('input',e=>{
    const el=e.target;
    const {field,note}=el.dataset;
    if(field){
      who()[field]=el.value;
      if(field==='name'||field==='title'){
        const p=who();
        $('.sd-profile-head .sd-initial').textContent=Array.from(p.name.trim()||'新')[0];
        $('.sd-profile-head h2').textContent=titleOf(p);
        $('.sd-profile-head small').textContent=p.title||'待填写职务';
        renderBoard();
      }
      commit();
    }
    if(note!==undefined){
      state.relations[Number(note)].note=el.value;
      activeLink=Number(note);renderBoard();commit();
    }
  },events);
  host.addEventListener('change',e=>{
    const el=e.target,k=el.dataset;
    if(k.param){
      who()[k.param][k.topic]=k.param==='influence'?Number(el.value):el.value;
      topic=k.topic;
      host.querySelectorAll('.sd-prow [data-sd="topic"]').forEach(b=>{
        b.setAttribute('aria-pressed',String(b.dataset.topic===topic));
        b.parentNode.classList.toggle('is-cur',b.dataset.topic===topic);
      });
      renderBoard();commit();
    }else if(k.highest!==undefined){
      state.highest=el.value;
      renderBoard();commit();$('#sd-highest').focus({preventScroll:true});
    }else if(k.type!==undefined){
      activeLink=Number(k.type);state.relations[activeLink].type=el.value;
      showPerson();renderBoard();commit();restoreFocus('data-type',k.type);
    }
  },events);
  host.addEventListener('submit',e=>{
    if(!e.target.matches('.sd-saving'))return;
    e.preventDefault();saveLocal(new FormData(e.target).get('presetName').trim());
  },events);
  dialog.addEventListener('click',e=>{
    if(e.target===dialog){
      const r=dialog.getBoundingClientRect();
      if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close();
    }
  },events);
  const observer=new ResizeObserver(()=>{
    if(!host.isConnected||view!=='map')return;
    if(($('.sd-board-body').getBoundingClientRect().width<525)!==compact){renderBoard();return;}
    const map=$('.sd-map');
    if(map)paintLinks(map,state,selected);
  });
  render();
  observer.observe($('.sd-board-body'));
  return ()=>{observer.disconnect();abort.abort();if(dialog.open)dialog.close();host.remove();};
}
