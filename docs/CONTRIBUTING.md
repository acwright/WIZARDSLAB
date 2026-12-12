# Contributing

For anyone changing this repository's files. To play the game, the [README](../README.md) is all you need.

## What you need

- [cc65](https://cc65.github.io/), to build the cartridges.
- For the headless checks: Python 3, [VICE](https://vice-emu.sourceforge.io/) (`x64sc` and `xvic`), and the
  `6502` command from [AC6502-EMULATOR](https://github.com/AC6502/AC6502-EMULATOR).
- For `make labels`: fontTools, brotli and `rsvg-convert`.
- For the VC83 build: a checkout of [vc83computer](https://github.com/willisblackburn/vc83computer) and its simulator
  ([Running on the VC83](../README.md#running-on-the-vc83) says how).

## Changing the game

1. **Change the shared code in `src/`.** All four machines include it unmodified, and nothing in it touches hardware.
   [How one game runs on four machines](../README.md#how-one-game-runs-on-four-machines) explains the split.
2. **Change a machine only behind the contract in `src/hal.inc`.** Each platform directory holds the cartridge
   header, the video setup and the routines the contract names.
3. **Keep the rules in step with [SPEC.md](../SPEC.md)**, and record a design decision in
   [DECISIONS.md](../DECISIONS.md).
4. **Run the checks** below, then `make` to rebuild every cartridge, and commit the rebuilt images and listings with
   the change. `make playtest` and `make crosscheck` leave the DEBUG build in `AC6502/WizardsLab.crt`, so run `make`
   after them, not before.

## Files you don't edit by hand

| File | Made by |
|---|---|
| Each platform's `.crt`, `.lst` and `VC83/WIZLAB.PRG` | `make` |
| The `.bin` files in `data/` | `make artwork`, from the master in `artwork/` ([data/README.md](../data/README.md)) |
| The four pictures in `docs/` | `make screenshots` |
| `labels/` (but not `labels/labels.json` and `labels/art/`) | `make labels` |
| `itch/images/` | `make itch` |

## Checks

| Command | What it proves |
|---|---|
| `make smoke` | every cartridge boots headless and reaches its main loop, and the AC6502's says what it needs when the VIA and the video card are missing |
| `make playtest` | the piece's movement, timing and the match rules, read out of the AC6502's RAM, on each video card |
| `make crosscheck` | the same game played on all three machines ends with the same well |
| `make audiocheck` | the Commodores' sound chips are told exactly the notes in the effect tables |
| `make artwork-check` | `data/` is not behind the artwork master |

[Running in an emulator](../README.md#running-in-an-emulator) describes each one. None of them covers the VC83.

## Conventions

- **`include/ac6502.inc` is a frozen copy of the AC6502's BIOS 1.6 include**, not the family's current one. A BIOS
  release doesn't update it.
- **Commit what the source builds:** each platform's cartridge images and listings.
- US English, and the names: AC6502 (the family), A.C. Wright (the author), A.C. Wright Design (the copyright holder).

## Sending a change

Open a pull request.
