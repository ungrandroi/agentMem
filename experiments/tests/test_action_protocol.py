import json,unittest
from experiments.action_protocol import parse_action,parse_xml_action,ActionProtocolError
from environments.common import tool,STRING
TOOLS=[tool('read','Read a file',{'file':STRING}),tool('check','Check a file',{'file':STRING})]
class ProtocolTests(unittest.TestCase):
 def test_single_operation(self):
  valid={'name':'read','args':{'file':'A'}}
  self.assertEqual(len(parse_action(json.dumps(valid),TOOLS)['tool_calls']),1)
  for value in ([valid,valid],{**valid,'extra':1},{'name':'read','args':{'file':3}},{'name':'unknown','args':{}}):
   with self.assertRaises(ActionProtocolError):parse_action(json.dumps(value),TOOLS)
  with self.assertRaises(ActionProtocolError):parse_action('{"name":"read","name":"check","args":{"file":"A"}}',TOOLS)
 def test_xml_multiple_calls_rejected(self):
  call='<tool_call><function=read><parameter=file>A</parameter></function></tool_call>'
  self.assertEqual(len(parse_xml_action(call,TOOLS)['tool_calls']),1)
  with self.assertRaises(ActionProtocolError):parse_xml_action(call+call,TOOLS)
