/* Explicit UX rehearsal. Never part of the inference or selection path.
   The fixed exchanges below are stage directions. Edits have no inferred effect. */
export const lines = Object.freeze({
  opening:'今天想听各位对首站档期的意见。合作馆接受复制件，但坚持由我们派讲师。如果按原排期驻场，主馆就办不了续约专场。我的建议是先保主馆，争取把首站挪到专场之后。',
  main:'我们保留巡展方向，但不把这家馆的原档期当作必须兑现的承诺。',
  aside:'这次只把首站列作拓客机会。对方没有同意改期，也没有签约，不把首站计入已确定的经营成果。',
  resume:'如果对方坚持同周驻场，建议暂缓原站，另选首站作为备选。下一版把改期和换馆两种安排分开写。其他场馆能否承接，还需要确认。'
});
const anchorList = [
  [3,'首站与主馆年度续约专场安排在同一周。'],
  [3,'若由展览社派讲师驻场，主馆将无法按期举办续约专场。'],
  [4,'合作馆尚未答复能否调整首站日期。'],
  [4,'对方将展览社派讲师驻场列为签约条件，尚未签约。']
].map(([p,quote])=>({p,quote}));
const pick=(...indexes)=>indexes.map(i=>anchorList[i]);
export function practice(body,prior,board) {
  const {lane,answer,page,seq,replyTo,asideSeat}=body;
  const positions=board.people.map(p=>{
    const last=prior.at(-1)?.positions.find(x=>x.id===p.id);
    return {...(last||{id:p.id,support:p.support,trust:0,issue:'unassessed'}),assessed:false};
  });
  function set(id,tag,details) {
    const p=positions.find(p=>p.id===id);
    if(!p)return;
    Object.assign(p,details,{assessed:true,issue:tag,answerQuote:answer});
  }
  const row={lane,answer,page,seq,replyTo,asideSeat,modelName:'情景演示',demo:true,positions,kind:'floor',speaker:'M',topic:'scope',
    basis:pick(0,1,2),refs:[3,4],reactions:[],reason:'虚构脚本中的经营取舍，仅供体验交互。',phase:'discuss'};
  const first=prior[0],spoke=prior.find(r=>r.lane==='aside');
  const openingSample=lane==='opening'&&answer===lines.opening;
  const asideSample=lane==='aside'&&first?.example&&answer===lines.aside;
  const mainSample=lane==='main'&&first?.example&&
    (spoke?spoke.example&&answer.startsWith(lines.main)&&answer.slice(lines.main.length).trim()===lines.resume:answer===lines.main);
  row.example=!!(openingSample||asideSample||mainSample);
  row.decision={track:'首站档期与续约窗口',current:answer,change:row.example?'示例发言':'自由记录',
    status:'不作审批',anchors:pick(0,1,2,3)};
  if(lane==='opening'){
    row.text='巡展的方向我支持。主馆的续约专场不能动。如果合作馆不肯改期，这一站还去不去？';
    row.hint='总裁关心首站与续约撞期时的优先级。能不能改期仍未得到对方确认。';
    if(openingSample)set('M','open',{reason:'希望保住主馆的续约窗口，也想听听改期不成的安排。'});
    row.reactions=[{id:'F',kind:'interrupt',text:'等一下，首站还没签约。我不赞成现在就把这块业务算进去。你们在经营计划里是怎么列的？',refs:[4],basis:pick(3)}];
  } else if(lane==='aside'){
    row.speaker='F';row.topic='value';row.basis=pick(3);row.refs=[4];
    if(asideSample){
      set('F','ready',{trust:1,reason:'把拓客机会和已确定的经营成果分开，保留未签约前提。',trustReason:'顾问明确了哪些结果尚未实现。'});
      row.speaker='M';row.topic='scope';row.basis=pick(0,1,2);row.refs=[3,4];
      row.text='既然这家的收入还没算进去，就别让一家馆的档期牵着整个巡展走。首站为什么不能换一家？';
      row.reactions=[{id:'F',kind:'supplement',text:'按拓客机会列，我没意见。',basis:pick(3),refs:[4]}];
      row.resume={kind:'reframe',text:row.text};
    }else{
      Object.assign(row,{speaker:'',kind:'listen',text:'',resume:{kind:'continue',text:''}});
    }
  } else if(mainSample&&spoke) {
    row.text='我赞成把巡展方向和首站选择分开。下一版看改期和换馆各有什么影响，今天先不定站点。';
    row.phase='wrap';
    set('M','ready',{reason:'修订意见明确了档期冲突时的取舍。保留巡展方向，未批准执行。',trust:1,trustReason:'顾问说明了对方不能改期时的处理意见。'});
    const m=positions.find(p=>p.id==='M');
    if(m&&m.support===0)m.support=1;
  } else {
    Object.assign(row,{speaker:'',kind:'listen',text:'',basis:[],refs:[],reason:'自由发言已保存在本次演示记录中，没有执行模型判断。'});
  }
  return row;
}
