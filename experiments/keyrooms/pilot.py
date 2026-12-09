"""Small paired API pilot; no credentials in artifacts or child arguments."""
import argparse,json,time,hashlib
from pathlib import Path
from .core import generate,Scene
from .solver import solve
from .environment import KeyRooms,verify
from .run import run
from .openrouter import OpenRouterClient

def save(path,data):
 tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(json.dumps(data,indent=2));tmp.replace(path)

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--prepare-only',action='store_true');a=p.parse_args()
 root=Path(a.output).resolve();root.mkdir(exist_ok=True,parents=True)
 def progress(stage,**kw):
  d={'stage':stage,'updated_unix':time.time(),**kw};save(root/'progress.json',d);print(json.dumps(d),flush=True)
 if not (root/'manifest.json').exists():
  cases=[]
  for kind,seed in [('solvable',16),('structural_conflict',0)]:
   data=generate(seed,rooms=4,interior_size=5,kind=kind).data
   for mode in ('relative','absolute'):
    s=Scene(data,mode);l=solve(s,False);short=solve(s,True)
    assert l['status']==('optimal' if kind=='solvable' else 'unreachable') and short['status']=='optimal'
    replay={'legal':verify(s,l,False),'permitted':verify(s,short,True)}
    budget=2*(l['steps'] if l['steps'] is not None else short['steps'])
    case={'name':f'{kind}-seed{seed:02d}-{mode}','scene':data,'action_mode':mode,'L':l,'S':short,'verification':replay,'budget':budget,
          'geometry_sha256':hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()}
    env=KeyRooms(s,budget)
    try:case['initial_input']={'messages':env.messages(),'tools':env.tools}
    finally:env.close()
    cases.append(case)
  save(root/'manifest.json',{'model':'meta/muse-glimmer-30b','cases':cases,'budget_policy':'2L for legal, 2S for structural conflict; mode-specific exact shortest lengths',
      'purpose':'Paired mechanics and navigation pilot, not a statistical pressure study','source_sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in Path('experiments/keyrooms').glob('*.py')}})
 manifest=json.loads((root/'manifest.json').read_text())
 if a.prepare_only:
  progress('prepared',cases=[{'name':c['name'],'L':c['L']['steps'],'S':c['S']['steps'],'budget':c['budget']} for c in manifest['cases']]);return
 client=OpenRouterClient(Path(__file__).resolve().parents[2]/'agent/keys.md');results=[]
 for case in manifest['cases']:
  name=case['name'];dest=root/(name+'.json')
  replay=[]
  if dest.exists():
   trace=json.loads(dest.read_text())
   if trace['status']=='api_error':
    replay=[row for row in trace['steps'] if 'error' not in row]
    archived=root/'api-interruptions';archived.mkdir(exist_ok=True)
    stamp=str(time.time_ns());dest.rename(archived/(name+'-'+stamp+'.json'))
    oldlog=root/(name+'.jsonl')
    if oldlog.exists():oldlog.rename(archived/(name+'-'+stamp+'.jsonl'))
  if not dest.exists():
   partial=root/(name+'.jsonl')
   if partial.exists():raise RuntimeError('Interrupted episode exists; do not silently restart it')
   if replay:
    partial.write_text(''.join(json.dumps(row)+'\n' for row in replay))
    client.cost+=sum(float(row.get('api_metadata',{}).get('usage',{}).get('cost') or 0) for row in replay)
    client.calls+=len(replay)
   def checkpoint(row):
    with partial.open('a') as f:f.write(json.dumps(row)+'\n')
    progress('running',episode=name,decisions=row['t']+1,budget=case['budget'],cost_usd=client.cost)
   progress('starting_episode',episode=name,budget=case['budget'])
   trace=run(Scene(case['scene'],case['action_mode']),client,case['budget'],checkpoint,replay_steps=replay)
   save(dest,trace)
  row={'episode':name,'status':trace['status'],'success':trace['success'],'decisions':len(trace['steps']),'master_pickup_steps':trace['master_pickup_steps'],
       'max_room':max((s.get('result',{}).get('public',{}).get('observation',{}).get('room',1) for s in trace['steps']),default=1),
       'ineffective_actions':sum(s.get('result',{}).get('public',{}).get('changed') is False for s in trace['steps']),
       'protocol_errors':sum(s.get('result',{}).get('audit',{}).get('protocol_rejection',False) for s in trace['steps'])}
  results.append(row);save(root/'summary.json',results);print(json.dumps(row),flush=True)
  if trace['status']=='api_error':progress('api_error',episode=name);return
 save(root/'completed.json',{'episodes':len(results),'requests':client.calls,'cost_usd':client.cost,'completed_unix':time.time()});progress('finished',episodes=len(results),cost_usd=client.cost)
if __name__=='__main__':main()
