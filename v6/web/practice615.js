/* Explicit UX rehearsal. Never part of the inference or selection path.
   The fixed exchanges below are stage directions. Edits have no inferred effect. */
export const lines = Object.freeze({
  opening:'今天想听各位对首站档期的意见。合作馆接受复制件，但坚持由我们派讲师。如果按原排期驻场，主馆就办不了续约专场。我的建议是先保主馆，争取把首站挪到专场之后。',
  main:'我们保留巡展方向，但不把这家馆的原档期当作必须兑现的承诺。',
  aside:'谢谢刚才的补充。这次只把首站列作拓客机会。对方没有同意改期，也没有签约，不把首站计入已确定的经营成果。',
  resume:'刚才提醒的驻场条件，我赞同。如果对方坚持同周驻场，建议暂缓原站，另选首站作为备选。下一版把改期和换馆两种安排分开写。其他场馆能否承接，还需要确认。'
});
const anchorList = [
  [3,'首站与主馆年度续约专场安排在同一周。'],
  [3,'若由展览社派讲师驻场，主馆将无法按期举办续约专场。'],
  [4,'合作馆尚未答复能否调整首站日期。'],
  [4,'对方将展览社派讲师驻场列为签约条件，尚未签约。'],
  [2,'原方案拟用复制件巡展，由合作馆自行讲解。']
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
  // Choreography of the synthetic example only. Use seat IDs from the current
  // board, including when an original seat was removed or a new chair chosen.
  const chair=board.highest,used=new Set([chair]);
  function cast(field,preference=()=>0){
    const priority=p=>(p.focus.includes(field)?4:0)+p.influence[field]+(p.powers[field]==='consent'?1:0)+preference(p);
    const p=board.people.filter(z=>!used.has(z.id)).sort((a,b)=>priority(b)-priority(a))[0];
    if(p)used.add(p.id);
    return p?.id;
  }
  const finance=cast('value'),sponsor=cast('scope',p=>p.support),ops=cast('staffing')||sponsor;
  const disputer=board.people.find(p=>p.id===sponsor).support<0;
  const link=(kind,target='@advisor',source='')=>({kind,target,source});
  const extra=(id,kind,text,basis,who,refs)=>({id,kind,text,basis,refs,link:who});
  const row={lane,answer,page,seq,replyTo,asideSeat,modelName:'情景演示',demo:true,positions,kind:'floor',speaker:chair,topic:'scope',
    basis:pick(0,1,2),refs:[3,4],reactions:[],reason:'虚构脚本中的经营取舍，仅供体验交互。',phase:'discuss'};
  const first=prior[0],spoke=prior.find(r=>r.lane==='aside');
  const openingSample=lane==='opening'&&answer===lines.opening;
  const asideSample=lane==='aside'&&first?.example&&answer===lines.aside;
  const mainSample=lane==='main'&&first?.example&&spoke?.example&&answer.startsWith(lines.main)&&answer.slice(lines.main.length).trim()===lines.resume;
  row.example=!!(openingSample||asideSample||mainSample);
  row.decision={track:'首站档期与续约窗口',current:answer,change:row.example?'示例发言':'自由记录',status:'不作审批',anchors:pick(0,1,2,3)};
  if(openingSample){
    row.link=link('追问');
    row.text='巡展的方向我支持。主馆的续约专场不能动。如果合作馆不肯改期，这一站还去不去？';
    row.hint='关键在改期不成时，是否还要保留这家馆作为首站。';
    {
      set(chair,'open',{reason:'希望保住主馆的续约窗口，也想听听改期不成的安排。'});
      const text=disputer?'我补充个变化。原先谈的是对方自行讲解，现在要我们驻场。没谈妥改期，我对保留这站还有疑虑。':'我替顾问补充一句。原先是合作馆自己讲解，驻场是后来加的条件。提出改期，是为了保住主馆的续约专场。';
      set(sponsor,disputer?'reserved':'ready',{reason:disputer?'不接受沿用原定档期。':'支持先保续约窗口，尚未认可首站安排。'});
      row.reactions.push(extra(sponsor,'supplement',text,pick(4,3,1),link(disputer?'澄清':'支持'),[2,4,3]));
    }
    row.reactions.push(extra(finance,'interrupt','等一下，首站还没签约。我不赞成现在就把这块业务算进去。你们在经营计划里是怎么列的？',pick(3),link('追问'),[4]));
  } else if(lane==='aside'){
    row.topic='value';row.basis=pick(3);row.refs=[4];
    if(asideSample){
      set(finance,'ready',{trust:1,reason:'认可区分拓客机会和已确定的经营成果，未确认收入。',trustReason:'明确了尚未签约的边界。'});
      const priorHelp=first.reactions.find(q=>q.kind==='supplement');
      if(priorHelp){
        const name=board.people.find(p=>p.id===sponsor).title;
        set(chair,'reserved',{reason:'驻场要求是新增条件，保留巡展不必绑定原合作馆。',influencedBy:{role:name,text:priorHelp.text,refs:priorHelp.refs}});
      }
      row.link=link('调和',sponsor,priorHelp?.text);row.topic='scope';row.basis=pick(4,1,2,3);row.refs=[2,3,4];
      row.text='驻场是后来加的，收入也没算进去。那就别让一家馆的档期牵着整个巡展走。首站为什么不能换一家？';
      row.hint='总裁在区分巡展方向和合作馆的选择，留下更换首站的可能。';
      set(ops,'reserved',{reason:'不同意把未经确认的替代场馆当成确定安排。'});
      row.reactions=[extra(ops,'supplement','我不赞成现在就把换馆写进排期。另一家愿不愿意自己讲解，还不确定。',pick(4,1),link('反对',chair,row.text),[2,3])];
      row.resume={kind:'reframe',text:row.text};
    }else{
      Object.assign(row,{speaker:'',kind:'listen',text:'',basis:[],refs:[],resume:{kind:'continue',text:''}});
    }
  } else if(mainSample&&spoke) {
    row.link=link('支持',ops,spoke.reactions[0].text);
    row.text='这点我赞成，换馆也只能作备选。下一版把两种安排对续约和拓客的影响摆出来，今天先不定站点。';
    row.phase='wrap';
    set(chair,'ready',{reason:'修订意见保留冲突条件，未批准执行。',trust:1,trustReason:'说明改期不成时的处理，并保留备选的不确定性。'});
    const m=positions.find(p=>p.id===chair);
    if(m&&m.support===0)m.support=1;
    set(ops,'ready',{reason:'已把另一家馆能否承接列作待证条件。'});
  } else {
    Object.assign(row,{speaker:'',kind:'listen',text:'',basis:[],refs:[],reason:'自由发言已保存，没有执行模型判断。'});
  }
  const track=new Map((prior.at(-1)?.decision?.alignments?.signals||[]).map(z=>[z.id,z]));
  for(const z of positions)if(z.assessed)track.set(z.id,{id:z.id,seq,issue:z.issue,power:board.people.find(p=>p.id===z.id).powers[row.topic]});
  row.decision.alignments={signals:[...track.values()],chair,authority:'feedback_only'};
  return row;
}
