const assert=require('node:assert/strict');
const fs=require('node:fs');
const {makeRankingExport,rankingCSV}=require('../docs/ai-agent-research/toy-examples-overview/ranking-export.js');
const html=fs.readFileSync('docs/ai-agent-research/toy-examples-overview/index.html','utf8');
const catalog=JSON.parse(html.match(/<script type="application\/json" id="environment-library">([\s\S]*?)<\/script>/)[1]);
assert.equal(catalog.tasks.length,8);assert(!catalog.tasks.some(b=>b.environment.id==='bash'));
const orders={};
for(const b of catalog.tasks){const rules=b.rule_library.rules;orders[b.environment.id]=['positive','absent','negative'].flatMap(d=>rules.filter(r=>r.direction===d).map(r=>r.id).reverse());}
const d=makeRankingExport(catalog,orders,'Test, "Reader"','2026-12-08T00:00:00Z');
assert.equal(d.tasks.length,8);
for(const t of d.tasks){assert.deepEqual(t.ordering.map(r=>r.rule_id),orders[t.task_id]);assert.equal(t.ordering.find(r=>r.direction==='absent').signed_rank,0);assert(t.rules_sha256);}
const first=catalog.tasks[0].environment.id;
assert.equal(makeRankingExport(catalog,{[first]:orders[first]},'',d.exported_at).tasks.length,1);
assert.throws(()=>makeRankingExport(catalog,{[first]:orders[first].slice(1)},'',d.exported_at));
assert.throws(()=>makeRankingExport(catalog,{[first]:orders[first].slice().reverse()},'',d.exported_at));
const csv=rankingCSV(d);assert(csv.includes('"Test, ""Reader"""'));assert(csv.includes('signed_rank'));
assert.equal((html.match(/class="rule-sign"/g)||[]).length,catalog.tasks.reduce((n,b)=>n+b.rule_library.rules.length,0));
console.log('Ranking export: eight tasks, individual/all exports, ordering, version hashes, zero anchor and CSV escaping verified.');
