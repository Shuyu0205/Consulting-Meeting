// Only the official endpoint may return the explicitly documented Pro snapshot.
export const deepBase='https://api.deepseek.com';
export const deepModel='deepseek-v4-pro';
export const officialPro=m=>m?.provider==='compatible'&&m.base===deepBase&&m.model===deepModel;
export function matchesModel(m,id){
 if(typeof id!=='string')return false;
 if(officialPro(m))return [deepModel,'deepseek-v4-pro-0813'].includes(id.toLowerCase());
 if(m.base===deepBase)return id===m.model;
 return id===m.model||id.startsWith(m.model)&&/^-\d{4}-\d{2}-\d{2}$/.test(id.slice(m.model.length));
}

// Official Pro only. No cross-provider routing and no change to custom model IDs.
export function proStage(phase,input={}){
 const routineHost=phase==='host'&&input.已覆盖===false&&!input.顾问明确散会&&
  input.候选?.some(c=>!['插问','收束','反对'].includes(c.action))&&
  !input.整场审议记录?.items?.some(x=>x.state==='分歧')&&
  !input.候选.some(c=>c.action==='反对'||c.value==='新障碍');
 const fast=['read','check','plan'].includes(phase)||routineHost;
 return {thinking:fast?'disabled':'enabled',effort:fast?null:'high',
  timeoutMs:fast?(phase==='check'?75000:90000):150000};
}
export const proSummary='使用此型号时，独立判断、分歧处理和闭会采用高强度思考。分席研读、议题整理、证据核验和常规主持调度采用非思考模式。';
export const stages={read:'会前研读',plan:'议题分析',seat:'独立意见',check:'证据核验',host:'主持与议题推进',probe:'连接验证'};
export const modeLabel=stage=>stage?.thinking==='disabled'?'非思考':stage?.effort==='high'?'高强度思考':'';
