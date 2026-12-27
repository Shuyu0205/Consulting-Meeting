export function slideTexts(ppt,entries){
 const sheets=ppt.slides.map(()=>[]);
 for(const e of entries){
  const {x,y,w,h}=e.bounds;
  if(!e.text.trim()||x>=ppt.width||y>=ppt.height||x+w<=0||y+h<=0)continue;
  const row=sheets[e.slideIndex];
  if(!row)continue;
  const last=row.at(-1);
  if(e.textKind==='table-cell'&&last&&last.table===e.nodeId&&e.rowIndex===last.row)last.text+=' ｜ '+e.text.trim();
  else row.push({text:e.text.trim(),table:e.textKind==='table-cell'?e.nodeId:null,row:e.rowIndex});
 }
 return sheets.map(s=>s.map(e=>e.text).join('\n'));
}
export function pageText(items,view){
 return items.filter(x=>x.str&&x.transform&&x.transform[4]>=view[0]-1&&x.transform[4]<view[2]&&x.transform[5]>=view[1]-1&&x.transform[5]<view[3]).map(x=>x.str+(x.hasEOL?'\n':'')).join('');
}
