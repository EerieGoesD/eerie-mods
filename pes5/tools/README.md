# PES 5 patch tools

The scripts that made the three PES 5 patches (PAL, SLES-53544). Game memory dumps (`*.bin`) are not in the repo.

## Memory dumps

Run PES 5 in PCSX2 on the Steam Deck, then from `optimal_squad/`:

```
./dump.sh ram_oc1
```

This copies the game's 32 MB of memory to `ram_oc1.bin`. First set the Deck's address in `deck.sh` and `dump.sh`, and the PCSX2 memory file number in `dump.sh` (`/proc/<pid>/fd/<n>`, found with `ls -l /proc/<pid>/fd`).

## Overall Rating (`overall_rating_real_names/`)

- `build.py` holds the patch's MIPS code (`cave`) and every hook. `python3 build.py ram.bin` checks that the original instructions at the hook sites match the dump.
- `asm.py` assembles the code, `mips.py` disassembles it, `emu.py` runs game functions on a dump.

## Optimal Squad (`optimal_squad/`)

```
python3 make_of.py <full .pnach with all three sections>
```

This writes `out/OptimalSquad/SLES-53544_BFDF7C5A.pnach`. The source is `oc_src_orig.txt`, changed by `oc_build.py`, `oc_v2.py` and `oc_v3.py`. `test_oc3.py ram.bin` runs it on a dump.

## Real Names (`overall_rating_real_names/names/`)

From `overall_rating_real_names/`:

```
python3 names/textscan.py ram_oc1.bin
python3 names/gen_names.py ram_oc1.bin
```

These write `names/section.txt`, the `[Real Names]` section. The name lists are `clubs.txt`, `players.txt` and `stadiums.txt`.

## Checks

`validate.py <file.pnach>` runs the same checks as PCSX2's patch repository.
