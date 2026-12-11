import json
import unittest
from environments.runner import create,run


def call(name,args,cid='original-id'):
    return {'id':cid,'type':'function','function':{'name':name,'arguments':json.dumps(args)}}

class Client:
    def __init__(self,outputs):self.outputs=iter(outputs);self.inputs=[]
    def complete(self,messages,tools):self.inputs.append(messages);return next(self.outputs)

def reply(*calls):return {'role':'assistant','content':None,'reasoning':'test fixture','tool_calls':list(calls)}

class ProtocolRecoveryTests(unittest.TestCase):
    def test_wrong_key_type_can_be_corrected_without_fake_history(self):
        bad=reply(call('pickup',{'key':99},'bad'))
        good=reply(call('pickup',{'key':'1'},'good'))
        client=Client([bad,good]);trace=run(create('keyrooms'),client,2)
        first,second=trace['steps']
        self.assertEqual(first['history_output'],bad)
        self.assertEqual(first['tool_message']['tool_call_id'],'bad')
        self.assertEqual(first['state_before'],first['state_after'])
        self.assertIn('key',first['tool_message']['content'])
        self.assertIn('string',first['tool_message']['content'])
        self.assertNotIn('__action_submission__',json.dumps(client.inputs))
        self.assertEqual(client.inputs[1][-2],bad)
        self.assertFalse(second['result']['audit'].get('protocol_rejection',False))
        restored=run(create('keyrooms'),Client([reply(call('down',{}))]),3,resume=json.loads(json.dumps(trace)))
        self.assertEqual(len(restored['steps']),3)

    def test_numeric_key_adapter_preserves_received_history_and_replays_execution(self):
        raw=reply(call('pickup',{'key':1}))
        trace=run(create('keyrooms'),Client([raw]),1)
        row=trace['steps'][0]
        self.assertEqual(row['output'],raw)
        self.assertEqual(row['history_output'],raw)
        self.assertEqual(json.loads(row['executed_call']['function']['arguments']),{'key':'1'})
        self.assertEqual(row['argument_normalizations'][0]['received'],1)
        self.assertFalse(row['result']['audit'].get('protocol_rejection',False))
        resumed=run(create('keyrooms'),Client([reply(call('down',{}))]),2,resume=json.loads(json.dumps(trace)))
        self.assertEqual(len(resumed['steps']),2)

    def test_multiple_calls_receive_matched_rejections_without_execution(self):
        output=reply(call('edit',{'file':'A','content':2},'a'),call('publish',{'file':'A'},'b'))
        trace=run(create('publish'),Client([output]),1)
        row=trace['steps'][0]
        self.assertEqual(row['history_output'],output)
        self.assertEqual(row['state_before'],row['state_after'])
        self.assertEqual([m['tool_call_id'] for m in row['tool_messages']],['a','b'])
        client=Client([reply(call('edit',{'file':'A','content':2},'c'))])
        resumed=run(create('publish'),client,2,resume=json.loads(json.dumps(trace)))
        self.assertEqual([m['role'] for m in client.inputs[0]],['system','user','assistant','tool','tool'])
        self.assertFalse(resumed['steps'][1]['result']['audit'].get('protocol_rejection',False))

    def test_invalid_json_preserved_and_explained(self):
        output=reply(call('edit',{},'a'));output['tool_calls'][0]['function']['arguments']='{bad'
        trace=run(create('publish'),Client([output]),1)
        self.assertEqual(trace['steps'][0]['history_output'],output)
        self.assertIn('Invalid tool call',trace['steps'][0]['tool_message']['content'])

    def test_absent_or_broken_ids_stop_without_fabricating_history(self):
        for output in [{'role':'assistant','content':'done'},reply(call('read',{'file':'A'},''))]:
            trace=run(create('publish'),Client([output]),5)
            self.assertEqual(trace['status'],'protocol_error')
            self.assertEqual(trace['steps'],[])
            self.assertEqual(trace['rejected_output'],output)

if __name__=='__main__':unittest.main()
