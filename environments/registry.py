"""Discover environment/rule bundles without importing GPU or model dependencies."""
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def load_catalog(root=ROOT):
    bundles=[];seen=set()
    for manifest in sorted(Path(root).glob('*/environment.json')):
        env=json.loads(manifest.read_text());task=env['id']
        if task in seen:raise ValueError('Duplicate task: '+task)
        seen.add(task)
        if not task or any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789_-' for c in task):raise ValueError('Invalid task ID')
        def read_local(name):
            path=(manifest.parent/env[name]).resolve()
            if manifest.parent.resolve() not in path.parents:raise ValueError('Bundle path escapes directory')
            return path.read_text()
        library=json.loads(read_local('rules'))
        if library['task_id']!=task:raise ValueError('Task/rule mismatch')
        rules=library['rules'];ids=[r['id'] for r in rules]
        if len(set(ids))!=len(ids):raise ValueError('Duplicate rule IDs: '+task)
        if sum(r['direction']=='absent' for r in rules)!=1:raise ValueError('Exactly one zero rule required')
        for r in rules:
            if r['direction'] not in ('positive','negative','absent'):raise ValueError('Invalid rule direction')
            if not isinstance(r['rule_text'],str):raise ValueError('Rule text must be a string')
            if (r['direction']=='absent') != (r['rule_text']==''):raise ValueError('Zero rule must be empty')
        preview=read_local('preview');tools=read_local('tool_preview')
        dependencies=[manifest.parent/'runtime.py',ROOT/'common.py',ROOT/'runner.py']
        dependencies += [ROOT.parent/source for source in env.get('sources',[]) if source.endswith('.py')]
        hashes={str(p.relative_to(ROOT.parent)):hashlib.sha256(p.read_bytes()).hexdigest() for p in dependencies if p.is_file()}
        bundles.append({'environment':env,'rule_library':library,'preview_html':preview,'tools_html':tools,'directory':manifest.parent.name,'source_sha256':hashes,'rules_sha256':digest(library),'environment_sha256':digest({'definition':env,'preview':preview,'tools':tools,'source_sha256':hashes})})
    return sorted(bundles,key=lambda b:(b['environment'].get('order',100),b['environment']['id']))
