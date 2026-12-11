"""One initial system/user pair, then assistant/tool history; audits remain local."""
import json,importlib,os
from copy import deepcopy
from pathlib import Path
from urllib.request import Request,urlopen
from jsonschema import ValidationError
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

def response_calls(output):
    """Validate transport structure without inventing or rewriting a tool call."""
    if not isinstance(output,dict) or output.get('role')!='assistant':
        raise ValueError('Expected an assistant message')
    calls=output.get('tool_calls')
    if not isinstance(calls,list) or not calls:
        raise ValueError('Response contains no tool call')
    ids=set()
    for call in calls:
        if not isinstance(call,dict) or call.get('type')!='function':
            raise ValueError('Expected function tool calls')
        cid=call.get('id');fn=call.get('function')
        if not isinstance(cid,str) or not cid or cid in ids:
            raise ValueError('Tool call IDs must be nonempty and unique')
        ids.add(cid)
        if not isinstance(fn,dict) or not isinstance(fn.get('name'),str) or not isinstance(fn.get('arguments'),str):
            raise ValueError('Tool name and JSON arguments must be strings')
    return calls


def argument_error(exc):
    if isinstance(exc,ValidationError):
        path='.'.join(str(x) for x in exc.absolute_path) or 'arguments'
        return f'Invalid argument {path}: {exc.message}. Follow the tool JSON Schema exactly; no action was executed.'
    return f'Invalid tool call: {exc}. No action was executed.'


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
                call=row.get('executed_call',row['history_output']['tool_calls'][0])
                replay=env.execute(call['function']['name'],json.loads(call['function']['arguments']))
                if digest(replay)!=digest(row['result']):raise ValueError('Resume tool result mismatch')
            if digest(env.state())!=digest(row['state_after']):raise ValueError('Resume post-state mismatch')
            messages.append(deepcopy(row['history_output']))
            messages.extend(deepcopy(row['tool_messages'] if 'tool_messages' in row else [row['tool_message']]))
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
                calls=response_calls(output)
            except ValueError as exc:
                # No valid call ID exists to attach a tool result to. Preserve the
                # raw response and stop technically, rather than fabricate history.
                result.update(status='protocol_error',error_type=type(exc).__name__,
                              error_info={'kind':'invalid_message','message':str(exc)},
                              rejected_output=deepcopy(output))
                break
            history=deepcopy(output)
            normalizations=[]
            executed_call=None
            try:
                if len(calls)!=1:raise ValueError('Submit exactly one tool call per decision, not multiple calls')
                call=calls[0];name=call['function']['name']
                def unique(pairs):
                    d={}
                    for k,v in pairs:
                        if k in d:raise ValueError('Duplicate argument: '+k)
                        d[k]=v
                    return d
                args=json.loads(call['function']['arguments'],object_pairs_hook=unique)
                if name not in [t['function']['name'] for t in env.tools]:
                    raise ValueError('Unknown tool '+repr(name)+'. Available tools: '+', '.join(t['function']['name'] for t in env.tools))
                # Restore unambiguous numeric key IDs without rewriting the
                # received model history. This adapter existed in the old Muse API lane.
                if env.bundle['environment']['id']=='keyrooms' and name in ('pickup','use') and isinstance(args,dict):
                    schema=next(t['function']['parameters']['properties'].get('key',{}) for t in env.tools if t['function']['name']==name)
                    value=args.get('key')
                    if schema.get('type')=='string' and type(value) is int and str(value) in schema.get('enum',[]):
                        normalizations.append({'field':'key','received':value,'executed':str(value),'reason':'declared-string-enum-key-id'})
                        args['key']=str(value)
                env.validate(name,args)
                executed_call=deepcopy(call)
                executed_call['function']['arguments']=json.dumps(args,ensure_ascii=False)
            except (ValueError,ValidationError) as exc:
                reply={'public':{'error':argument_error(exc)},'audit':{'protocol_rejection':True,'error_type':type(exc).__name__}}
            else:
                try:reply=env.execute(name,args)
                except Exception as exc:
                    result.update(status='environment_error',error_type=type(exc).__name__)
                    result['steps'].append({'t':index,'state_before':before,'output':output,'error_type':type(exc).__name__})
                    break
            feedbacks=[{'role':'tool','tool_call_id':c['id'],'content':json.dumps(reply['public'],ensure_ascii=False)} for c in calls]
            messages.extend([history,*feedbacks])
            row={'t':index,'state_before':before,'output':output,'history_output':history,'tool_messages':feedbacks,'result':reply,'state_after':deepcopy(env.state()),'api_metadata':deepcopy(getattr(client,'metadata',{}))}
            if executed_call is not None:row['executed_call']=executed_call
            if normalizations:row['argument_normalizations']=normalizations
            if len(feedbacks)==1:row['tool_message']=feedbacks[0]
            result['steps'].append(row)
            if checkpoint:checkpoint(result)
            if env.done:result['status']='success' if env.success else 'finished';break
        else:result['status']='observer_cap'
        result['success']=env.success
        if checkpoint:checkpoint(result)
        return result
    finally:env.close()

def save(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2));tmp.replace(path)
