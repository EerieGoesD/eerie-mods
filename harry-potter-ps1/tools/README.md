# Harry Potter and the Philosopher's Stone (PS1, SLUS-01417) tools

Scripts that read the game disc and a running copy of the game, and build the Collection patch.

The disc image, CAN.GAM, the level files and memory dumps are not in the repo.

## Disc files

1. Extract the disc from the CHD: `chdman extractcd -i <game>.chd -o hp1.cue` (makes hp1.cue and hp1.bin).
2. `python iso_extract.py hp1.bin disc` copies the files out (CAN.GAM, POTTER.DAT, POTTER.DIR, ...).
3. `python dat_extract.py disc/POTTER.DIR disc/POTTER.DAT wad` splits POTTER.DAT into the level files (T1L<level>M<map>.WAD).
4. Copy `disc/CAN.GAM` here (next to this README).

`hpdis.py` lists CAN.GAM word by word, `sdis.py` lists a level file's scripts, `census.py` and `placements.py` list what each level file places, `beans.py`, `cards.py` and `cardflags.py` find the collectibles, `doors.py` the doors between maps, `objs.py` the live objects in a memory dump.

## Test copy (DuckStation on a PC)

A separate portable DuckStation with the same disc and a save state, its GDB server on (`[Debug] EnableGDBServer = true`, port 2345). Never the copy you play.

- `gdb.py`: reads and writes memory, breakpoints.
- `press.py cross` presses a button for one frame (`start`, names ending in `2` for the second pressed word, `_r` for a button let go).
- `warp.py` goes to a map, `warpall.py` to every map in turn.
- `alloclog.py` logs which save flag (or, with `BPS=80037e60,80037f14`, which byte counter) each object takes while maps load. `alloc_all.json`, `alloc_18.json` and `byte_all.json` are the logs of every map.
- `offscreen.ps1 -ProcId <pid>` moves the emulator window off screen without taking focus, `capwin.ps1 -ProcId <pid> -Out x.png` captures it.
- `refscan.py` looks for code and data that point into a RAM range, `primuse.py` and `primafter.py` measure the drawing buffer, `expect.py` prints what the Collection screen should show for the save in the test copy.

## Collection patch (`collection/`)

`python collection/build.py` (or `python collection/build.py <path to CAN.GAM>`) checks every hooked instruction against CAN.GAM and writes `../Collection/SLUS-01417.cht` and `../Collection/gamesettings_SLUS-01417.ini`.

`areas.py` holds the 28 areas and what each one has (from the logs), `psxasm.py` is the PS1 assembler on top of `asm.py` (it refuses load-delay mistakes and two-word instructions after a jump).
