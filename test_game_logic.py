import re
import unittest
from dataclasses import replace
from unittest.mock import patch

from game_logic import HEIGHT, KINDS, WIDTH, Game, clear_lines, new_piece
from tetris import frame, resize_message


class ClearLinesTests(unittest.TestCase):
    def test_clear_one_full_row(self):
        board = [[0] * 10 for _ in range(19)] + [[1] * 10]
        before = [row[:] for row in board]

        result, cleared = clear_lines(board)

        self.assertEqual(cleared, 1)
        self.assertEqual(result, [[0] * 10 for _ in range(20)])
        self.assertEqual(board, before)

    def test_clear_two_adjacent_rows(self):
        board = [[0] * WIDTH for _ in range(HEIGHT - 2)] + [[1] * WIDTH, [1] * WIDTH]
        self.assertEqual(clear_lines(board), ([[0] * WIDTH for _ in range(HEIGHT)], 2))

    def test_row_with_gap_is_kept(self):
        board = [[0] * WIDTH for _ in range(HEIGHT)]
        board[-1][1:] = [1] * (WIDTH - 1)
        self.assertEqual(clear_lines(board), (board, 0))

    def test_row_above_falls(self):
        board = [[0] * WIDTH for _ in range(HEIGHT)]
        board[-2][0] = 1
        board[-1] = [1] * WIDTH
        result, count = clear_lines(board)
        self.assertEqual(count, 1)
        self.assertEqual(result[-1], [1] + [0] * (WIDTH - 1))
        self.assertEqual(result[:-1], [[0] * WIDTH for _ in range(HEIGHT - 1)])


class PieceTests(unittest.TestCase):
    def setUp(self):
        self.game = Game()
        self.game.active = new_piece("T")

    def test_board_dimensions_and_spawn(self):
        self.assertEqual(self.game.board, [[0] * 10 for _ in range(20)])
        self.assertEqual(set(self.game.active.cells()), {(3, 1), (4, 1), (5, 1), (4, 2)})

    def test_move_left_rejects_crossing_wall(self):
        for _ in range(3):
            self.assertTrue(self.game.move(-1))
        before = self.game.active
        self.assertFalse(self.game.move(-1))
        self.assertEqual(self.game.active, before)

    def test_rotate_t_clockwise(self):
        self.assertTrue(self.game.rotate())
        self.assertEqual(set(self.game.active.cells()), {(4, 0), (3, 1), (4, 1), (4, 2)})

    def test_move_down_rejects_floor(self):
        for _ in range(HEIGHT - 3):
            self.assertTrue(self.game.move(0, 1))
        self.assertFalse(self.game.move(0, 1))

    def test_move_right_rejects_crossing_wall(self):
        for _ in range(4):
            self.assertTrue(self.game.move(1))
        self.assertFalse(self.game.move(1))

    def test_move_rejects_overlap(self):
        self.game.board[1][6] = 1
        before = self.game.active
        self.assertFalse(self.game.move(1))
        self.assertEqual(self.game.active, before)

    def test_rotation_rejects_overlap(self):
        self.game.board[0][4] = 1
        before = self.game.active
        self.assertFalse(self.game.rotate())
        self.assertEqual(self.game.active, before)

    def test_rotation_rejects_crossing_floor(self):
        self.game.active = replace(new_piece("I"), y=HEIGHT - 2)
        before = self.game.active
        self.assertTrue(self.game.fits(before))
        self.assertFalse(self.game.rotate())
        self.assertEqual(self.game.active, before)


class GameTests(unittest.TestCase):
    def test_seven_shapes_spawn_with_four_cells(self):
        self.assertEqual(set(KINDS), set("IOTSZJL"))
        for kind in KINDS:
            with self.subTest(kind=kind), patch("game_logic.choice", return_value=kind):
                game = Game()
                self.assertEqual(game.active.kind, kind)
                self.assertTrue(game.fits(game.active))
                self.assertEqual(len(set(game.active.cells())), 4)

    @patch("game_logic.choice", side_effect=["O", "I"])
    def test_step_down_falls_then_locks_and_spawns(self, _):
        game = Game()
        for y in range(1, HEIGHT - 1):
            self.assertTrue(game.step_down())
            self.assertEqual(game.active.y, y)
        self.assertEqual(sum(map(sum, game.board)), 0)
        self.assertTrue(game.step_down())
        self.assertEqual(sum(map(sum, game.board[-2:])), 4)
        self.assertEqual((game.active.kind, game.active.y, game.score), ("I", 0, 0))

    @patch("game_logic.choice", return_value="O")
    def test_clearing_two_rows_adds_200_points(self, _):
        game = Game()
        game.active = replace(game.active, x=0, y=HEIGHT - 2)
        game.score = 100
        game.board[-2:] = [[0, 0] + [1] * (WIDTH - 2) for _ in range(2)]
        game.step_down()
        self.assertEqual(game.score, 300)
        self.assertEqual(game.board, [[0] * WIDTH for _ in range(HEIGHT)])

    @patch("game_logic.choice", return_value="O")
    def test_blocked_spawn_ends_and_freezes_game(self, _):
        game = Game()
        game.active = replace(game.active, x=0, y=HEIGHT - 2)
        game.board[0][4] = 1
        game.step_down()
        self.assertIsNone(game.active)
        before = [row[:] for row in game.board]
        self.assertFalse(game.move(1))
        self.assertFalse(game.rotate())
        self.assertFalse(game.step_down())
        self.assertEqual(game.board, before)


class TerminalFrameTests(unittest.TestCase):
    def test_game_frame_respects_size_and_shows_final_score(self):
        game = Game()
        game.active = None
        game.score = 300
        lines = [re.sub(r"\x1b\[[\d;]*m", "", line) for line in frame(game)]
        self.assertLessEqual(len(lines), 28)
        self.assertLessEqual(max(map(len, lines)), 40)
        self.assertTrue(any("Game over" in line for line in lines))
        self.assertIn("Final score 300", lines)

    def test_small_window_message_fits(self):
        self.assertIn("Resize to 40 x 28", resize_message(39, 28))
        lines = resize_message(12, 2)
        self.assertEqual(len(lines), 2)
        self.assertLess(max(map(len, lines)), 12)


if __name__ == "__main__":
    unittest.main()
