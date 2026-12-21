import unittest
from unittest.mock import patch

from ai.minimax_player import (
    DIFFICULTY_SETTINGS,
    DifficultySettings,
    MinimaxPlayer,
)
from game_board import GameBoard


class MinimaxPlayerTests(unittest.TestCase):
    def test_examples_b1_b2_b3_at_all_difficulties(self):
        # B1: Der Computer gewinnt waagerecht in Spalte 4.
        b1 = GameBoard()
        b1.board[0][0:3] = [2, 2, 2]

        # B2: Ein einzelner direkter Gewinnzug des Menschen wird geblockt.
        b2 = GameBoard()
        b2.board[0][1] = 2
        b2.board[0][2:5] = [1, 1, 1]

        # B3: Der Computer gewinnt senkrecht, obwohl der Mensch auch droht.
        b3 = GameBoard()
        for row in range(3):
            b3.board[row][0] = 2
        b3.board[0][2:5] = [1, 1, 1]

        for name, board, expected_column in (
            ("B1", b1, 3),
            ("B2", b2, 5),
            ("B3", b3, 0),
        ):
            for difficulty in DIFFICULTY_SETTINGS:
                with self.subTest(example=name, difficulty=difficulty):
                    before = [row.copy() for row in board.board]
                    player = MinimaxPlayer()
                    column = player.choose_move(board, 2, difficulty)
                    self.assertEqual(column, expected_column)
                    self.assertIn(column, board.get_valid_moves())
                    self.assertEqual(board.board, before)

    def test_short_deadlines_never_leak_timeout_exception(self):
        # Viele Suchläufe treffen verschiedene Stellen des iterativen Abbruchs.
        # Früher konnte die Zeitprüfung zwischen zwei Tiefen ungefangen austreten.
        settings = {"easy": DifficultySettings(max_depth=10, time_limit_seconds=0.005)}
        with patch.dict(DIFFICULTY_SETTINGS, settings):
            for _ in range(100):
                board = GameBoard()
                player = MinimaxPlayer()
                column = player.choose_move(board, 2, "easy")
                self.assertIn(column, board.get_valid_moves())
                self.assertGreaterEqual(player.last_stats.nodes, 1)


if __name__ == "__main__":
    unittest.main()
