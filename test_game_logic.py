import re
import unittest
from dataclasses import replace
from unittest.mock import Mock, patch

from game_logic import HEIGHT, KINDS, WIDTH, Game, clear_lines, new_piece
from tetris import Match, frame, match_frame, read_key, resize_message


def prepare_double_clear(game):
    game.board[-2:] = [[0, 0] + [1] * (WIDTH - 2) for _ in range(2)]
    game.active = replace(new_piece("O"), x=0, y=HEIGHT - 2)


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
    def test_combo_doubles_each_clear_after_the_first(self, _):
        game = Game()
        game.board[-6:] = [[0, 0] + [1] * (WIDTH - 2) for _ in range(6)]
        for expected_streak, expected_score in ((1, 200), (2, 600), (3, 1000)):
            game.active = replace(game.active, x=0, y=HEIGHT - 2)
            self.assertTrue(game.step_down())
            self.assertEqual(game.score, expected_score)
            self.assertEqual(game.clear_streak, expected_streak)

    @patch("game_logic.choice", return_value="O")
    def test_lock_without_clear_resets_combo(self, _):
        game = Game()
        nearly_full = [0, 0] + [1] * (WIDTH - 2)
        game.board[-1] = nearly_full.copy()
        game.active = replace(game.active, x=0, y=HEIGHT - 2)
        game.step_down()
        self.assertEqual((game.score, game.clear_streak), (100, 1))

        game.step_down()  # A fall without locking leaves the streak intact.
        self.assertEqual((game.score, game.clear_streak), (100, 1))
        game.active = replace(game.active, x=2, y=HEIGHT - 2)
        game.step_down()
        self.assertEqual((game.score, game.clear_streak), (100, 0))

        game.board[-2] = [0] * WIDTH
        game.board[-1] = nearly_full.copy()
        game.active = replace(game.active, x=0, y=HEIGHT - 2)
        game.step_down()
        self.assertEqual((game.score, game.clear_streak), (200, 1))

    @patch("game_logic.choice", return_value="O")
    def test_speed_increases_every_ten_clear_events(self, _):
        game = Game()
        self.assertEqual((game.clear_events, game.level, game.fall_interval), (0, 1, 0.5))
        for count in range(1, 21):
            prepare_double_clear(game)
            game.step_down()
            self.assertEqual(game.clear_events, count)
            if count == 9:
                game.active = replace(game.active, x=0, y=HEIGHT - 2)
                game.step_down()
                self.assertEqual((game.clear_events, game.level, game.fall_interval), (9, 1, 0.5))
            elif count in (10, 19):
                self.assertEqual((game.level, game.fall_interval), (2, 0.4))
        self.assertEqual(game.level, 3)
        self.assertAlmostEqual(game.fall_interval, 1 / 3)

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


class MatchTests(unittest.TestCase):
    @patch("game_logic.choice", return_value="T")
    def test_mode_switch_starts_fresh_boards(self, _):
        match = Match(0)
        solo = match.players[0].game
        solo.score = 100
        self.assertFalse(match.select_mode("1", 1))
        self.assertIs(match.players[0].game, solo)

        self.assertTrue(match.select_mode("2", 2))
        self.assertEqual(len(match.players), 2)
        left, right = (player.game for player in match.players)
        self.assertEqual((left.score, right.score), (0, 0))
        self.assertIsNot(left.board, right.board)
        self.assertTrue(match.select_mode("1", 3))
        self.assertEqual(len(match.players), 1)
        self.assertEqual(match.minimum_columns, 40)
        self.assertIsNot(match.players[0].game, left)

    @patch("game_logic.choice", return_value="T")
    def test_duo_controls_route_to_one_board(self, _):
        match = Match(0)
        match.select_mode("2", 0)
        left, right = (player.game for player in match.players)
        right_start = right.active
        self.assertTrue(match.command("a", 0))
        self.assertEqual(left.active.x, 2)
        self.assertEqual(right.active, right_start)
        left_before = left.active
        for key in ("right", "up", "down"):
            self.assertTrue(match.command(key, 0))
        self.assertEqual((right.active.x, right.active.y), (4, 1))
        self.assertNotEqual(right.active.grid, right_start.grid)
        self.assertEqual(left.active, left_before)

    @patch("game_logic.choice", return_value="T")
    def test_surviving_board_continues_falling(self, _):
        match = Match(0)
        match.select_mode("2", 0)
        left, right = (player.game for player in match.players)
        self.assertTrue(match.tick(0.5))
        self.assertEqual((left.active.y, right.active.y), (1, 1))
        left.active = None
        self.assertTrue(match.tick(1.0))
        self.assertIsNone(left.active)
        self.assertEqual(right.active.y, 2)

    @patch("game_logic.choice", return_value="T")
    def test_pause_keeps_both_boards_and_remaining_fall_time(self, _):
        match = Match(0)
        match.select_mode("2", 0)
        left, right = (player.game for player in match.players)
        left.board[-1][0] = 1
        left.score = 100
        pieces = (left.active, right.active)

        self.assertTrue(match.command("p", 0.25))
        self.assertTrue(any(line.count("Paused") == 2 for line in match_frame(match)))
        self.assertFalse(match.command("s", 1))
        self.assertFalse(match.command("up", 1))
        self.assertFalse(match.tick(1))
        match.restart_fall(2)  # Resizing while paused preserves the manual pause.
        self.assertEqual((left.active, right.active), pieces)
        self.assertEqual((left.score, left.board[-1][0]), (100, 1))

        self.assertTrue(match.command("p", 4))
        self.assertFalse(match.tick(4.24))
        self.assertTrue(match.tick(4.25))
        self.assertEqual((left.active.y, right.active.y), (1, 1))

    def test_switching_mode_clears_pause_for_new_round(self):
        match = Match(0)
        self.assertTrue(match.command("p", 0.25))
        self.assertTrue(match.select_mode("2", 1))
        self.assertIsNone(match.paused_at)
        self.assertTrue(match.tick(1.5))

    @patch("game_logic.choice", return_value="O")
    def test_manual_clear_reschedules_only_the_players_own_gravity(self, _):
        match = Match(0)
        match.select_mode("2", 0)
        left, right = match.players
        left.game.clear_events = 9
        prepare_double_clear(left.game)

        self.assertTrue(match.command("s", 0.05))
        self.assertEqual((left.game.level, right.game.level), (2, 1))
        self.assertEqual((left.game.score, right.game.score), (200, 0))
        self.assertAlmostEqual(left.next_fall, 0.45)
        self.assertEqual(right.next_fall, 0.5)
        self.assertFalse(match.tick(0.44))
        self.assertTrue(match.tick(0.46))
        self.assertEqual((left.game.active.y, right.game.active.y), (1, 0))
        self.assertTrue(match.tick(0.5))
        self.assertEqual((left.game.active.y, right.game.active.y), (1, 1))

    @patch("game_logic.choice", return_value="O")
    def test_automatic_clear_applies_faster_interval_to_next_piece(self, _):
        match = Match(0)
        player = match.players[0]
        player.game.clear_events = 9
        prepare_double_clear(player.game)
        self.assertTrue(match.tick(0.5))
        self.assertAlmostEqual(player.next_fall, 0.9)
        self.assertFalse(match.tick(0.89))
        self.assertTrue(match.tick(0.9))
        self.assertEqual(player.game.active.y, 1)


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

    def test_duo_frame_fits_and_displays_each_score(self):
        match = Match(0)
        match.select_mode("2", 0)
        match.players[0].game.score = 100
        match.players[1].game.score = 200
        lines = [re.sub(r"\x1b\[[\d;]*m", "", line) for line in match_frame(match)]
        self.assertLessEqual(len(lines), 28)
        self.assertLess(max(map(len, lines)), match.minimum_columns)
        self.assertTrue(any("Score 100" in line and "Score 200" in line for line in lines))
        self.assertIn("Resize to 50 x 28", resize_message(49, 28, match.minimum_columns))

    def test_windows_extended_keys_decode_to_arrows(self):
        for extended, arrow in (("K", "left"), ("M", "right"), ("P", "down"), ("H", "up")):
            with self.subTest(arrow=arrow):
                console = Mock()
                console.getwch.side_effect = ["\xe0", extended]
                self.assertEqual(read_key(console), arrow)


if __name__ == "__main__":
    unittest.main()
