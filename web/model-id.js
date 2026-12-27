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
