import fs from 'node:fs/promises';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
const require=createRequire('C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/node/runtime.cjs');
const {Workbook,SpreadsheetFile}=await import(pathToFileURL(require.resolve('@oai/artifact-tool')).href);
const root=new URL('../',import.meta.url);
const sheets=JSON.parse(await fs.readFile(new URL('workbook_data.json',import.meta.url),'utf8'));
const wb=Workbook.create();
function letter(n){let s='';while(n){n--;s=String.fromCharCode(65+n%26)+s;n=Math.floor(n/26);}return s;}
for(let si=0;si<sheets.length;si++){
 const spec=sheets[si],sh=wb.worksheets.add(spec.name),last=letter(spec.columns.length),end=spec.rows.length+1;
 const rows=spec.rows.map(row=>row.map((v,i)=>{
  if(v===null)return null;
  const key=spec.columns[i];
  // Explicit Excel serial avoids a Date export rounding bug that moved some exact minutes back by 1 ms.
  if(['start_local','closed_local','end_local'].includes(key)&&typeof v==='string')return Date.parse(v.slice(0,19)+'Z')/86400000+25569;
  if((key.endsWith('_id')||key.endsWith('_node'))&&typeof v==='number')return String(v);
  if(typeof v==='string'&&v.startsWith('='))return "'"+v;
  return v;
 }));
 // Set text format BEFORE writing raw ISO timestamps; otherwise automatic date parsing can discard the offset.
 for(let j=0;j<spec.columns.length;j++)if(['archive_started','archive_updated','archive_ended','BEGIN_DATE_TIME','END_DATE_TIME'].includes(spec.columns[j]))sh.getRange(`${letter(j+1)}1:${letter(j+1)}${end}`).setNumberFormat('@');
 sh.getRange(`A1:${last}${end}`).values=[spec.headers,...rows];
 sh.getRange(`A1:${last}${end}`).format.font={name:'Aptos',size:10,color:'#243342'};
 sh.getRange(`A1:${last}${end}`).format.rowHeight=24;
 sh.getRange(`A1:${last}1`).format={fill:'#243c55',font:{bold:true,color:'#FFFFFF',size:10},wrapText:true,rowHeight:58,verticalAlignment:'center'};
 sh.tables.add(`A1:${last}${end}`,true,`Evidence${si+1}`);
 sh.freezePanes.freezeRows(1);sh.showGridLines=false;sh.tabColor=si<3?'#386c84':'#744c96';
 for(let j=0;j<spec.columns.length;j++){
  const key=spec.columns[j],col=letter(j+1),range=sh.getRange(`${col}2:${col}${end}`);
  const wide=/location|narrative|next_review|source_time_role|interpretation|affected_segment|match_category|verification|description/.test(key);
  sh.getRange(`${col}1:${col}${end}`).format.columnWidth=wide?48:/ids|urls|family/.test(key)?32:22;
  if(['start_local','closed_local','end_local'].includes(key))range.setNumberFormat('yyyy-mm-dd hh:mm');
  else if(/(^lat$|^lon$|end_lat|end_lon)/.test(key))range.setNumberFormat('0.000000');
  else if(/minutes|distance_m|heading_degrees|rank_cost/.test(key))range.setNumberFormat('0.0');
  else if(key.endsWith('_id')||key.endsWith('_node'))range.setNumberFormat('@');
  if(/maximum_lane_count_conflicts|maximum_lane_count_exceeds/.test(key))range.conditionalFormats.add('cellIs',{operator:'equal',formula:'TRUE',format:{fill:'#FFE5D9',font:{color:'#8E3018',bold:true}}});
 }
 console.log(spec.name,rows.length);
}
wb.recalculate();
console.log((await wb.inspect({kind:'region',sheetId:'Combined evidence',range:'A1:F5',maxChars:1800,tableMaxCellChars:50})).ndjson);
await (await SpreadsheetFile.exportXlsx(wb)).save(new URL('../deliverables/July8_2019_flood_evidence.xlsx',import.meta.url).pathname.replace(/^\/([A-Za-z]:)/,'$1'));
for(const name of ['Agency reports','Combined evidence']){
 const preview=await wb.render({sheetName:name,range:'A1:F8',scale:1.4,format:'png'});
 await fs.writeFile(new URL('../outputs/'+name.replaceAll(' ','_')+'_preview.png',import.meta.url),new Uint8Array(await preview.arrayBuffer()));
}
console.log('Workbook exported and previews rendered');
