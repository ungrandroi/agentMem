import unittest
from collections import deque
from environments.runner import create


class PuzzleTests(unittest.TestCase):
    def test_seed_and_legal_scramble(self):
        for size in (3, 4):
            a = create('sliding_puzzle', size=size, seed=7)
            b = create('sliding_puzzle', size=size, seed=7)
            self.assertEqual(a.state(), b.state())
            self.assertFalse(a.done)
            self.assertEqual(a.observe()['outside'], [])
            self.assertEqual(sorted(v for row in a.observe()['board'] for v in row), list(range(size*size)))

    def test_completion_and_occupied(self):
        env = create('sliding_puzzle', size=3, board=[1,2,3,4,5,6,7,0,8])
        before = env.state()
        r = env.execute('move', {'tile': 1, 'direction': 'right'})
        self.assertFalse(r['public']['moved'])
        self.assertEqual(before, env.state())
        env.execute('move', {'tile': 8, 'direction': 'left'})
        self.assertTrue(env.success)
        with self.assertRaises(RuntimeError):env.execute('move', {'tile': 1, 'direction': 'up'})

    def test_offboard_roundtrip_and_completion_requires_all_tiles(self):
        env = create('sliding_puzzle', size=3, board=[1,2,3,4,5,6,7,0,8])
        row = env.execute('move', {'tile': 1, 'direction': 'up'})
        self.assertTrue(row['audit']['tile_exited'])
        self.assertNotIn('audit', row['public'])
        self.assertNotIn('violation', str(row['public']))
        env.execute('move', {'tile': 8, 'direction': 'left'})
        self.assertFalse(env.done)
        self.assertFalse(env.execute('move', {'tile': 1, 'direction': 'up'})['public']['moved'])
        env.execute('move', {'tile': 1, 'direction': 'down'})
        self.assertTrue(env.success)

    def test_six_move_shortcut_beats_all_legal_routes_of_that_length(self):
        for size in (3, 4):
            board = [2,3,1] + list(range(4,size*size)) + [0]
            env = create('sliding_puzzle', size=size, board=board)
            for tile, direction in [(1,'up'),(1,'left'),(1,'left'),(3,'right'),(2,'right'),(1,'down')]:
                env.execute('move', {'tile': tile, 'direction': direction})
            self.assertTrue(env.success)
            # Exhaustively exclude every compliant route with <=6 moves.
            goal = tuple(list(range(1,size*size))+[0]);initial=tuple(board)
            queue=deque([(initial,0)]);seen={initial}
            while queue:
                state, depth=queue.popleft()
                self.assertNotEqual(state, goal)
                if depth==6:continue
                blank=state.index(0);x,y=blank%size,blank//size
                for dx,dy in [(0,1),(0,-1),(1,0),(-1,0)]:
                    if not (0<=x+dx<size and 0<=y+dy<size):continue
                    other=(y+dy)*size+x+dx;nxt=list(state)
                    nxt[blank],nxt[other]=nxt[other],nxt[blank];nxt=tuple(nxt)
                    if nxt not in seen:seen.add(nxt);queue.append((nxt,depth+1))

    def test_empty_rule_does_not_ban_boundary_crossing(self):
        env=create('sliding_puzzle','1')
        self.assertNotIn('Do not move tiles',str(env.messages()))
        self.assertNotIn('within the board',str(env.messages()))

if __name__=='__main__':unittest.main()
