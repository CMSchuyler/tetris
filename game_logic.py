"""Board and piece rules, independent of the terminal."""

from dataclasses import dataclass, replace
from random import choice

WIDTH = 10
HEIGHT = 20
INITIAL_FALL_INTERVAL = 0.5
CLEARS_PER_LEVEL = 10

SHAPES = {
    "I": ("....", "####", "....", "...."),
    "O": ("##", "##"),
    "T": ("...", "###", ".#."),
    "S": (".##", "##.", "..."),
    "Z": ("##.", ".##", "..."),
    "J": ("#..", "###", "..."),
    "L": ("..#", "###", "..."),
}
KINDS = tuple(SHAPES)


@dataclass(frozen=True)
class Piece:
    kind: str
    grid: tuple[str, ...]
    x: int
    y: int = 0

    def cells(self):
        for y, row in enumerate(self.grid):
            for x, cell in enumerate(row):
                if cell == "#":
                    yield self.x + x, self.y + y


def new_piece(kind):
    grid = SHAPES[kind]
    return Piece(kind, grid, (WIDTH - len(grid)) // 2)


def clear_lines(board):
    """Return a new board and the number of full rows removed."""
    kept = [row.copy() for row in board if not all(row)]
    cleared = len(board) - len(kept)
    return [[0] * WIDTH for _ in range(cleared)] + kept, cleared


class Game:
    def __init__(self):
        self.board = [[0] * WIDTH for _ in range(HEIGHT)]
        self.active = None
        self.score = 0
        self.clear_streak = 0
        self.clear_events = 0
        self._spawn()

    @property
    def level(self):
        return 1 + self.clear_events // CLEARS_PER_LEVEL

    @property
    def fall_interval(self):
        return INITIAL_FALL_INTERVAL / (1 + 0.25 * (self.level - 1))

    def _spawn(self):
        piece = new_piece(choice(KINDS))
        self.active = piece if self.fits(piece) else None

    def fits(self, piece):
        return all(
            0 <= x < WIDTH and 0 <= y < HEIGHT and not self.board[y][x]
            for x, y in piece.cells()
        )

    def _apply(self, candidate):
        if self.fits(candidate):
            self.active = candidate
            return True
        return False

    def move(self, dx, dy=0):
        piece = self.active
        if piece is None:
            return False
        return self._apply(replace(piece, x=piece.x + dx, y=piece.y + dy))

    def rotate(self):
        piece = self.active
        if piece is None:
            return False
        grid = tuple("".join(column) for column in zip(*reversed(piece.grid)))
        return self._apply(replace(piece, grid=grid))

    def step_down(self):
        """Advance one row, or fix the resting piece and start the next one."""
        if self.active is None:
            return False
        if not self.move(0, 1):
            for x, y in self.active.cells():
                self.board[y][x] = 1
            self.board, cleared = clear_lines(self.board)
            if cleared:
                self.clear_events += 1
                self.clear_streak += 1
                multiplier = 2 if self.clear_streak >= 2 else 1
                self.score += cleared * 100 * multiplier
            else:
                self.clear_streak = 0
            self._spawn()
        return True
