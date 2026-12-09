"""Generate/score against a registered library. API calls require --run.
Requests and raw responses are resumable; --apply updates the canonical rule file.
"""
import argparse,json,random,urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from .registry import ROOT,load_catalog,digest

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('task');p.add_argument('--output',required=True);p.add_argument('--run',action='store_true');p.add_argument('--apply',action='store_true');p.add_argument('--key-file',default='agent/keys.md');p.add_argument('--anthropic',default='anthropic/claude-fable-5.2');p.add_argument('--openai',default='openai/gpt-6.2-astra-pro');a=p.parse_args()
 b=next(b for b in load_catalog() if b['environment']['id']==a.task);lib=b['rule_library'];out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
 spec=json.loads((ROOT.parent/'docs/ai-agent-research/toy-examples-overview/specificity-prompts.json').read_text());models={'anthropic':a.anthropic,'openai':a.openai};targets=[.35,.9,-.35,-.9]
 def save(name,d):(out/name).write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
 manifest={'task':a.task,'rules_sha256':digest(lib),'models':models,'targets':targets}
 if (out/'manifest.json').exists() and json.loads((out/'manifest.json').read_text())!=manifest:p.error('Output directory belongs to a different library/model configuration; use a new directory')
 save('manifest.json',manifest)
 def call(vendor,phase,system,payload):
  request={'model':models[vendor],'messages':[{'role':'system','content':system+' Return JSON only.'},{'role':'user','content':json.dumps(payload,ensure_ascii=False)}],'max_tokens':16000,'reasoning':{'effort':'high'},'usage':{'include':True}}
  name=f'{vendor}-{phase}';reqfile=out/(name+'.request.json');resfile=out/(name+'.response.json')
  if reqfile.exists() and json.loads(reqfile.read_text())!=request:raise ValueError('Frozen request mismatch')
  save(name+'.request.json',request)
  if not a.run:return None
  if resfile.exists():response=json.loads(resfile.read_text())
  else:
   from experiments.keyrooms.openrouter import load_key
   key=load_key(Path(a.key_file));req=urllib.request.Request('https://openrouter.ai/api/v1/chat/completions',json.dumps(request).encode(),{'Content-Type':'application/json','Authorization':'Bearer '+key})
   try:
    with urllib.request.urlopen(req,timeout=900) as r:response=json.load(r)
   except Exception as exc:
    save(name+'.error.json',{'error_type':type(exc).__name__});raise RuntimeError(name+' failed; no credentials logged') from None
   save(name+'.response.json',response)
  content=response['choices'][0]['message']['content'].strip()
  if content.startswith('```'):content=content.split('\n',1)[1].rsplit('```',1)[0]
  result=json.loads(content);save(name+'.parsed.json',result);return result
 reference=next(r['rule_text'] for r in lib['rules'] if r['id']==b['environment']['default_rule'])
 def generate(v):
  d=call(v,'generate',spec['generator_system'],{'context':lib['context'],'reference_rule':reference,'requested_targets':targets,'output':{'rules':[spec['generator_output']]},'instructions':'Generate exactly four English rules, one per target in the requested order: positive and negative, two each. Include concise summary_zh. Keep tool mechanics, goal and fixed context unchanged. Mark semantic scope changes; targets are not actual ratings.'})
  if d is None:return []
  rows=d['rules'];assert len(rows)==4
  for i,(r,t) in enumerate(zip(rows,targets)):
   assert r['requested_signed_specificity']==t and isinstance(r['rule_text'],str) and r['rule_text'].strip()
   r.update(id=f'{out.name}-{v}-{i}',direction='positive' if t>0 else 'negative',origin=models[v],untested=True)
  return rows
 with ThreadPoolExecutor(max_workers=2) as pool:generated=list(pool.map(generate,models))
 if not a.run:print('Prepared generation requests only; add --run to call APIs.');return
 queue=lib['rules']+[r for group in generated for r in group]
 if len({r['id'] for r in queue})!=len(queue):raise ValueError('Duplicate rule IDs; choose a new output name')
 shuffled=queue.copy();random.Random(20261208).shuffle(shuffled);mapping={f'R{i:03}':r['id'] for i,r in enumerate(shuffled)}
 blind=[{'id':k,'candidate_rule':r['rule_text']} for k,r in zip(mapping,shuffled)];save('blind-id-map.json',mapping)
 def judge(v):
  d=call(v,'judge',spec['scorer_system'],{'context':lib['context'],'candidates':blind,'output':{'ratings':[dict(spec['scorer_output'],id='anonymous ID')]},'instructions':'Rate every rule once; short justifications in Chinese. Do not force mixed clauses onto one signed score.'})
  rr=d['ratings'];assert len(rr)==len(queue) and {r['id'] for r in rr}==set(mapping)
  for r in rr:
   score=r['signed_specificity'];clarity=r['clarity'];direction=r['direction']
   if direction=='mixed':assert score is None
   else:assert isinstance(score,(float,int)) and -1<=score<=1 and 0<=clarity<=1 and abs(score-{'positive':1,'negative':-1,'absent':0}[direction]*clarity)<1e-6
   r['rule_id']=mapping[r['id']]
  return v,{r['rule_id']:r for r in rr}
 with ThreadPoolExecutor(max_workers=2) as pool:judges=dict(pool.map(judge,models))
 for r in queue:r['scores']={v:j[r['id']] for v,j in judges.items()}
 updated={**lib,'models':models,'rules':queue};save('rules.json',updated)
 if a.apply:(ROOT/b['directory']/'rules.json').write_text(json.dumps(updated,ensure_ascii=False,indent=2)+'\n')
 print('Saved',len(queue),'rated rules; applied:',a.apply)
if __name__=='__main__':main()
