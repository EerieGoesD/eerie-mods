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
- Flag numbers that move with the save: an area hands out numbers in placement order as it loads, so a thing that takes one only at some points in the story moves every number after it (Hedwig's feathers, the students in Flipendo Lesson). `survey_state.py S|C` logs every map with the user's save and story flags all on or all off, `survey_mapflags.py` with each area's own flags all on and all off, `survey_allflags.py U|S` with every area's flags on, `survey_bytes.py` the byte counters; `bisect_flag.py`, `bisect_own.py`, `bisect_save.py` and `bisect_bytes.py` narrow a moved number down to the flags or save bytes that move it; `cmp_mapflags.py` compares the own-flag logs. `check_shifts.py` replays every logged load through `areas.shift_rules` (they need `st/deck_hedwig.bin`, a 2 MB RAM dump of the user's game, and `st/test_saveblock.bin`, the test copy's save block: 0x1800 bytes from 0x80081184).
- `refscan.py` looks for code and data that point into a RAM range, `primuse.py` and `primafter.py` measure the drawing buffer, `expect.py` prints what the Collection screen should show for the save in the test copy. `fillstate.py fill [area names to keep]` marks everything else picked up in the test copy, `fillstate.py restore` puts the save's own values back.
- `visit_now.py <ram dump> <level,map>...` puts the save block from a dump of the user's game into the test copy, enters each area and lists the beans and frogs still standing there (what the user sees on walking in). `tele.py <ram dump> <level,map> <x,y,z>` does the same and moves Harry to a spot; `mvh.py <x,y,z>` moves him again, for a screenshot.

## Collection patch (`collection/`)

`python collection/build.py` (or `python collection/build.py <path to CAN.GAM>`) checks every hooked instruction against CAN.GAM and writes `../Collection/SLUS-01417.cht` and `../Collection/gamesettings_SLUS-01417.ini`.

`areas.py` holds the 28 areas and what each one has (from the logs), plus the rules for areas whose flag numbers move with the save (`shift_rules`, from `alloc_feathers.json` and `survey_mapflags.json`), `psxasm.py` is the PS1 assembler on top of `asm.py` (it refuses load-delay mistakes and two-word instructions after a jump).

`collection/roomtable.py` splits each area into the rooms its beans and cards stand in (`collection/room_items.json`) and gives every room of a level file its points for Current Location (`collection/room_seeds.json`); `collection/roomnames.py` names the rooms. `collection/expect_rooms.py <ram dump>|live` prints what the Collection screen should show, page by page, for a 2 MB RAM dump of the game or the running test copy.

## Rooms (how `room_items.json` and `room_seeds.json` are made)

Run from this folder, in this order:

1. `python warpall.py` (test copy) keeps a RAM copy of every level file loaded: `st/L<l>M<m>.bin`.
2. `python rooms.py` reads each level's floor from those copies (`topmap.py` draws one: `python topmap.py st/L1M4.bin out.png`) and splits it into pieces that touch: `rooms_all.json` (about 18 MB, not in the repo).
3. `roommerge.py` joins small pieces into the room next to them and, through `roomsplit.py`, cuts long stretches where they narrow; `python roommerge.py` writes `rooms_merged.json`.
4. `python roomassign.py` puts every bean, packet, nest and card in its room: `collection/room_items.json` (cards a script places have their spot in `SCRIPTED`; `cardpos.json` holds the others).
5. `python roomspots.py` (and `roomspots2.py`) pick a standing spot in each room: `room_spots.json`, `room_spots2.json`.
6. `python roomseeds.py` spreads points over each room's floor until every floor square's nearest point belongs to its own room: `collection/room_seeds.json`.
7. `python roommap.py L1M4` draws a level from above with its rooms, beans and cards, `python roomobjs.py L1M4` lists what stands in each room: these named the rooms in `collection/roomnames.py`. `python splittest.py L1M4 <room number>` draws the split of one room.

Test copy: `python colltest.py <ram dump> <l>,<m> <x>,<y>,<z> <tag> [pages]` loads the save block from a dump of the user's game, goes to the area, stands Harry on the spot, opens Collection, prints what it should show and captures each page (`sheet.py` puts captures side by side). `roomshots.py` captures every room, `roomprobe.py`, `zoneat.py` and `walkcheck.py` read Harry's object while he moves.
