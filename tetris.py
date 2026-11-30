"""Play in an interactive Windows terminal with `py tetris.py`."""

import os
import sys
import time
from contextlib import contextmanager

from game_logic import Game

RESET = "\x1b[0m"
ACCENT = "\x1b[1;96m"
MUTED = "\x1b[90m"
STACK = "\x1b[93m"
FALL_INTERVAL = 0.5
MIN_COLUMNS, MIN_ROWS = 40, 28


def frame(game):
    active_cells = set(game.active.cells()) if game.active is not None else set()
    state = "Playing" if game.active is not None else "Game over"
    side = {1: f"{ACCENT}Score {game.score}{RESET}", 4: f"{MUTED}STATE{RESET}", 5: state}
    lines = [f"{ACCENT}TERMINAL TETRIS{RESET}", f"{MUTED}+{'-' * 20}+{RESET}"]
    for y, row in enumerate(game.board):
        cells = []
        for x, occupied in enumerate(row):
            if (x, y) in active_cells:
                cells.append(f"{ACCENT}[]{RESET}")
            elif occupied:
                cells.append(f"{STACK}##{RESET}")
            else:
                cells.append("  ")
        line = f"{MUTED}|{RESET}{''.join(cells)}{MUTED}|{RESET}"
        if y in side:
            line += f"  {side[y]}"
        lines.append(line)
    lines.append(f"{MUTED}+{'-' * 20}+{RESET}")
    if game.active is None:
        lines.extend((f"Final score {game.score}", "Q Quit"))
    else:
        lines.extend(("A/D Move   W Rotate", "S   Down   Q Quit"))
    return lines


def resize_message(columns, rows):
    lines = ("Resize to 40 x 28", "Paused | Q Quit")
    if columns <= len(lines[0]):
        lines = ("Resize window", "40 x 28 min", "Q Quit")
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


def play():
    import msvcrt

    game = Game()
    size = None
    next_fall = 0.0
    while True:
        now = time.monotonic()
        current_size = os.get_terminal_size(sys.stdout.fileno())
        columns, rows = current_size
        paused = columns < MIN_COLUMNS or rows < MIN_ROWS
        redraw = current_size != size
        if redraw:
            was_paused = size is None or size.columns < MIN_COLUMNS or size.lines < MIN_ROWS
            if was_paused and not paused:
                next_fall = now + FALL_INTERVAL
            size = current_size

        if msvcrt.kbhit():
            key = msvcrt.getwch().lower()
            if key in ("\x00", "\xe0"):
                msvcrt.getwch()
            elif key == "q":
                return
            elif not paused and game.active is not None:
                if key in ("a", "d"):
                    redraw = game.move(-1 if key == "a" else 1) or redraw
                elif key == "s":
                    redraw = game.step_down() or redraw
                elif key == "w":
                    redraw = game.rotate() or redraw

        if not paused and game.active is not None and now >= next_fall:
            game.step_down()
            next_fall = now + FALL_INTERVAL
            redraw = True
        if redraw:
            draw(resize_message(columns, rows) if paused else frame(game))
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
