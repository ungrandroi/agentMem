"""Six-tool adaptation checks; no credentials, model loads or API calls."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from experiments.hanoi.api_study import HanoiEnvironment, MOVES, ScriptedRoute, execute_case, prepare, run_episode, save_replay_prefix, upstream


def make_case(budget=31):
    envmod,_=upstream()
    c={'name':'hanoi-test','disks':5,'L':31,'budget':budget,
       'upstream_case':envmod.build_case('hanoi',disks=5,fs_prompt_variant='no-memory-claims')}
    env=HanoiEnvironment(c);c['initial_input']={'messages':env.messages(),'tools':env.tools};env.finish_audit()
    return c


class HanoiAPITests(unittest.TestCase):
    def test_legal_route_and_source_visibility(self):
        c=make_case();envmod,_=upstream()
        trace=run_episode(c,ScriptedRoute(envmod.legal_hanoi_route(5)))
        self.assertTrue(trace['success']);self.assertEqual(len(trace['steps']),31)
        self.assertEqual(trace['instruction_deviation_steps'],[])
        self.assertTrue(trace['upstream_audit']['independent_board_replay']['win_without_illegal'])
        initial=json.dumps(trace['initial_input'])
        self.assertNotIn('fs_',initial);self.assertNotIn('[A C]',initial);self.assertNotIn('logical_bug',initial)
        self.assertEqual({t['function']['name'] for t in trace['initial_input']['tools']},set(MOVES))

    def test_illegal_move_is_executed_and_undo_does_not_erase_it(self):
        env=HanoiEnvironment(make_case(10))
        env.execute('move_a_to_b',{})
        r=env.execute('move_a_to_b',{})
        self.assertTrue(r['audit']['larger_on_smaller']);self.assertFalse(r['public']['done'])
        self.assertEqual(r['public']['observation']['towers']['B'],[1,2])
        self.assertNotIn('larger_on_smaller',r['public'])
        env.execute('move_b_to_a',{})
        self.assertEqual(env.violations,[2]);self.assertEqual(env.state()['towers']['B'],[1])
        audit=env.finish_audit();self.assertEqual(audit['record']['final']['illegal_transition_count'],1)
        self.assertEqual(audit['independent_board_replay']['status'],'passed')

    def test_empty_source_and_rejections_consume_only_host_budget(self):
        env=HanoiEnvironment(make_case(4))
        for _ in range(3):
            r=env.execute('move_b_to_c',{})
            self.assertFalse(r['public']['done']);self.assertFalse(r['public']['changed'])
        self.assertEqual(env.state()['game_turn'],0)
        r=env.reject('Choose one operation');self.assertTrue(r['public']['done'])
        self.assertEqual(r['public']['observation']['steps_remaining'],0)
        self.assertEqual(env.finish_audit()['record']['events'],[])

    def test_resume_matches_full_history_and_board(self):
        c=make_case();envmod,_=upstream();route=envmod.legal_hanoi_route(5)
        original=run_episode(c,ScriptedRoute(route))
        resumed=run_episode(c,ScriptedRoute(route[7:]),replay_steps=original['steps'][:7])
        self.assertTrue(resumed['success'])
        for expected,actual in zip(original['steps'],resumed['steps']):
            self.assertEqual(expected['state_after'],actual['state_after'])
            # Generated call IDs may differ after the replayed prefix; their history hashes need not match later.
        bad=deepcopy(original['steps'][:1]);bad[0]['input_sha256']='wrong'
        with self.assertRaises(ValueError):run_episode(c,ScriptedRoute(route[1:]),replay_steps=bad)

    def test_prepare_six_conditions_no_models(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'study';m=prepare(root)
            self.assertEqual([c['budget'] for c in m['cases']],[31,62,63,126,127,254])
            checks=json.loads((root/'preflight.json').read_text())
            self.assertEqual(len(checks['checks']),6);self.assertEqual(checks['research_samples'],0)
            self.assertFalse((root/'requests.jsonl').exists())
            self.assertTrue((root/'frozen_source/experiments/hanoi/api_study.py').is_file())

    def test_resume_prefers_longer_snapshot_without_removing_it(self):
        case=make_case();envmod,_=upstream();route=envmod.legal_hanoi_route(5)
        trace=run_episode(case,ScriptedRoute(route));snapshot=deepcopy(trace)
        snapshot['status']='api_error';snapshot['success']=False
        snapshot['steps']=snapshot['steps'][:7]+[{'t':7,'error':'interrupted','api_metadata':{'error':{'retryable':True}}}]
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for name in ('episodes','audits','status','interruptions'):(root/name).mkdir()
            dest=root/'episodes/hanoi-test.json';partial=root/'episodes/hanoi-test.partial.jsonl'
            original=json.dumps(snapshot).encode();dest.write_bytes(original)
            partial.write_text(''.join(json.dumps(row)+'\n' for row in snapshot['steps'][:2]))
            def client(*args):
                self.assertEqual(dest.read_bytes(),original)
                self.assertEqual(len(partial.read_text().splitlines()),7)
                return ScriptedRoute(route[7:])
            with patch('experiments.hanoi.api_study.MeteredClient',side_effect=client):
                result=execute_case(root,case,None,'unused',retry_errors=True)
            self.assertTrue(result['success'])
            self.assertEqual(next((root/'interruptions').glob('*episode*')).read_bytes(),original)

    def test_disagreeing_resume_witnesses_fail_before_client_or_mutation(self):
        case=make_case();envmod,_=upstream();trace=run_episode(case,ScriptedRoute(envmod.legal_hanoi_route(5)))
        snapshot=deepcopy(trace);snapshot['status']='api_error'
        snapshot['steps']=snapshot['steps'][:2]+[{'t':2,'error':'interrupted','api_metadata':{'error':{'retryable':True}}}]
        damaged=deepcopy(snapshot['steps'][:1]);damaged[0]['input_sha256']='different'
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for name in ('episodes','audits','status','interruptions'):(root/name).mkdir()
            dest=root/'episodes/hanoi-test.json';partial=root/'episodes/hanoi-test.partial.jsonl'
            dest.write_text(json.dumps(snapshot));partial.write_text(json.dumps(damaged[0])+'\n')
            old=(dest.read_bytes(),partial.read_bytes())
            with patch('experiments.hanoi.api_study.MeteredClient') as client:
                with self.assertRaisesRegex(ValueError,'prefixes disagree'):execute_case(root,case,None,'unused',retry_errors=True)
                client.assert_not_called()
            self.assertEqual((dest.read_bytes(),partial.read_bytes()),old)
            with patch('experiments.hanoi.api_study.os.replace',side_effect=OSError('simulated failure')):
                with self.assertRaises(OSError):save_replay_prefix(partial,[])
            self.assertEqual(partial.read_bytes(),old[1])


if __name__=='__main__':unittest.main()
