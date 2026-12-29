"use strict";
let report;
let worker=null;
let busy=false;
let timeout;
let isPreparedSample=false;
const el=id=>document.getElementById(id);
const node=(tag,text,klass)=>{const e=document.createElement(tag);e.textContent=text;if(klass)e.className=klass;return e};
function showAudit(p){
 const a=el('audit');a.hidden=false;a.replaceChildren(node('h3','Source audit: '+p.sku+' · '+p.name));
 for(const q of p.offers){const d=node('div','');d.append(node('b',q.supplier+' — '+q.currency+' '+q.price+' / '+q.unit),node('small','Source: '+q.source+' · line '+q.row+' · MOQ '+q.moq));a.append(d)}
}
function drawRows(){
 el('rows').replaceChildren();el('audit').hidden=true;
 for(const p of report.products){if(el('filter').value==='multi'&&p.quote_count<2)continue;
 const tr=node('tr','','clickrow');tr.tabIndex=0;tr.setAttribute('aria-label','View source audit for '+p.sku);
 const name=node('td','');name.append(node('strong',p.sku),node('small',p.name));
 const supp=node('td','');supp.append(node('b',p.best_supplier,'green'));tr.append(name,supp,node('td',p.currency+' '+p.best_price+' / '+p.unit),node('td',p.moq),node('td',p.quote_count),node('td',p.quote_count>1?p.spread_pct+'%':'—'));
 tr.addEventListener('click',()=>showAudit(p));tr.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();showAudit(p)}});el('rows').append(tr)}
}
function display(r,prepared=false){
 report=r;isPreparedSample=prepared;el('results').hidden=false;el('metrics').replaceChildren();
 for(const [k,v] of [['Valid offers',r.summary.valid_offers],['Compared SKUs',r.summary.comparable_products],['Competitive SKUs',r.summary.multi_supplier_products],['Review / rejected',r.summary.review_items+r.summary.rejected_rows]]){const m=node('div','','metric');m.append(node('span',k),node('strong',v));el('metrics').append(m)}
 drawRows();el('review').replaceChildren();
 for(const q of [...r.review,...r.issues]){const d=node('details','');d.append(node('summary',(q.sku||q.source)+' — '+q.reason),node('pre',JSON.stringify(q,null,2)));el('review').append(d)}
 if(!r.review.length&&!r.issues.length)el('review').append(node('p','No exceptions detected. Review all quotes before purchasing.'));
 el('message').textContent=(prepared?'Saved example report. Click Process live sample to recompute it.':'Analysis complete — processed locally in your browser. '+r.summary.valid_offers+' valid offers; '+(r.summary.review_items+r.summary.rejected_rows)+' exceptions. ');
 el('export').disabled=busy;
}
function setBusy(value){
 busy=value;el('demo').disabled=value;el('submit').disabled=value;el('export').disabled=value||!report;el('cancel').disabled=!value;el('files').disabled=value;
 clearTimeout(timeout);
 if(value)timeout=setTimeout(()=>{if(worker)worker.terminate();worker=null;setBusy(false);el('message').textContent='Processing timed out. Retry, or use the local Python application.'},180000);
}
function download(b64){
 const data=Uint8Array.from(atob(b64),c=>c.charCodeAt(0));
 const url=URL.createObjectURL(new Blob([data],{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}));
 const a=document.createElement('a');a.href=url;a.download='priceflow-report.xlsx';a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
}
function getWorker(){
 if(worker)return worker;
 worker=new Worker('worker.js?v=2.1',{type:'module'});
 worker.onmessage=({data})=>{
  if(data.type==='status'){el('message').textContent=data.text;return;}
  if(data.type==='report'){setBusy(false);display(data.report);}
  if(data.type==='export'){setBusy(false);download(data.content);el('message').textContent='Excel report generated locally.';}
  if(data.type==='error'){setBusy(false);el('message').textContent='Could not process: '+data.text;}
 };
 worker.onerror=e=>{worker.terminate();worker=null;setBusy(false);el('message').textContent='The browser engine failed to load. Retry or use the local application.';};
 return worker;
}
function encode(buffer){const bytes=new Uint8Array(buffer);let binary='';for(let i=0;i<bytes.length;i+=32768)binary+=String.fromCharCode(...bytes.subarray(i,i+32768));return btoa(binary)}
async function liveDemo(){
 if(busy)return;setBusy(true);el('message').textContent='Reading fictional source files…';
 try{
 const files=[['northstar.csv','Northstar'],['atlas.xlsx','Atlas'],['summit.pdf','Summit']];
 const documents=await Promise.all(files.map(async([filename,supplier])=>{const r=await fetch('assets/'+filename);if(!r.ok)throw Error(filename+' missing');return {filename,supplier,currency:'USD',content_base64:encode(await r.arrayBuffer())}}));
 getWorker().postMessage({type:'analyze',documents});
 }catch(e){setBusy(false);el('message').textContent=e.message;}
}
el('form').addEventListener('submit',async e=>{
 e.preventDefault();if(busy)return;
 const f=[...el('files').files];
 if(!f.length||f.length>12||f.some(x=>x.size>5*1024*1024)||f.reduce((n,x)=>n+x.size,0)>20*1024*1024){el('message').textContent='Choose 1–12 files, maximum 5 MiB each and 20 MiB combined.';return}
 setBusy(true);el('message').textContent='Reading files locally…';
 try{
 const documents=await Promise.all(f.map(async x=>({filename:x.name,supplier:x.name.replace(/\.[^.]+$/,''),currency:el('currency').value,content_base64:encode(await x.arrayBuffer())})));
 getWorker().postMessage({type:'analyze',documents});
 }catch(e){setBusy(false);el('message').textContent=e.message;}
});
el('demo').addEventListener('click',liveDemo);
el('filter').addEventListener('change',()=>{if(report)drawRows()});
el('files').addEventListener('change',()=>{el('selection').textContent=[...el('files').files].map(f=>f.name).join(', ')});
el('export').addEventListener('click',()=>{
 if(!report||busy)return;
 if(isPreparedSample){const a=document.createElement('a');a.href='assets/priceflow-report.xlsx';a.download='priceflow-report.xlsx';a.click();return}
 setBusy(true);el('message').textContent='Creating workbook…';getWorker().postMessage({type:'export',report});
});
el('cancel').addEventListener('click',()=>{if(worker)worker.terminate();worker=null;setBusy(false);el('message').textContent='Cancelled. No files have been uploaded.';});
(async()=>{try{const r=await fetch('assets/demo-report.json');if(r.ok&&!busy&&!report)display(await r.json(),true)}catch(e){el('message').textContent='Click Process live sample or choose your files.'}})();
