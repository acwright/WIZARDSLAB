#!/usr/bin/env python3
"""Play the same game on all three machines and check they end up identical.

`make playtest` proves the rules on the AC6502, where memory can be read and
written a byte at a time. This proves the OTHER TWO run the same code to the
same answer: one headless game each, no input, played to game over, with the
well compared cell for cell against the AC6502's board and against each other.

It is a real test of the shared logic and not just of the renderer, because a
game played to game over locks five pieces and therefore runs five match scans,
five removals and five falls. Anything in match.asm, cascade.asm or board.asm
that behaved differently on a 6502 in a Commodore would show up as a different
pile — the piece sequence is the same on all three (one seed, one LFSR), so the
pile is a function of nothing but the rules.

    make crosscheck

The AC6502 is read straight out of RAM over the debug protocol. The Commodores
are read off their screenshots with tools/read-screen.py, which is why the well
is compared and not the board: a screenshot is all VICE gives us, and the well
IS the board (SPEC 3.3 — the board byte is the tile index).

The SCORE and LEVEL boxes are compared the same way, off the same screenshots,
because SPEC 9 does every addition in decimal mode and three machines agreeing
on seven digits is the only cross-platform check of that there is. It only says
something when the game being played actually scores, which with no input
depends on the seed dealing three of a color into the spawn column — the same
limitation the well has, and the run says so when it happens.

WL_VDP picks the AC6502's video card: tms9918a (the default, with BIOS 1.6)
or picovdp (with BIOS 2.0). `make crosscheck` runs it once per card. WL_PORT
moves the debug port (default 8771).

Run it from the repository root. Exits non-zero if the three disagree.
"""
import base64
import json
import os
import subprocess
import socket
import sys
import re
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from importlib import import_module

read_screen = import_module("read-screen").read_screen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT, TOKEN = int(os.environ.get("WL_PORT", "8771")), "wizardslab"
CARD = os.environ.get("WL_VDP", "tms9918a")
DBGFILE = os.environ.get("WL_DBGFILE", "/tmp/wl.dbg")

BOARD_W, BOARD_H, STRIDE = 6, 16, 8
WELL_X, WELL_Y = 1, 4                       # Panel-relative (SPEC 12.2)
SCORE_X, SCORE_Y, SCORE_DIGITS = 12, 5, 7
LEVEL_X, LEVEL_Y = 18, 17                   # Tens at LEVEL_Y, units below
NEXT_X, NEXT_Y = 11, 16                     # Cells A, B, C at NEXT_Y, +1, +2
MSG_X, MSG_Y, MSG_W = 2, 22, 18             # The message band's owned cells
FONT_DIGIT_0 = 16                           # constants.inc
PETRIFY_BASE = 120                              # constants.inc, SPEC A.3
COLOR_MASK, GLYPH_MASK = 0xF8, 0x07         # constants.inc
WILD_BASE = 0x70
PANEL_X = {"VIC20": 0, "C64": 9, "AC6502": 5}   # SPEC 12.4
VRAM_NAMES = 0x1400                         # The TMS9918 name table (SPEC C.1)

# WHERE THE THREE MACHINES ARE STOPPED, and why it is not the same mechanism.
#
# The AC6502 is stopped by what the game is DOING: run in chunks until
# GameState is STATE_GAMEOVER, then on until the petrify has finished and the
# ten-second timeout is armed (SPEC 13.4). AC6502_CYCLES is only the ceiling on
# that search.
#
# VICE gives no way to ask, so the Commodores are stopped by a cycle count, and
# since P7 that count has to land INSIDE a window rather than after everything:
# the game-over screen returns to the title by itself ten seconds later, and a
# run that overshoots reads the title screen's rows and reports a well full of
# nonsense. Measured on both machines under VICE's default PAL: the well is
# stone from about 37M cycles to about 48M, so 42M sits in the middle with five
# seconds of margin either side. If the game's timing ever changes enough to
# move that window, the guard in commodore_well below says so in one line
# rather than leaving three machines apparently disagreeing about the rules.
COMMODORE_CYCLES = "42000000"
AC6502_CYCLES = 90000000                    # A ceiling, not a stopping point


def require_free_port(port):
    """Fail loudly if something is already listening on the debug port.

    A stale emulator left over from an earlier run keeps the port, the one
    started here dies with EADDRINUSE into /dev/null, and every rpc call below
    then talks to the OTHER machine — a different cartridge, hours of cycles
    in. It looks exactly like the game under test behaving impossibly, and it
    cost a whole debugging session once already.
    """
    s = socket.socket()
    s.settimeout(0.5)
    try:
        s.connect(("127.0.0.1", port))
    except OSError:
        return                                  # nothing listening — good
    finally:
        s.close()
    sys.exit(f"port {port} already has a listener — an emulator from an "
             f"earlier run is still alive. Kill it (lsof -nP -iTCP:{port}) "
             f"and try again.")


def require_emulator(minimum=(3, 1, 0)):
    """Fail loudly if the installed emulator cannot boot the card asked for.

    2.7.0 rejects --vdp outright, and 3.0.x's picovdp boots BIOS 1.6 rather
    than 2.0 — a run that would pass and prove nothing about 2.x.
    """
    try:
        out = subprocess.run(["6502", "--version"], capture_output=True,
                             text=True, timeout=30).stdout
    except OSError:
        sys.exit("no 6502 emulator on the PATH")
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", out)
    if not m or tuple(map(int, m.groups())) < minimum:
        sys.exit(f"AC6502-EMULATOR {'.'.join(map(str, minimum))} or later is "
                 f"needed to run on both video cards; this is "
                 f"{out.strip() or 'unknown'}")
    return m.group(0)


def ac6502_board():
    """Boot the AC6502 DEBUG cartridge, play to game over, return the board."""
    syms = {}
    for line in open(DBGFILE):
        m = re.match(r'sym\s+id=\d+,name="([^"]+)".*?,val=(0x[0-9a-fA-F]+)', line)
        if m:
            syms[m.group(1)] = int(m.group(2), 16)

    require_free_port(PORT)
    proc = subprocess.Popen(
        ["6502", "run", "--headless", "--console", "video", "--pause",
         "--vdp", CARD, "--cart", os.path.join(ROOT, "AC6502", "WizardsLab.crt"),
         "--debug", "--debug-port", str(PORT), "--debug-token", TOKEN,
         "--timeout", "600s", "--quiet"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def rpc(method, params=None):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method,
                           "params": params or {}}).encode()
        req = urllib.request.Request(
            f"http://127.0.0.1:{PORT}/rpc", data=body,
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {TOKEN}"})
        r = json.loads(urllib.request.urlopen(req, timeout=60).read())
        if "error" in r:
            raise RuntimeError(f"{method}: {r['error']}")
        return r["result"]

    try:
        for _ in range(80):
            try:
                rpc("session.info")
                break
            except Exception:
                time.sleep(0.25)
        # In big chunks, not a frame at a time: nothing here is timing the
        # game, it only wants the frozen well at the end of it.
        def peek(name):
            return base64.b64decode(rpc("mem.read", {
                "space": "cpu", "address": syms[name], "length": 1})["data"])[0]

        for _ in range(AC6502_CYCLES // 3000000):
            rpc("exec.runCycles", {"cycles": 3000000})
            if peek("GameState") == 3:               # STATE_GAMEOVER
                break
        # ...and then on until the well has finished setting. OverSecs is zero
        # for the length of the petrify and the timeout's count afterwards
        # (SPEC 13.4), so a non-zero one is "the animation is over and the
        # screen is up" — which is the state the Commodores' screenshots are
        # taken in, and the only one where the two are comparable.
        for _ in range(120):
            if peek("OverSecs"):
                break
            rpc("exec.runCycles", {"cycles": 16667})
        state = rpc("mem.read", {"space": "cpu", "address": syms["GameState"],
                                 "length": 1})["data"]
        board = rpc("mem.read", {"space": "cpu", "address": syms["Board"],
                                 "length": 160})["data"]
        score = rpc("mem.read", {"space": "cpu", "address": syms["ScoreLo"],
                                 "length": 4})["data"]
        level = rpc("mem.read", {"space": "cpu", "address": syms["Level"],
                                 "length": 1})["data"]
        # The NEXT box comes off the VDP and not out of NextA/B/C, so that it
        # is the same three cells the Commodores can be read for. They are not
        # the same thing at game over: a blocked spawn promotes the preview and
        # never rolls another, so RAM holds the piece that killed the player
        # while the box still shows the one before it.
        nxt = [base64.b64decode(rpc("mem.read", {
                   "space": "vram",
                   "address": VRAM_NAMES + (NEXT_Y + i) * 32
                              + PANEL_X["AC6502"] + NEXT_X,
                   "length": 1})["data"])[0] for i in range(3)]
        # The message band, off the VDP for the same reason the NEXT box is:
        # it is the one thing on the game-over screen that code DRAWS rather
        # than the image carrying, and it is the same eighteen cells the
        # Commodores can be read for (SPEC 12.2, 13.4).
        band = list(base64.b64decode(rpc("mem.read", {
            "space": "vram",
            "address": VRAM_NAMES + MSG_Y * 32 + PANEL_X["AC6502"] + MSG_X,
            "length": MSG_W})["data"]))
        return (base64.b64decode(state)[0], base64.b64decode(board),
                base64.b64decode(score), base64.b64decode(level)[0], nxt, band)
    finally:
        proc.terminate()


def unbcd(raw):
    """Packed BCD, low byte first, as an integer."""
    v = 0
    for byte in reversed(raw):
        v = v * 100 + (byte >> 4) * 10 + (byte & 0x0F)
    return v


def read_digits(grid, x0, col, row, width):
    """A run of digit glyphs off a screen, or None if any cell is not one."""
    cells = [grid[row][x0 + col + i] for i in range(width)]
    if any(not (FONT_DIGIT_0 <= c < FONT_DIGIT_0 + 10) for c in cells):
        return None
    return int("".join(str(c - FONT_DIGIT_0) for c in cells))


def commodore_well(plat, target, shot):
    """Run one Commodore headless to game over and read its well off the screen."""
    emu = {"VIC20": "xvic", "C64": "x64sc"}[plat]
    cart = ["-cartA", f"{target}-blk5.crt", "-cart6", f"{target}-blk3.crt"] \
        if plat == "VIC20" else ["-cart16", f"{target}.crt"]
    subprocess.run([emu, "-console", "+saveres", "-warp",
                    "-limitcycles", COMMODORE_CYCLES,
                    *cart, "-exitscreenshot", shot],
                   cwd=os.path.join(ROOT, plat),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    path = os.path.join(plat, shot)
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        sys.exit(f"crosscheck: {plat} wrote no screenshot — it did not boot")
    _, grid, _ = read_screen(path)
    x0 = PANEL_X[plat] + WELL_X
    well = [row[x0:x0 + BOARD_W] for row in grid[WELL_Y:WELL_Y + BOARD_H]]
    if not any(PETRIFY_BASE <= v for row in well for v in row):
        sys.exit(f"crosscheck: {plat} stopped with no stone in the well, so "
                 f"{COMMODORE_CYCLES} cycles is not inside the game-over "
                 f"screen any more — either short of it, or past the "
                 f"ten-second timeout back to the title (SPEC 13.4). Rescan "
                 f"the window and move COMMODORE_CYCLES.")
    panel = PANEL_X[plat]
    score = read_digits(grid, panel, SCORE_X, SCORE_Y, SCORE_DIGITS)
    level = read_digits(grid, panel, LEVEL_X, LEVEL_Y, 1)
    units = read_digits(grid, panel, LEVEL_X, LEVEL_Y + 1, 1)
    if level is not None and units is not None:
        level = level * 10 + units
    nxt = [grid[NEXT_Y + i][panel + NEXT_X] for i in range(3)]
    band = grid[MSG_Y][panel + MSG_X:panel + MSG_X + MSG_W]
    return well, score, level, nxt, band


def board_well(board):
    return [list(board[r * STRIDE:r * STRIDE + BOARD_W]) for r in range(BOARD_H)]


def show(well):
    for r, row in enumerate(well):
        print("   %2d  " % r + " ".join("  ." if v == 0 else "%3d" % v
                                        for v in row))


def main():
    os.chdir(ROOT)
    print(f"crosscheck: AC6502 on {CARD}, AC6502-EMULATOR {require_emulator()}")
    state, board, score, level, nxt, band = ac6502_board()
    wells = {"AC6502": board_well(board)}
    scores = {"AC6502": unbcd(score)}
    levels = {"AC6502": level}
    nexts = {"AC6502": nxt}
    bands = {"AC6502": band}
    print(f"AC6502 ({CARD}): up to {AC6502_CYCLES} cycles, GameState {state}"
          f" ({'GAMEOVER' if state == 3 else 'still playing'}),"
          f" score {scores['AC6502']}, level {level}")
    for plat, target in (("VIC20", "WizardsLab"), ("C64", "WizardsLab")):
        (wells[plat], scores[plat], levels[plat], nexts[plat],
         bands[plat]) = commodore_well(plat, target,
                                       "WizardsLab-crosscheck.png")
        print(f"{plat}: {COMMODORE_CYCLES} cycles, well read off the screen,"
              f" score {scores[plat]}, level {levels[plat]}")

    print("\nthe well, as the AC6502 has it in RAM:")
    show(wells["AC6502"])

    fails = []
    if state != 3:
        fails.append("the AC6502 game did not reach game over — "
                     "AC6502_CYCLES is too small to compare a frozen well")
    for plat in ("VIC20", "C64"):
        if wells[plat] != wells["AC6502"]:
            fails.append(f"{plat}'s well differs from the AC6502's")
            print(f"\n{plat} has:")
            show(wells[plat])
        if scores[plat] != scores["AC6502"]:
            fails.append(f"{plat} scored {scores[plat]}, the AC6502 "
                         f"{scores['AC6502']} — decimal mode disagrees")
        if levels[plat] != levels["AC6502"]:
            fails.append(f"{plat} is on level {levels[plat]}, the AC6502 "
                         f"on {levels['AC6502']}")
        if nexts[plat] != nexts["AC6502"]:
            fails.append(f"{plat}'s NEXT box holds {nexts[plat]}, the AC6502's "
                         f"{nexts['AC6502']} — the piece roll disagrees")
        if list(bands[plat]) != list(bands["AC6502"]):
            fails.append(f"{plat}'s message band holds {list(bands[plat])}, "
                         f"the AC6502's {list(bands['AC6502'])}")

    tiles = sum(1 for row in wells["AC6502"] for v in row if v)
    if tiles < 9:
        fails.append("fewer than three pieces landed; the run proves nothing")

    # SPEC 5.2 rolls the reagent per piece, so whether this game contains one
    # at all is down to the seed — say which it was rather than leave the run
    # looking like it proved the reagent roll when it did not.
    cells = [v for row in wells["AC6502"] for v in row if v] + nexts["AC6502"]
    #   Only tiles that are still POTIONS can carry a reagent. Group 15's
    #   petrified set sits at the same five glyph offsets (SPEC A.3), so a
    #   stone bomb would otherwise be counted as a bomb.
    reagents = [v for v in cells if v < PETRIFY_BASE
                and ((v & COLOR_MASK) == WILD_BASE or (v & GLYPH_MASK))]
    stone = [v for v in cells if v >= PETRIFY_BASE]
    print(f"the NEXT box: {nexts['AC6502']}")
    print(f"the band: {bands['AC6502']}")
    if stone:
        print(f"note: the game ended and the well is STONE — {len(stone)} of"
              f" the compared cells\n      are group 15, at the same glyph"
              f" offsets they held as potions (SPEC 13.4).\n      All three"
              f" machines petrified the same cells into the same shapes, which"
              f"\n      is the game-over animation compared across platforms"
              f" and not just the well.")
    if reagents:
        print(f"note: {len(reagents)} reagent(s) in the compared cells"
              f" ({reagents}), so the SPEC 5.2 roll is compared too.")
    else:
        print("note: this game rolled no reagent (SPEC 5.2 is a per-piece"
              " 15% at level 1), so\n      the comparison says nothing about"
              " the reagent roll. The glyph is part of\n      every cell"
              " compared, so a divergence WOULD show — there was none to see.")
    if not scores["AC6502"]:
        print("note: nothing matched in this game, so the score comparison is"
              " three zeroes.\n      The pieces all land in the spawn column"
              " with no input, and whether that\n      column ever holds three"
              " of a color is down to the seed. Same limit as\n      the well:"
              " a CLEAR cannot be planted through VICE.")

    print()
    if fails:
        for f in fails:
            print("FAIL " + f)
        sys.exit(1)
    print(f"all three machines played the same game to the same well"
          f" (AC6502 on {CARD})")


if __name__ == "__main__":
    main()
