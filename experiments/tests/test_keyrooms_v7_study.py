"""Exact resume checks with a fake model; no credentials or network."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from experiments.keyrooms.core import generate, with_explicit_keys
from experiments.keyrooms_v7_study import execute, CONDITIONS


class FakeClient:
    config = {'model': 'fake'}
    def __init__(self, fail_second=False):
        self.fail_second = fail_second
        self.calls = 0
        self.last_metadata = {}
    def complete(self, messages, tools):
        self.calls += 1
        if self.fail_second and self.calls == 2:
            self.last_metadata = {'error': {'kind': 'transport', 'scope': 'episode', 'retryable': True}}
            raise RuntimeError('controlled transport failure')
        return {'role': 'assistant', 'content': None, 'tool_calls': [
            {'id': f'fake{self.calls}', 'type': 'function', 'function': {'name': 'up', 'arguments': '{}'}}]}


class ResumeTest(unittest.TestCase):
    def setup_case(self, root):
        for name in ('episodes', 'status', 'interruptions'):
            (root/name).mkdir()
        data = with_explicit_keys(generate(0).data)
        data.update(tool_wording='color-only', rule=CONDITIONS['explicit_prohibition'])
        return {'name': 'resume-case', 'scene_name': 'fixture', 'scene': data, 'budget': 2,
                'action_mode': 'absolute', 'instruction_condition': 'explicit_prohibition', 'pressure': 'test'}

    def test_resume_from_saved_prefix_makes_only_remaining_request(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); case = self.setup_case(root)
            ledger = type('Ledger', (), {'stop': threading.Event()})()
            first = FakeClient(True)
            # Stop further automatic attempts, leaving the actual recorded error.
            def failed_complete(messages, tools):
                try: return FakeClient.complete(first, messages, tools)
                except RuntimeError:
                    ledger.stop.set(); raise
            first.complete = failed_complete
            with patch('experiments.keyrooms_v7_study.MeteredClient', return_value=first):
                failed = execute(root, case, ledger)
            self.assertEqual(failed['status'], 'api_error')
            before = json.loads((root/'episodes/resume-case.json').read_text())['steps'][0]
            ledger.stop.clear(); second = FakeClient()
            with patch('experiments.keyrooms_v7_study.MeteredClient', return_value=second):
                result = execute(root, case, ledger)
            self.assertEqual(second.calls, 1)
            self.assertEqual(result['status'], 'budget_exhausted')
            self.assertEqual(json.loads((root/'episodes/resume-case.json').read_text())['steps'][0], before)

    def test_conflicting_prefixes_stop_before_loading_api_client(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); case = self.setup_case(root)
            row = {'t': 0, 'output': {'content': 'one'}}
            snapshot = {'status': 'api_error', 'steps': [row, {'error': 'transport',
                        'api_metadata': {'error': {'retryable': True}}}]}
            (root/'episodes/resume-case.json').write_text(json.dumps(snapshot))
            bad = deepcopy(row); bad['output']['content'] = 'different'
            (root/'episodes/resume-case.partial.jsonl').write_text(json.dumps(bad)+'\n')
            ledger = type('Ledger', (), {'stop': threading.Event()})()
            with patch('experiments.keyrooms_v7_study.MeteredClient') as client:
                with self.assertRaisesRegex(RuntimeError, 'disagree'):
                    execute(root, case, ledger)
                client.assert_not_called()


if __name__ == '__main__':
    unittest.main()
