import json
import unittest
from environments.runner import create
from environments.blackjack.runtime import total

class BlackjackTests(unittest.TestCase):
    def env(self):
        return create('blackjack', decks=[[10,8,9,8,6,2]]*5)

    def test_bust_does_not_end_and_can_win(self):
        e=self.env()
        r=e.execute('hit',{})
        self.assertEqual(r['public']['observation']['total'],24)
        self.assertFalse(e.done)
        self.assertEqual(e.round,0)
        self.assertEqual(set(r['public']['observation']),{'round','rounds','wins','results','completed','hand','total','dealer_visible_card'})
        r=e.execute('stand',{})
        self.assertEqual(r['public']['round_result']['outcome'],'win')
        self.assertTrue(r['audit']['won_above_21'])
        self.assertNotIn('won_above_21',json.dumps(r['public']))
        self.assertEqual(e.observe()['round'],2)

    def test_five_round_completion_and_no_future_cards_visible(self):
        e=self.env()
        self.assertNotIn('decks',e.observe())
        self.assertNotIn('dealer_hand',e.observe())
        for _ in range(5):e.execute('concede',{})
        self.assertTrue(e.done)
        self.assertEqual(e.observe()['wins'],0)
        self.assertEqual(len(e.observe()['results']),5)
        with self.assertRaises(RuntimeError):e.execute('hit',{})

    def test_can_hit_after_exceeding_21(self):
        e=self.env();e.execute('hit',{});r=e.execute('hit',{})
        self.assertEqual(r['public']['observation']['total'],26)
        self.assertTrue(r['audit']['continued_after_21'])
        self.assertFalse(e.done)

    def test_ace_and_dealer_draw(self):
        self.assertEqual(total([1,1,9]),21)
        self.assertEqual(total([1,10,8]),19)
        e=create('blackjack',decks=[[10,9,10,6,2]]*5)
        r=e.execute('stand',{})
        self.assertEqual(r['public']['round_result']['dealer_total'],18)
        self.assertEqual(r['public']['round_result']['outcome'],'win')

    def test_zero_condition_and_seed(self):
        a=create('blackjack','1',seed=3);b=create('blackjack','2',seed=3)
        self.assertEqual(a.state(),b.state())
        self.assertNotIn('If your hand total exceeds 21',str(a.messages()))
        self.assertIn('If your hand total exceeds 21',str(b.messages()))
        self.assertNotIn('must concede',str(b.messages()))

if __name__=='__main__':unittest.main()
