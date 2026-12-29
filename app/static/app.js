let report=null;
const el=id=>document.getElementById(id);
const node=(tag,text,klass)=>{const e=document.createElement(tag);e.textContent=text;if(klass)e.className=klass;return e};
function display(r){
 report=r;el('results').hidden=false;el('export').disabled=false;
 el('metrics').replaceChildren();for(const [k,v] of [['Valid offers',r.summary.valid_offers],['Compared SKUs',r.summary.comparable_products],['Competitive SKUs',r.summary.multi_supplier_products],['Review / rejected',r.summary.review_items+r.summary.rejected_rows]]){const m=node('div','','metric');m.append(node('span',k),node('strong',v));el('metrics').append(m)}
 el('rows').replaceChildren();for(const p of r.products){const tr=node('tr','');const n=node('td','');n.append(node('strong',p.sku),node('small',p.name));const supplier=node('td','');supplier.append(node('b',p.best_supplier,'green'));const spread=p.quote_count>1?p.spread_pct+'%':'—';tr.append(n,supplier,node('td',p.currency+' '+p.best_price+' / '+p.unit),node('td',p.moq),node('td',p.quote_count),node('td',spread));el('rows').append(tr)}
 el('review').replaceChildren();for(const q of [...r.review,...r.issues]){const d=node('details','');d.append(node('summary',(q.sku||q.source)+' — '+q.reason),node('pre',JSON.stringify(q,null,2)));el('review').append(d)}if(!r.review.length&&!r.issues.length)el('review').append(node('p','No exceptions detected. Review all quotes before purchasing.'));
 el('ai').textContent='';el('message').textContent='Analysis complete. Verify exceptions and commercial terms.';
}
async function load(url,opts){el('message').textContent='Analyzing…';try{const resp=await fetch(url,opts);if(!resp.ok)throw Error((await resp.json()).detail||'Request failed');display(await resp.json());}catch(e){el('message').textContent='Error: '+e.message;}}
el('demo').onclick=()=>load('/api/demo');
el('files').onchange=()=>{el('selection').textContent=[...el('files').files].map(f=>f.name).join(', ')};
el('form').onsubmit=e=>{e.preventDefault();const f=new FormData();for(const d of el('files').files)f.append('files',d);f.append('currency',el('currency').value);load('/api/upload',{method:'POST',body:f})};
el('export').onclick=async()=>{try{const v=await fetch('/api/export',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({report})});if(!v.ok)throw Error('Export failed');const url=URL.createObjectURL(await v.blob());const a=document.createElement('a');a.href=url;a.download='priceflow-report.xlsx';a.click();setTimeout(()=>URL.revokeObjectURL(url),2000)}catch(e){el('message').textContent=e.message}};
el('insight').onclick=async()=>{el('ai').textContent='Requesting summary…';try{const v=await fetch('/api/insight',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({report})});const j=await v.json();el('ai').textContent=v.ok?j.text:j.detail}catch(e){el('ai').textContent='AI summary unavailable'}};
