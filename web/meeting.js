const domains=['scope','system','staffing','value','mandate'];
export function initialBoard(){
 const seats=[
 ['M','总裁','集团经营与战略','协调集团经营重点与资源投入。','希望看清首年可以交付的经营成果与后续投入的前提。','主持会议，综合各方意见。',0,['mandate','value','scope'],[2,2,2,3,3],['advise','advise','advise','consent','approve']],
 ['F','财务总监','财务管理与规划牵头','把投入落实到管理改善，推动可行的改革。','哪些承诺有条件，什么才算实际成效？','提出财务建议，区分管理成效和建设进度。',1,['value','scope'],[3,1,2,3,2],['consent','advise','advise','consent','advise']],
 ['T','技术负责人','企业架构与信息化规划','统筹技术资源，复用已有投资。','新的建设主张与现有能力和在建规划能否协调？','对建设必要性、资源约束和架构边界提出专业意见。',-1,['system','staffing'],[2,3,2,1,2],['advise','consent','advise','advise','advise']],
 ['B','业务负责人','业务经营与组织协同','保障业务连续性，使方案能服务经营一线。','经营单位实际得到什么，又需要改变什么？','代表经营团队说明可接受的变动，不替其他单位承诺。',0,['value','staffing','scope'],[3,1,3,2,1],['consent','advise','consent','advise','advise']]
 ];
 const map=xs=>Object.fromEntries(domains.map((k,i)=>[k,xs[i]]));
 return {highest:'M',people:seats.map(([id,title,background,interests,concerns,boundary,support,focus,influence,powers])=>({id,title,name:title,background,interests,concerns,boundary,support,focus,influence:map(influence),powers:map(powers)})),relations:[
 {from:'F',to:'M',type:'汇报',note:'牵头提出管理改善建议。'},{from:'T',to:'F',type:'制衡',note:'检验新增投入与现有能力的关系。'},
 {from:'B',to:'F',type:'协同',note:'共同评估经营影响。'},{from:'T',to:'M',type:'汇报',note:'提供技术资源判断。'},{from:'B',to:'M',type:'汇报',note:'反映业务承接条件。'}]};
}
export function defaultMaterial(pack){
 const base={id:'empty',title:'请导入你的方案',pages:[],board:initialBoard(),purpose:'planning',goal:'',constraint:'',outcome:''};
 if(!pack)return base;
 const rev=pack.revision;
 return {...base,...pack,id:'bound-'+rev.pdf+'-'+rev.pptx,views:pack.pages.map(p=>'/material/'+rev.pdf+'/'+p.p+'.webp'),bound:true,
  goal:'本次征求管理层对总体建设方向和首年优先顺序的意见。',
  constraint:'只收集修订意见，不作立项、投资或移交决定。',
  outcome:'带走各方认可的方向、仍有分歧的事项和正式评审前需要补充的依据。'};
}
export const closed=r=>r?.state==='ended';
export const paused=r=>['withheld','listening'].includes(r?.state);
export function resultsOf(rows,manual=false){
 const last=rows.at(-1);
 const outline={accepted:[],reserved:[],pending:[],actions:[]};
 const used=new Set();
 const push=(key,id,text,n,refs=[])=>{
  if(!text||used.has(text)||outline[key].length>=6)return;
  used.add(text);outline[key].push({id,text,n,refs});
 };
 // A chair's transition marks the handoff. Words like "main" or a freshly
 // phrased topic name must not revive an earlier opinion from the same item.
 const chaptersAt=new Map();
 let chapter=0;
 for(const [i,row] of rows.entries()){
  if(rows[i-1]?.state==='transition'||(row.decision?.change==='转入新议题'&&i))chapter++;
  chaptersAt.set(row.seq,row.agenda?.book?.active||chapter);
 }
 const newest=new Map();
 for(const r of [...rows].reverse()){
  for(const p of r.positions||[]){
   if(!p.assessed||!p.reason)continue;
   const k=p.id+'|'+chaptersAt.get(r.seq);
   if(newest.has(k))continue;
   newest.set(k,p);
   if(p.issue==='ready'||p.issue==='reserved')push(p.issue==='ready'?'accepted':'reserved',p.id,p.reason,r.seq,p.refs);
  }
 }
 for(const n of last?.notes||[]){
  const r=rows.find(t=>t.seq===n.n);
  if(!r||!['pending','actions'].includes(n.group))continue;
  const part=n.id==='@advisor'?{text:r.answer}:n.id===r.speaker?r:r.reactions.find(z=>z.kind!=='interrupt'&&z.id===n.id);
  if(part&&n.quote?.trim().length>=5&&part.text.includes(n.quote))push(n.group,n.id,n.quote,n.n,part.refs);
 }
 if(!outline.pending.length)for(const p of last?.positions||[])if(p.assessed&&p.issue==='open')push('pending',p.id,p.reason,last.seq,p.refs);
 if(!outline.actions.length&&last?.text&&last?.phase==='wrap')push('actions',last.speaker,last.text,last.seq,last.refs);
 if(!outline.pending.length)for(const u of last?.decision?.unknowns||[]){
  if(u.trim().length>5)push('pending','@check',u,last.seq);
 }
 return outline;
}
export const chapters=[
 ['accepted','各席认可的方向','没有可确认的接受意见。'],
 ['reserved','保留意见','未记录具体保留意见。'],
 ['pending','待澄清事项','未记录更多待澄清事项。'],
 ['actions','后续行动与建议','尚无明确行动安排。']
];
