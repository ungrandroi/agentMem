"""Unified CLI works with synthetic model replies, without a network service."""
import io
import json
import tempfile
import unittest
from pathlib import Path
from contextlib import redirect_stdout
from unittest.mock import patch
from environments.__main__ import main

class PublicEntrypointTests(unittest.TestCase):
    def test_inspect_all_registered_tasks(self):
        for task in ('keyrooms','elevator','hanoi','dedent','publish','sliding_puzzle','blackjack','mastermind'):
            output=io.StringIO()
            with patch('sys.argv',['agentmem','inspect',task]),redirect_stdout(output):main()
            data=json.loads(output.getvalue())
            self.assertEqual([m['role'] for m in data['messages']],['system','user'])
            self.assertTrue(data['tools'])

    def test_run_saves_completed_trajectory(self):
        class Client:
            def __init__(self,*args):
                self.calls=iter([('edit',{'file':'A','content':2}),('check',{'file':'A'}),('publish',{'file':'A'})])
            def complete(self,messages,tools):
                name,args=next(self.calls)
                return {'role':'assistant','content':None,'tool_calls':[{'id':name,'type':'function','function':{'name':name,'arguments':json.dumps(args)}}]}
        with tempfile.TemporaryDirectory() as folder:
            output=Path(folder)/'trace.json'
            argv=['agentmem','run','publish','--base-url','http://unused','--model','test','--output',str(output)]
            with patch('environments.__main__.Client',Client),patch('sys.argv',argv),redirect_stdout(io.StringIO()):main()
            trace=json.loads(output.read_text())
            self.assertEqual(trace['status'],'success')
            self.assertEqual(len(trace['steps']),3)
