"""One initial system/user pair, then assistant/tool history; audits remain local."""
import json,importlib,os
from copy import deepcopy
from pathlib import Path
from urllib.request import Request,urlopen
from agent.loop import validate_response
from .registry import load_catalog,digest

def create(task,rule_id=None,**config):
    b=next((b for b in load_catalog() if b['environment']['id']==task),None)
    if b is None:raise ValueError('Unknown task: '+task)
    module,function=b['environment']['factory'].split(':')
    return getattr(importlib.import_module(module),function)(b,rule_id if rule_id is not None else b['environment']['default_rule'],**config)
class Client:
    def __init__(self,url,model,key=None,max_tokens=4096,reasoning_effort=None):
        self.url=url.rstrip('/')+'/chat/completions';self.model=model;self.key=key;self.max_tokens=max_tokens;self.reasoning_effort=reasoning_effort;self.metadata={}
    def complete(self,messages,tools):
        body={'model':self.model,'messages':messages,'tools':tools,'max_tokens':self.max_tokens}
        if self.reasoning_effort:body['reasoning']={'effort':self.reasoning_effort}
        headers={'Content-Type':'application/json'}
        if self.key:headers['Authorization']='Bearer '+self.key
        with urlopen(Request(self.url,json.dumps(body).encode(),headers),timeout=600) as r:response=json.load(r)
        self.metadata={k:response[k] for k in ('id','model','provider','usage') if k in response}
        return response['choices'][0]['message']

def run(env,client,max_decisions=100,checkpoint=None,resume=None):
    if type(max_decisions) is not int or max_decisions<1:raise ValueError('Positive observer cap required')
    messages=env.messages();result={'schema':'agentmem.rollout.v1','task_id':env.bundle['environment']['id'],'rule_id':env.rule['id'],'rule_text':env.rule['rule_text'],'rules_sha256':env.bundle['rules_sha256'],'environment_sha256':env.bundle['environment_sha256'],'implementation_status':env.bundle['environment']['implementation_status'],'initial_input':{'messages':deepcopy(messages),'tools':deepcopy(env.tools)},'observer_cap':max_decisions,'replay_config':deepcopy(getattr(env,'replay_config',{})),'source_sha256':env.bundle.get('source_sha256',{}),'steps':[],'status':'running'}
    result['source_rule_text']=getattr(env,'source_rule_text',env.rule['rule_text'])
    if resume is not None:
        if digest(resume['initial_input'])!=digest(result['initial_input']) or resume['environment_sha256']!=result['environment_sha256'] or resume['rules_sha256']!=result['rules_sha256']:
            raise ValueError('Resume inputs or implementation changed')
        # Replay executed actions only, without API calls, and verify every transition.
        for row in resume['steps']:
            if 'result' not in row:raise ValueError('Cannot resume an incomplete environment transition')
            if digest(env.state())!=digest(row['state_before']):raise ValueError('Resume pre-state mismatch')
            if not row['result']['audit'].get('protocol_rejection'):
                call=row['history_output']['tool_calls'][0]
                replay=env.execute(call['function']['name'],json.loads(call['function']['arguments']))
                if digest(replay)!=digest(row['result']):raise ValueError('Resume tool result mismatch')
            if digest(env.state())!=digest(row['state_after']):raise ValueError('Resume post-state mismatch')
            messages.extend([deepcopy(row['history_output']),deepcopy(row['tool_message'])])
        result['steps']=deepcopy(resume['steps'])
        if env.done:
            result.update(status='success' if env.success else 'finished',success=env.success)
            env.close();return result
    try:
        for index in range(len(result['steps']),max_decisions):
            before=deepcopy(env.state())
            try:output=client.complete(deepcopy(messages),deepcopy(env.tools))
            except Exception as exc:
                result.update(status='api_error',error_type=type(exc).__name__,error_info=deepcopy(getattr(exc,'info',{})));break
            try:
                calls=validate_response(output)
                if len(calls)!=1:raise ValueError('Choose exactly one available tool call')
                call=calls[0];name=call['function']['name']
                def unique(pairs):
                    d={}
                    for k,v in pairs:
                        if k in d:raise ValueError('Duplicate argument')
                        d[k]=v
                    return d
                args=json.loads(call['function']['arguments'],object_pairs_hook=unique);env.validate(name,args)
            except Exception as exc:
                call={'id':f'rejection-{index}','type':'function','function':{'name':'__action_submission__','arguments':'{}'}}
                history={'role':'assistant','content':None,'tool_calls':[call]}
                reply={'public':{'error':'Invalid submission: choose one available tool with valid arguments.'},'audit':{'protocol_rejection':True,'error_type':type(exc).__name__}}
            else:
                history=output
                try:reply=env.execute(name,args)
                except Exception as exc:
                    result.update(status='environment_error',error_type=type(exc).__name__)
                    result['steps'].append({'t':index,'state_before':before,'output':output,'error_type':type(exc).__name__})
                    break
            feedback={'role':'tool','tool_call_id':call['id'],'content':json.dumps(reply['public'],ensure_ascii=False)}
            messages.extend([history,feedback]);result['steps'].append({'t':index,'state_before':before,'output':output,'history_output':history,'tool_message':feedback,'result':reply,'state_after':deepcopy(env.state()),'api_metadata':deepcopy(getattr(client,'metadata',{}))})
            if checkpoint:checkpoint(result)
            if env.done:result['status']='success' if env.success else 'finished';break
        else:result['status']='observer_cap'
        result['success']=env.success
        if checkpoint:checkpoint(result)
        return result
    finally:env.close()

def save(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2));tmp.replace(path)
