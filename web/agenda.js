// The record tracks the remit of this meeting, not a checklist of document sections.
// Only the public discussion can retire an issue. Silence and private bids cannot.
export const pendingItem=x=>!['已回应','会后核实'].includes(x.state);
export function trackMeeting(prior,decision,history,answer,lane,index,ids){
 const items=new Map((prior?.items||[]).map(x=>[x.key,x]));
 const visible=[answer,...history.flatMap(r=>[r.顾问,r.发言,...r.补充.map(x=>x[1])])].filter(Boolean);
 for(const change of decision.items||[]){
  const {key,label,state,owner,proof,reason}=change;
  const last=items.get(key);
  const refs=change.refs.filter(k=>index.some(a=>a.key===k));
  if(!key.trim()||!label.trim()||(!last&&!refs.length))continue;
  if(lane==='aside'&&prior?.active===key&&!pendingItem(change))continue;
  const spoken=proof.trim()&&visible.some(s=>s.includes(proof));
  // Never silently erase an outstanding choice through omission or untraceable closure.
  if(!pendingItem(change)&&(!spoken||!reason.trim())){
   if(last&&!pendingItem(last))continue;
   items.set(key,{key,label,owner:ids.includes(owner)?owner:'',refs:refs.length?refs:last.refs,
    state:last?.state==='分歧'?'分歧':'待回应',proof:'',reason:'',unverified:true});
   continue;
  }
  items.set(key,{key,label,owner:ids.includes(owner)?owner:'',refs:refs.length?refs:last.refs,
   state,proof:spoken?proof:'',reason});
 }
 const list=[...items.values()],open=list.filter(pendingItem);
 const preferred=lane==='aside'?prior?.active:decision.active;
 const active=(open.find(x=>x.key===preferred)||open.find(x=>x.key===prior?.active)||open[0])?.key
   ||(items.has(preferred)?preferred:prior?.active)||'';
 const switched=!!(prior?.active&&active&&prior.active!==active&&open.length&&lane!=='aside');
 return {items:list,active,switched};
}
export function publicTurns(results,body){
 return results.slice(-5).map((r,i,rows)=>({
  轮次:r.seq,顾问:r.answer,取舍:r.decision?.current,发言人:r.speaker,发言:r.text,
  补充:r.reactions.filter(x=>x.kind!=='interrupt'||(rows[i+1]||body).heardAside).map(x=>[x.id,x.text])
 }));
}
