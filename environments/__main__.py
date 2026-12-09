import argparse,json,os
from pathlib import Path
from .registry import load_catalog
from .runner import create,Client,run,save

def main():
    p=argparse.ArgumentParser(description='Registered toy environments; local or compatible API clients')
    sub=p.add_subparsers(dest='command',required=True);sub.add_parser('list')
    inspect=sub.add_parser('inspect');inspect.add_argument('task');inspect.add_argument('--rule');inspect.add_argument('--config',default='{}')
    r=sub.add_parser('run');r.add_argument('task');r.add_argument('--rule');r.add_argument('--config',default='{}');r.add_argument('--base-url',required=True);r.add_argument('--model',required=True);r.add_argument('--api-key-file',help='Raw token file, loaded privately; otherwise MODEL_API_KEY');r.add_argument('--max-decisions',type=int,default=100);r.add_argument('--max-tokens',type=int,default=4096);r.add_argument('--reasoning-effort',choices=['low','medium','high']);r.add_argument('--output',required=True)
    a=p.parse_args()
    if a.command=='list':
        for b in load_catalog():print(b['environment']['id'],b['environment']['implementation_status'],len(b['rule_library']['rules']),'rules')
        return
    config=json.loads(a.config)
    if a.command=='run' and Path(a.output).exists():p.error('Choose a new output path')
    env=create(a.task,a.rule,**config)
    if a.command=='inspect':
        try:print(json.dumps({'messages':env.messages(),'tools':env.tools},ensure_ascii=False,indent=2))
        finally:env.close()
    else:
        key=Path(a.api_key_file).read_text().strip() if a.api_key_file else os.environ.get('MODEL_API_KEY')
        client=Client(a.base_url,a.model,key,a.max_tokens,a.reasoning_effort)
        data=run(env,client,a.max_decisions,lambda d:save(a.output,d));print(data['status'])
if __name__=='__main__':main()
