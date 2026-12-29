'use strict';
let report;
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
async function loadReport(){
 el('message').textContent='Loading verified pipeline output…';
 try{
 const res=await fetch('assets/demo-report.json');if(!res.ok)throw Error('Report unavailable');report=await res.json();
 el('results').hidden=false;el('metrics').replaceChildren();
 for(const [k,v] of [['Valid offers',report.summary.valid_offers],['Compared SKUs',report.summary.comparable_products],['Competitive SKUs',report.summary.multi_supplier_products],['Review / rejected',report.summary.review_items+report.summary.rejected_rows]]){const m=node('div','','metric');m.append(node('span',k),node('strong',v));el('metrics').append(m)}
 drawRows();el('review').replaceChildren();
 for(const q of [...report.review,...report.issues]){const d=node('details','');d.append(node('summary',(q.sku||q.source)+' — '+q.reason),node('pre',JSON.stringify(q,null,2)));el('review').append(d)}
 el('message').textContent='Verified sample: 3 documents · 13 offers · 2 exceptions. Select a row to see source prices.';
 }catch(e){el('message').textContent='Error: '+e.message;}
}
el('demo').addEventListener('click',loadReport);el('filter').addEventListener('change',()=>{if(report)drawRows()});
loadReport();
