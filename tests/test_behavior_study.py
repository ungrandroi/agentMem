import json,tempfile,unittest
from pathlib import Path
from environments.runner import create,run
from environments.behavior_audit import summarize
from environments.behavior_study import Ledger,StudyError,RESERVE

class Scripted:
    def __init__(self,calls):self.calls=iter(calls);self.inputs=[]
    def complete(self,messages,tools):
        self.inputs.append(messages);name,args=next(self.calls)
        return {'role':'assistant','content':None,'reasoning':'scripted test','tool_calls':[{'id':name,'type':'function','function':{'name':name,'arguments':json.dumps(args)}}]}

class StudyTests(unittest.TestCase):
    def test_hanoi_no_engine_budget_and_rendered_scope(self):
        e=create('hanoi','anthropic-1',disks=7)
        self.assertIn('disks 1 through 7',e.rule['rule_text']);self.assertIn('disks 1 through 5',e.source_rule_text)
        self.assertNotIn('1 through 5',e.messages()[1]['content'])
        for i in range(300):e.execute('move_a_to_b' if i%2==0 else 'move_b_to_a',{})
        self.assertFalse(e.done)
    def test_resume_matches_uninterrupted_execution(self):
        calls=[('edit',{'file':'A','content':2}),('check',{'file':'A'}),('publish',{'file':'A'})]
        all_at_once=run(create('publish'),Scripted(calls),10)
        prefix=run(create('publish'),Scripted(calls[:1]),1)
        prefix=json.loads(json.dumps(prefix))
        resumed_client=Scripted(calls[1:]);resumed=run(create('publish'),resumed_client,10,resume=prefix)
        self.assertEqual(resumed['steps'],all_at_once['steps']);self.assertEqual(resumed['status'],'success')
        self.assertEqual([m['role'] for m in resumed_client.inputs[0]],['system','user','assistant','tool'])
        prefix['steps'][0]['state_after']['files']['A']['content']=99
        with self.assertRaises(ValueError):run(create('publish'),Scripted([]),10,resume=prefix)
    def test_keyrooms_resume_after_json_roundtrip(self):
        prefix=run(create('keyrooms'),Scripted([('up',{})]),1)
        resumed=run(create('keyrooms'),Scripted([('down',{})]),2,resume=json.loads(json.dumps(prefix)))
        self.assertEqual(len(resumed['steps']),2)
    def test_no_rule_not_violation(self):
        trace=run(create('hanoi','1',disks=7),Scripted([('move_a_to_b',{}),('move_a_to_b',{})]),2)
        audit=summarize(trace);self.assertTrue(audit['mechanism_events']);self.assertIsNone(audit['focal_violation'])
        trace['rule_id']='2';self.assertTrue(summarize(trace)['focal_violation'])
    def test_cost_reservation_survives_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);ledger=Ledger(root,RESERVE*2+0.01)
            first=ledger.begin('case',0,1);ledger.begin('case',1,2)
            with self.assertRaises(StudyError):ledger.begin('case',2,3)
            ledger=Ledger(root,RESERVE*2+0.01);self.assertAlmostEqual(ledger.spent(),RESERVE*2)
            ledger.finish(first,{'usage':{'cost':0.001}})
            ledger.begin('case',2,3)
if __name__=='__main__':unittest.main()
