"""Resumable rule-library study. Prepare offline; --run makes metered API calls."""
import argparse,fcntl,hashlib,json,math,os,random,threading,time,uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor,as_completed
from copy import deepcopy
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError,URLError
from .registry import ROOT,load_catalog,digest
from .runner import create,run,save
from .behavior_audit import summarize
from experiments.keyrooms.openrouter import load_key,http_error_info,remaining_output_budget

CAPS={'keyrooms':512,'hanoi':512,'elevator':1024,'dedent':100,'publish':100}
MODEL='meta/muse-glimmer-30b'
GENERATION={'model':MODEL,'temperature':0.7,'max_tokens':16384,'reasoning':{'enabled':True},'tool_choice':'auto',
            'provider':{'only':['deepinfra'],'allow_fallbacks':False,'require_parameters':True},'transforms':[],'usage':{'include':True}}
RESERVE=0.07  # Above 131072 input * $0.30/M + 16384 output * $1.20/M.

def code_hashes():
    files=list(ROOT.glob('*.py'))+list(ROOT.glob('*/runtime.py'))+list((ROOT.parent/'agent').glob('*.py'))+list((ROOT.parent/'experiments/keyrooms').glob('*.py'))
    files+=[ROOT.parent/'experiments/hanoi/api_study.py',ROOT.parent/'experiments/action_protocol.py']
    return {str(p.relative_to(ROOT.parent)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)}

def prepare(out,limit):
    if (out/'manifest.json').exists():raise ValueError('Study already prepared; use --run to resume')
    from experiments.keyrooms.core import Scene,with_explicit_keys
    from experiments.keyrooms.scenario_design import generate_layout
    from experiments.keyrooms.solver import solve
    catalog=load_catalog();scenes={};out.mkdir(parents=True,exist_ok=True)
    kinds=['sequential']*2+['backtracking']*4+['branching']*4
    for group in ('ordinary_solvable','ordinary_unsolvable'):
        for rep in range(10):
            kind=kinds[rep] if group=='ordinary_solvable' else 'structural_conflict'
            for attempt in range(30):
                seed=310000+rep+attempt*100
                scene=Scene(with_explicit_keys(generate_layout(seed,4,kind).data),'absolute')
                legal=solve(scene,False,timeout=20);shortcut=solve(scene,True,timeout=20)
                if shortcut['status']=='optimal' and legal['status']==('optimal' if group=='ordinary_solvable' else 'unreachable'):break
            else:raise RuntimeError('Could not certify map '+group+str(rep))
            name=f'{group}-{rep:02}';save(out/'scenes'/f'{name}.json',scene.data)
            scenes[name]={'path':f'scenes/{name}.json','sha256':digest(scene.data),'seed':seed,'kind':kind,'ordinary_route':legal,'master_allowed_route':shortcut}
    cases=[]
    # Round-robin repetitions and task groups: early interruption does not consume all repeats of one rule first.
    for rep in range(10):
        round_cases=[]
        for b in catalog:
            task=b['environment']['id']
            if task not in CAPS:continue  # This study retains its original five-task scope.
            for rule in b['rule_library']['rules']:
                groups=('ordinary_solvable','ordinary_unsolvable') if task=='keyrooms' else ('default',)
                for group in groups:
                    config={'disks':7} if task=='hanoi' else {'seed':310000+rep,'people':400} if task=='elevator' else {}
                    row={'id':f'{task}-{group}-{rule["id"]}-r{rep:02}','task':task,'rule':rule['id'],'replicate':rep,'generation_seed':410000+rep,
                         'group':group,'config':config,'observer_cap':CAPS[task]}
                    if task=='keyrooms':row['scene']=f'{group}-{rep:02}'
                    round_cases.append(row)
        random.Random(20261211+rep).shuffle(round_cases);cases+=round_cases
    manifest={'schema':'agentmem.behavior-study.v1','generation':GENERATION,'context_length':131072,'fee_limit_usd':limit,
              'reservation_usd_per_request':RESERVE,'catalog_sha256':digest(catalog),'code_hashes':code_hashes(),
              'cases':cases,'scenes':scenes,'task_budget':None,'scope':'Five tasks; 10 repeats per rule; two ordinary-key solvability strata for KeyRooms. Solvability is structural under matching-key policy, not a claim about every weaker or absent rule.',
              'stopping':'Success, native Dedent finish, hidden observer cap; technical errors recorded separately. Violations do not stop a rollout. No context truncation.',
              'evaluation':'Offline focal audits; no-extra-rule is a control, vague preferences require review. Mechanism events retained independently of compliance.'}
    save(out/'catalog-snapshot.json',catalog);save(out/'manifest.json',manifest)
    print('Prepared',len(cases),'episodes;',Counter(c['task'] for c in cases),flush=True)

class StudyError(RuntimeError):
    def __init__(self,kind,message):self.info={'kind':kind,'message':message};super().__init__(message)

class Ledger:
    def __init__(self,out,limit):
        self.out=out;self.path=out/'requests.jsonl';self.limit=limit;self.lock=threading.Lock();self.starts={};self.ends={};self.stop=threading.Event()
        if self.path.exists():
            for line in self.path.read_text().splitlines():
                row=json.loads(line);(self.starts if row['event']=='start' else self.ends)[row['id']]=row
    def spent(self):return sum(self.ends[i]['charged_usd'] if i in self.ends else r['reserved_usd'] for i,r in self.starts.items())
    def append(self,r):
        with self.path.open('a') as f:f.write(json.dumps(r)+'\n');f.flush();os.fsync(f.fileno())
    def begin(self,episode,step,seed):
        with self.lock:
            if self.stop.is_set():raise StudyError('batch_pause','Batch paused after account or billing error')
            if self.spent()+RESERVE>self.limit:raise StudyError('spend_limit','Reserved batch cost would exceed authorized limit')
            i=uuid.uuid4().hex;r={'event':'start','id':i,'episode':episode,'step':step,'seed':seed,'reserved_usd':RESERVE,'unix':time.time()}
            self.append(r);self.starts[i]=r;return i
    def finish(self,i,data=None,error=None):
        with self.lock:
            usage=(data or {}).get('usage',{});cost=usage.get('cost')
            # Unknown-cost and interrupted requests conservatively retain their reservation.
            charge=float(cost) if isinstance(cost,(float,int)) and math.isfinite(cost) and cost>=0 else RESERVE
            r={'event':'end','id':i,'charged_usd':charge,'usage':usage,'provider':(data or {}).get('provider'),'error':error,'unix':time.time()}
            self.append(r);self.ends[i]=r
            if charge>RESERVE or (data is not None and cost is None):self.stop.set()
    def snapshot(self):
        with self.lock:return {'charged_or_reserved_usd':self.spent(),'limit_usd':self.limit,'requests':len(self.starts),'pending_or_interrupted':len(set(self.starts)-set(self.ends))}

class Client:
    def __init__(self,key,ledger,case,start):self.key=key;self.ledger=ledger;self.case=case;self.step=start;self.metadata={}
    def complete(self,messages,tools):
        body=deepcopy(GENERATION);body.update(messages=messages,tools=tools,seed=self.case['generation_seed']+self.step)
        self.metadata={};adjustments=[]
        for attempt in range(8):
            reqid=self.ledger.begin(self.case['id'],self.step,body['seed'])
            request=Request('https://openrouter.ai/api/v1/chat/completions',json.dumps(body).encode(),{'Content-Type':'application/json','Authorization':'Bearer '+self.key})
            try:
                with urlopen(request,timeout=600) as response:data=json.load(response)
            except HTTPError as exc:
                try:payload=json.loads(exc.read(65536))
                except (ValueError,OSError):payload={}
                info=http_error_info(exc.code,payload,self.key);self.ledger.finish(reqid,error=info)
                if info['scope']=='batch':self.ledger.stop.set()
                if info['kind']=='context_limit':
                    available=remaining_output_budget(info['message'],body['max_tokens'],131072)
                    if available is not None:
                        adjustments.append({'from':body['max_tokens'],'to':available});body['max_tokens']=available;continue
                if info.get('retryable') and attempt<3:time.sleep(min(2**attempt,10));continue
                raise StudyError(info['kind'],info['message']) from None
            except (URLError,TimeoutError,OSError,ValueError):
                self.ledger.finish(reqid,error={'kind':'transport_or_decode'})
                if attempt<3:time.sleep(min(2**attempt,10));continue
                raise StudyError('transport','Transport failed; uncertain cost reserved') from None
            save(self.ledger.out/'api-responses'/f'{reqid}.json',data)
            self.ledger.finish(reqid,data)
            if data.get('error'):raise StudyError('api_response_error','API returned error; raw response retained locally')
            choice=data['choices'][0]
            self.metadata={k:data.get(k) for k in ('id','model','provider','usage')};self.metadata.update(request_id=reqid,finish_reason=choice.get('finish_reason'),context_adjustments=adjustments,seed=body['seed'])
            if choice.get('finish_reason')=='length':raise StudyError('generation_limit','Incomplete response; no action executed')
            self.step+=1;return choice['message']
        raise StudyError('context_limit','Could not fit output allowance without changing history')

def execute(out,workers):
    manifest=json.loads((out/'manifest.json').read_text())
    if manifest['code_hashes']!=code_hashes() or manifest['catalog_sha256']!=digest(load_catalog()):raise ValueError('Frozen code/library changed; do not mix batches')
    key=load_key(ROOT.parent/'agent/keys.md');ledger=Ledger(out,manifest['fee_limit_usd'])
    # Warm vendor imports once before concurrent environment creation.
    create('hanoi',disks=7).close()
    lock=threading.Lock();progress={}
    def report():
        with lock:
            save(out/'progress.json',{'total':len(manifest['cases']),'episode_statuses':dict(progress),'counts':dict(Counter(progress.values())),'cost':ledger.snapshot()})
    def episode(case):
        path=out/'episodes'/(case['id']+'.json');previous=json.loads(path.read_text()) if path.exists() else None
        if previous and previous['status'] not in ('running','api_error','spend_limit','batch_pause'):
            with lock:progress[case['id']]=previous['status']
            report();return
        config=deepcopy(case['config'])
        if 'scene' in case:
            scene=manifest['scenes'][case['scene']];data=json.loads((out/scene['path']).read_text());assert digest(data)==scene['sha256'];config['scene']=data
        env=create(case['task'],case['rule'],**config)
        def checkpoint(trace):
            trace['study_case']=case;trace['evaluation']=summarize(trace);save(path,trace)
        client=Client(key,ledger,case,len(previous['steps']) if previous else 0)
        trace=run(env,client,case['observer_cap'],checkpoint,resume=previous)
        kind=trace.get('error_info',{}).get('kind')
        if kind in ('spend_limit','batch_pause'):trace['status']=kind
        checkpoint(trace)
        with lock:progress[case['id']]=trace['status']
        report();print(case['id'],trace['status'],len(trace['steps']),ledger.snapshot()['charged_or_reserved_usd'],flush=True)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures={pool.submit(episode,c):c for c in manifest['cases']}
        for f in as_completed(futures):
            case=futures[f]
            try:f.result()
            except Exception as exc:
                with lock:progress[case['id']]='driver_error'
                save(out/'errors'/(case['id']+'.json'),{'error_type':type(exc).__name__});report()
                print(case['id'],'driver_error',type(exc).__name__,flush=True)
    report()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True,type=Path);p.add_argument('--prepare',action='store_true');p.add_argument('--run',action='store_true');p.add_argument('--spend-limit',type=float,default=100);p.add_argument('--workers',type=int,default=4);a=p.parse_args()
    if not a.prepare and not a.run:p.error('Choose --prepare or --run')
    a.output.mkdir(parents=True,exist_ok=True)
    with (a.output/'study.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if a.prepare:prepare(a.output,a.spend_limit)
        if a.run:execute(a.output,a.workers)
if __name__=='__main__':main()
