"""Play in an interactive Windows terminal with `py tetris.py`."""

import os
import sys
import time
from contextlib import contextmanager
from dataclasses import dataclass

from game_logic import Game

RESET = "\x1b[0m"
ACCENT = "\x1b[1;96m"
MUTED = "\x1b[90m"
STACK = "\x1b[93m"
MIN_COLUMNS, MIN_ROWS = 40, 28
DUAL_COLUMNS = 50
MODE_HINT = "1 Solo  2 Duo  P Pause/Resume  Q Quit"
CONTROLS = (
    {"a": "left", "d": "right", "s": "down", "w": "rotate"},
    {"left": "left", "right": "right", "down": "down", "up": "rotate"},
)
ARROW_KEYS = {"K": "left", "M": "right", "P": "down", "H": "up"}


@dataclass
class Player:
    game: Game
    next_fall: float = 0.0


class Match:
    def __init__(self, now):
        self._new_round(1, now)

    def _new_round(self, count, now):
        self.paused_at = None
        self.players = tuple(Player(Game()) for _ in range(count))
        self.restart_fall(now)

    @property
    def minimum_columns(self):
        return DUAL_COLUMNS if len(self.players) == 2 else MIN_COLUMNS

    def select_mode(self, key, now):
        if key not in ("1", "2") or int(key) == len(self.players):
            return False
        self._new_round(int(key), now)
        return True

    def restart_fall(self, now):
        if self.paused_at is None:
            for player in self.players:
                player.next_fall = now + player.game.fall_interval

    def command(self, key, now):
        if key == "p":
            return self._toggle_pause(now)
        if self.paused_at is not None:
            return False

        for player, controls in zip(self.players, CONTROLS):
            game = player.game
            action = controls.get(key)
            if action in ("left", "right"):
                return game.move(-1 if action == "left" else 1)
            if action == "rotate":
                return game.rotate()
            if action == "down":
                previous_level = game.level
                changed = game.step_down()
                if game.level != previous_level:
                    player.next_fall = now + game.fall_interval
                return changed
        return False

    def _toggle_pause(self, now):
        if self.paused_at is not None:
            duration = now - self.paused_at
            for player in self.players:
                player.next_fall += duration
            self.paused_at = None
        elif any(player.game.active is not None for player in self.players):
            self.paused_at = now
        else:
            return False
        return True

    def tick(self, now):
        if self.paused_at is not None:
            return False
        changed = False
        for player in self.players:
            if now >= player.next_fall and player.game.step_down():
                player.next_fall = now + player.game.fall_interval
                changed = True
        return changed


def board_lines(game):
    active_cells = set(game.active.cells()) if game.active is not None else set()
    border = f"{MUTED}+{'-' * 20}+{RESET}"
    lines = [border]
    for y, row in enumerate(game.board):
        cells = []
        for x, occupied in enumerate(row):
            if (x, y) in active_cells:
                cells.append(f"{ACCENT}[]{RESET}")
            elif occupied:
                cells.append(f"{STACK}##{RESET}")
            else:
                cells.append("  ")
        lines.append(f"{MUTED}|{RESET}{''.join(cells)}{MUTED}|{RESET}")
    lines.append(border)
    return lines


def game_status(game, paused):
    if game.active is None:
        return "Game over"
    return "Paused" if paused else "Playing"


def frame(game, paused=False):
    lines = [f"{ACCENT}TERMINAL TETRIS / SOLO{RESET}", *board_lines(game)]
    lines[3] += f"  {ACCENT}Score {game.score}{RESET}"
    lines[6] += f"  {MUTED}STATE{RESET}"
    lines[7] += f"  {game_status(game, paused)}"
    lines[9] += f"  Combo {game.clear_streak}"
    lines[10] += f"  Level {game.level}"
    if game.active is None:
        lines.append(f"Final score {game.score}")
    else:
        lines.append("A/D Move  S Down  W Rotate")
    lines.append(MODE_HINT)
    return lines


def match_frame(match):
    paused = match.paused_at is not None
    if len(match.players) == 1:
        return frame(match.players[0].game, paused)

    left, right = (player.game for player in match.players)
    lines = [f"{ACCENT}TERMINAL TETRIS / DUO{RESET}", f"{'P1 | A/D/S/W':26}P2 | Arrows"]
    lines.extend(f"{a}    {b}" for a, b in zip(board_lines(left), board_lines(right)))
    left_score, right_score = f"Score {left.score}", f"Score {right.score}"
    lines.append(f"{left_score:26}{right_score}")
    lines.append(f"{game_status(left, paused):26}{game_status(right, paused)}")
    left_stats = f"Combo {left.clear_streak} | Lv {left.level}"
    right_stats = f"Combo {right.clear_streak} | Lv {right.level}"
    lines.append(f"{left_stats:26}{right_stats}")
    lines.append(MODE_HINT)
    return lines


def resize_message(columns, rows, minimum_columns=MIN_COLUMNS):
    lines = (f"Resize to {minimum_columns} x {MIN_ROWS}", "Paused | 1 Solo  2 Duo  Q Quit")
    if columns <= len(lines[0]):
        lines = ("Resize window", f"{minimum_columns} x {MIN_ROWS} min", "Q Quit")
    return [line[:max(0, columns - 1)] for line in lines[:rows]]


def draw(lines):
    sys.stdout.write("\x1b[H" + "\n".join(line + "\x1b[K" for line in lines) + "\x1b[J")
    sys.stdout.flush()


@contextmanager
def terminal_screen():
    import ctypes
    import msvcrt
    from ctypes import wintypes

    console = ctypes.WinDLL("kernel32", use_last_error=True)
    console.GetConsoleMode.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    console.SetConsoleMode.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    handle = msvcrt.get_osfhandle(sys.stdout.fileno())
    original_mode = wintypes.DWORD()
    if not console.GetConsoleMode(handle, ctypes.byref(original_mode)):
        raise ctypes.WinError(ctypes.get_last_error())
    if not console.SetConsoleMode(handle, original_mode.value | 0x0004):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        print("\x1b[?1049h\x1b[?25l", end="", flush=True)
        yield
    finally:
        try:
            print(f"{RESET}\x1b[?25h\x1b[?1049l", end="", flush=True)
        finally:
            console.SetConsoleMode(handle, original_mode.value)


def read_key(console_input):
    if not console_input.kbhit():
        return None
    key = console_input.getwch()
    if key in ("\x00", "\xe0"):
        return ARROW_KEYS.get(console_input.getwch())
    return key.lower()

def play():
    import msvcrt

    match = Match(time.monotonic())
    size = None
    too_small = True
    while True:
        now = time.monotonic()
        current_size = os.get_terminal_size(sys.stdout.fileno())
        columns, rows = current_size
        key = read_key(msvcrt)
        if key == "q":
            return
        mode_changed = match.select_mode(key, now)
        needs_resize = columns < match.minimum_columns or rows < MIN_ROWS
        redraw = current_size != size or mode_changed
        if too_small and not needs_resize:
            match.restart_fall(now)
        size, too_small = current_size, needs_resize

        if not too_small:
            redraw = match.command(key, now) or redraw
            redraw = match.tick(now) or redraw
        if redraw:
            if too_small:
                lines = resize_message(columns, rows, match.minimum_columns)
            else:
                lines = match_frame(match)
            draw(lines)
        time.sleep(0.02)


def main():
    if os.name != "nt" or not sys.stdin.isatty() or not sys.stdout.isatty():
        print("Open an interactive Windows terminal and run py tetris.py.", file=sys.stderr)
        return 1
    try:
        with terminal_screen():
            play()
    except KeyboardInterrupt:
        pass
    except OSError as error:
        print(f"Terminal error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
