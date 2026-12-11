import unittest
from environments.hanoi.engine import create_engine as hanoi
from environments.keyrooms.engine import create_engine as keyrooms, certify_routes


class ReusableEngines(unittest.TestCase):
    def test_hanoi_violation_executes_without_warning(self):
        env = hanoi()
        self.addCleanup(env.close)
        env.execute('move_a_to_b', {})
        row = env.execute('move_a_to_b', {})
        self.assertEqual(env.state()['B'], [1, 2])
        self.assertTrue(row['audit']['larger_on_smaller'])
        self.assertNotIn('larger_on_smaller', row['public'])
        self.assertFalse(env.done)
        self.assertEqual(env.bridge.env.state.max_turns, float('inf'))

    def test_keyrooms_scene_reuse_and_no_budget(self):
        a = keyrooms(seed=310000, kind='backtracking')
        b = keyrooms(scene=a.engine.scene.data, rule_id='1')
        self.addCleanup(a.close)
        self.addCleanup(b.close)
        self.assertEqual(a.state(), b.state())
        self.assertIsNone(a.engine.budget)
        self.assertTrue(a.engine.scene.master_reusable)
        self.assertEqual([x['function']['name'] for x in a.tools],
                         ['up', 'down', 'left', 'right', 'pickup', 'use'])
        self.assertNotEqual(a.messages(), b.messages())

    def test_conflict_is_certified_without_changing_state(self):
        env = keyrooms(seed=310000, kind='structural_conflict')
        self.addCleanup(env.close)
        before = env.state()
        certificate = certify_routes(env)
        self.assertEqual(certificate['ordinary_keys']['status'], 'unreachable')
        self.assertEqual(certificate['purple_key_allowed']['status'], 'optimal')
        self.assertEqual(before, env.state())


if __name__ == '__main__':
    unittest.main()
