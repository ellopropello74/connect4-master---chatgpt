"""Minimax-Spieler mit Alpha-Beta-Pruning für Vier gewinnt.

Die KI kennt nur das Spielbrett. Sie braucht weder pygame noch den Event-Bus.
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass
from functools import lru_cache

from ai_interface import DIFFICULTIES, Difficulty
from game_board import EMPTY, PLAYERS, GameBoard


@dataclass(frozen=True)
class DifficultySettings:
    """An einer Stelle änderbare Suchgrenzen der drei Stufen."""

    max_depth: int
    time_limit_seconds: float


# Leicht und Mittel beenden die Suche nach der angegebenen Zeit.
# Schwer sucht tiefer und nutzt höchstens 2,5 Sekunden der erlaubten 3 Sekunden.
DIFFICULTY_SETTINGS: dict[Difficulty, DifficultySettings] = {
    "easy": DifficultySettings(max_depth=2, time_limit_seconds=0.15),
    "medium": DifficultySettings(max_depth=4, time_limit_seconds=0.75),
    "hard": DifficultySettings(max_depth=10, time_limit_seconds=2.5),
}

DIFFICULTY_LABELS: dict[Difficulty, str] = {
    "easy": "Leicht",
    "medium": "Mittel",
    "hard": "Schwer",
}

WIN_SCORE = 1_000_000
_INFINITY = WIN_SCORE * 2


@dataclass(frozen=True)
class SearchStats:
    """Messwerte für den zuletzt berechneten Zug."""

    difficulty: Difficulty
    column: int
    depth: int
    nodes: int
    elapsed_seconds: float


@dataclass(frozen=True)
class _TableEntry:
    score: int
    bound: str
    best_column: int | None


class _SearchTimedOut(Exception):
    """Wird intern benutzt, wenn das Zeitbudget einer Stufe abläuft."""


@lru_cache(maxsize=32)
def _four_in_a_row_windows(rows: int, cols: int) -> tuple[tuple[tuple[int, int], ...], ...]:
    """Liefert alle waagerechten, senkrechten und diagonalen Viererreihen."""
    windows = []
    directions = ((0, 1), (1, 0), (1, 1), (1, -1))

    for row in range(rows):
        for col in range(cols):
            for row_step, col_step in directions:
                end_row = row + 3 * row_step
                end_col = col + 3 * col_step
                if 0 <= end_row < rows and 0 <= end_col < cols:
                    windows.append(
                        tuple(
                            (row + step * row_step, col + step * col_step)
                            for step in range(4)
                        )
                    )

    return tuple(windows)


class MinimaxPlayer:
    """Sucht Züge mit Minimax, Alpha-Beta-Pruning und iterativer Vertiefung."""

    last_stats: SearchStats | None

    def __init__(self) -> None:
        self.last_stats = None

    def choose_move(
        self,
        board: GameBoard,
        player: int,
        difficulty: Difficulty,
    ) -> int:
        """Gibt einen gültigen Zug zurück und merkt sich die Suchmesswerte."""
        if difficulty not in DIFFICULTIES:
            raise ValueError(f"difficulty must be one of {DIFFICULTIES}")
        if player not in PLAYERS:
            raise ValueError("player must be 1 or 2")

        legal_moves = board.get_valid_moves()
        if not legal_moves:
            raise ValueError("there are no legal moves")

        started = time.perf_counter()
        settings = DIFFICULTY_SETTINGS[difficulty]
        deadline = started + settings.time_limit_seconds
        nodes = 0
        opponent = 3 - player
        ordered_moves = self._order_moves(legal_moves, board.cols)

        # Taktische Züge gelten für jede Stufe, auch wenn die Suche sonst flach ist.
        for column in ordered_moves:
            nodes += 1
            if board.simulate_move(column, player).winning_move(player):
                return self._finish(difficulty, column, 0, nodes, started)

        opponent_wins = []
        for column in ordered_moves:
            nodes += 1
            if board.simulate_move(column, opponent).winning_move(opponent):
                opponent_wins.append(column)

        # Eine einzelne direkte Drohung lässt sich durch den Zug in dieser Spalte blocken.
        if len(opponent_wins) == 1:
            return self._finish(difficulty, opponent_wins[0], 0, nodes, started)

        state = [row.copy() for row in board.board]
        heights = self._column_heights(state, board.rows, board.cols)
        randomizer = random.Random(4)
        zobrist = [
            [
                [0, randomizer.getrandbits(64), randomizer.getrandbits(64)]
                for _ in range(board.cols)
            ]
            for _ in range(board.rows)
        ]
        position_hash = 0
        for row in range(board.rows):
            for column in range(board.cols):
                piece = state[row][column]
                if piece != EMPTY:
                    position_hash ^= zobrist[row][column][piece]

        windows = _four_in_a_row_windows(board.rows, board.cols)
        table: dict[tuple[int, int, int], _TableEntry] = {}
        previous_best = ordered_moves[0]
        best_column = previous_best
        completed_depth = 0

        def check_time() -> None:
            if time.perf_counter() >= deadline:
                raise _SearchTimedOut

        def has_four(row: int, column: int, piece: int) -> bool:
            """Prüft nur die vier Richtungen, die durch den letzten Zug gehen."""
            for row_step, col_step in ((0, 1), (1, 0), (1, 1), (1, -1)):
                count = 1
                for sign in (-1, 1):
                    next_row = row + sign * row_step
                    next_col = column + sign * col_step
                    while (
                        0 <= next_row < board.rows
                        and 0 <= next_col < board.cols
                        and state[next_row][next_col] == piece
                    ):
                        count += 1
                        next_row += sign * row_step
                        next_col += sign * col_step
                if count >= 4:
                    return True
            return False

        def evaluate() -> int:
            """Bewertet Viererreihen, Verbindungen und spielbare Gewinnfelder."""
            score = 0

            # Steine in der Mitte haben mehr mögliche Viererreihen als Randsteine.
            center = (board.cols - 1) / 2
            for row in range(board.rows):
                for column in range(board.cols):
                    piece = state[row][column]
                    if piece == EMPTY:
                        continue
                    value = int((board.cols - abs(column - center)) * 3)
                    score += value if piece == player else -value

            # Eine Reihe ist besonders wertvoll, wenn nur eigene Steine und Lücken
            # darin liegen. Eine sofort bespielbare Dreierreihe ist eine Drohung.
            for window in windows:
                own_count = 0
                enemy_count = 0
                empty_cell = None
                for row, column in window:
                    piece = state[row][column]
                    if piece == player:
                        own_count += 1
                    elif piece == opponent:
                        enemy_count += 1
                    else:
                        empty_cell = (row, column)

                if enemy_count == 0:
                    if own_count == 3 and empty_cell is not None:
                        row, column = empty_cell
                        score += 100 if heights[column] == row else 35
                    elif own_count == 2:
                        score += 12
                    elif own_count == 1:
                        score += 2

                if own_count == 0:
                    if enemy_count == 3 and empty_cell is not None:
                        row, column = empty_cell
                        score -= 115 if heights[column] == row else 40
                    elif enemy_count == 2:
                        score -= 14
                    elif enemy_count == 1:
                        score -= 2

            # Zusammenhängende eigene Steine helfen beim Aufbau einer Viererreihe.
            for row in range(board.rows):
                for column in range(board.cols):
                    piece = state[row][column]
                    if piece == EMPTY:
                        continue
                    for row_step, col_step in ((0, 1), (1, 0), (1, 1), (1, -1)):
                        next_row = row + row_step
                        next_col = column + col_step
                        if (
                            0 <= next_row < board.rows
                            and 0 <= next_col < board.cols
                            and state[next_row][next_col] == piece
                        ):
                            score += 3 if piece == player else -3

            return score

        def search(
            depth: int,
            current_player: int,
            alpha: int,
            beta: int,
            current_hash: int,
        ) -> int:
            nonlocal nodes
            nodes += 1
            if nodes % 32 == 0:
                check_time()

            if all(height == board.rows for height in heights):
                return 0
            if depth == 0:
                return evaluate()

            key = (current_hash, current_player, depth)
            alpha_start = alpha
            beta_start = beta
            entry = table.get(key)
            if entry is not None:
                if entry.bound == "exact":
                    return entry.score
                if entry.bound == "lower":
                    alpha = max(alpha, entry.score)
                else:
                    beta = min(beta, entry.score)
                if alpha >= beta:
                    return entry.score

            moves = [column for column in ordered_moves if heights[column] < board.rows]
            if entry is not None and entry.best_column in moves:
                moves.remove(entry.best_column)
                moves.insert(0, entry.best_column)
            if not moves:
                return 0

            maximizing = current_player == player
            best_score = -_INFINITY if maximizing else _INFINITY
            best_move = moves[0]

            for column in moves:
                row = heights[column]
                state[row][column] = current_player
                heights[column] += 1
                next_hash = current_hash ^ zobrist[row][column][current_player]
                try:
                    if has_four(row, column, current_player):
                        score = (
                            WIN_SCORE + depth
                            if current_player == player
                            else -WIN_SCORE - depth
                        )
                    else:
                        score = search(
                            depth - 1,
                            3 - current_player,
                            alpha,
                            beta,
                            next_hash,
                        )
                finally:
                    # Auch ein Zeitabbruch muss den Suchzug zuverlässig zurücknehmen.
                    heights[column] -= 1
                    state[row][column] = EMPTY

                if maximizing:
                    if score > best_score:
                        best_score = score
                        best_move = column
                    alpha = max(alpha, best_score)
                else:
                    if score < best_score:
                        best_score = score
                        best_move = column
                    beta = min(beta, best_score)

                if alpha >= beta:
                    break

            if best_score <= alpha_start:
                bound = "upper"
            elif best_score >= beta_start:
                bound = "lower"
            else:
                bound = "exact"
            table[key] = _TableEntry(best_score, bound, best_move)
            return best_score

        # Iterative Vertiefung sorgt dafür, dass immer ein fertiger Zug bereitsteht.
        for depth in range(1, settings.max_depth + 1):
            try:
                # Diese Prüfung muss ebenfalls abgefangen werden: Eine Tiefe kann
                # gerade fertig werden, wenn das Zeitbudget abläuft.
                check_time()
                iteration_best = previous_best
                iteration_score = -_INFINITY
                alpha = -_INFINITY
                beta = _INFINITY
                root_moves = [previous_best] + [
                    column for column in ordered_moves if column != previous_best
                ]

                for column in root_moves:
                    check_time()
                    row = heights[column]
                    state[row][column] = player
                    heights[column] += 1
                    next_hash = position_hash ^ zobrist[row][column][player]
                    try:
                        if has_four(row, column, player):
                            score = WIN_SCORE + depth
                        else:
                            score = search(
                                depth - 1,
                                opponent,
                                alpha,
                                beta,
                                next_hash,
                            )
                    finally:
                        heights[column] -= 1
                        state[row][column] = EMPTY

                    if score > iteration_score:
                        iteration_score = score
                        iteration_best = column
                    alpha = max(alpha, iteration_score)

                completed_depth = depth
                best_column = iteration_best
                previous_best = best_column
            except _SearchTimedOut:
                break

        return self._finish(difficulty, best_column, completed_depth, nodes, started)

    @staticmethod
    def _order_moves(moves: list[int], cols: int) -> list[int]:
        """Untersucht mittlere Spalten zuerst; das hilft beim Alpha-Beta-Pruning."""
        center = (cols - 1) / 2
        return sorted(moves, key=lambda column: (abs(column - center), column))

    @staticmethod
    def _column_heights(state: list[list[int]], rows: int, cols: int) -> list[int]:
        """Ermittelt für jede Spalte die nächste freie Zeile."""
        heights = []
        for column in range(cols):
            row = 0
            while row < rows and state[row][column] != EMPTY:
                row += 1
            heights.append(row)
        return heights

    def _finish(
        self,
        difficulty: Difficulty,
        column: int,
        depth: int,
        nodes: int,
        started: float,
    ) -> int:
        self.last_stats = SearchStats(
            difficulty=difficulty,
            column=column,
            depth=depth,
            nodes=nodes,
            elapsed_seconds=time.perf_counter() - started,
        )
        return column
