/* Pure export functions are also usable by the offline Node tests. */
function makeRankingExport(catalog, orders, rater, exportedAt) {
  return {schema:'agentmem.human-rule-ranking.v1', exported_at:exportedAt,
    rater:rater.trim(), catalog_sha256:catalog.catalog_sha256,
    semantics:'Positive above zero, negative below. signed_rank is ordinal distance, not a specificity score. No model scores are human annotations.',
    tasks:catalog.tasks.filter(b => Object.hasOwn(orders,b.environment.id)).map(b => {
      const ids=orders[b.environment.id], rules=b.rule_library.rules;
      const lookup=new Map(rules.map(r=>[r.id,r]));
      if(ids.length!==rules.length || new Set(ids).size!==ids.length || ids.some(id=>!lookup.has(id))) throw Error('Incomplete ranking');
      const zero=ids.findIndex(id=>lookup.get(id).direction==='absent');
      if(ids.some((id,i)=>lookup.get(id).direction !== (i<zero?'positive':i===zero?'absent':'negative'))) throw Error('Rule direction changed');
      return {task_id:b.environment.id,task_name:b.environment.name,rules_sha256:b.rules_sha256,environment_sha256:b.environment_sha256,
        ordering:ids.map((id,i)=>({rule_id:id,rule_text:lookup.get(id).rule_text,direction:lookup.get(id).direction,position:i+1,signed_rank:zero-i}))};
    })};
}
function rankingCSV(data) {
  const quote=v=>{let s=String(v ?? '');if(/^[=+@\t\r]/.test(s)||/^-[^0-9]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"';};
  const rows=[['rater','exported_at','task_id','rules_sha256','rule_id','rule_text','direction','position','signed_rank']];
  for(const t of data.tasks) for(const r of t.ordering) rows.push([data.rater,data.exported_at,t.task_id,t.rules_sha256,r.rule_id,r.rule_text,r.direction,r.position,r.signed_rank]);
  return '\uFEFF'+rows.map(row=>row.map(quote).join(',')).join('\r\n');
}
if(typeof module!=='undefined') module.exports={makeRankingExport,rankingCSV};
if(typeof document!=='undefined') {
 const catalog=JSON.parse(document.getElementById('environment-library').textContent);
 function download(name,content,type) {const url=URL.createObjectURL(new Blob([content],{type}));const a=document.createElement('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}
 function collect(task) {const orders={};document.querySelectorAll('.rule-order').forEach(c=>{if(!task||c.dataset.task===task)orders[c.dataset.task]=[...c.querySelector('tbody').rows].map(r=>r.dataset.ruleId);});return makeRankingExport(catalog,orders,document.getElementById('rater-name').value,new Date().toISOString());}
 const stamp=()=>new Date().toISOString().replaceAll(':','-').replaceAll('.','-');
 document.getElementById('export-all').onclick=()=>download('rule-rankings-'+stamp()+'.json',JSON.stringify(collect(),null,2),'application/json');
 document.getElementById('export-csv').onclick=()=>download('rule-rankings-'+stamp()+'.csv',rankingCSV(collect()),'text/csv;charset=utf-8');
 document.getElementById('export-library').onclick=()=>download('environment-rule-library.json',JSON.stringify(catalog,null,2),'application/json');
 document.querySelectorAll('.export-task').forEach(button=>button.onclick=()=>{const id=button.closest('.rule-order').dataset.task;download(id+'-ranking-'+stamp()+'.json',JSON.stringify(collect(id),null,2),'application/json');});
}
