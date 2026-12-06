# The Godfather (PS2, SLUS-21385) tools

Scripts that pull the film reel and safe data out of the game disc for the
pause map patch.

## Run

On the Steam Deck (or any Linux box with Python 3):

1. Extract the ISO from the CHD and unpack it:
   `flatpak run --filesystem=<chd folder> --filesystem=home --command=chdman org.mamedev.MAME extractdvd -i <game>.chd -o ~/gf_work/godfather.iso`
   then `cd ~/gf_work && 7z x godfather.iso GODFATH1.VIV` and copy `refpack.py`, `unpack_all.py` and `find_collectibles.py` into `~/gf_work`.
2. `python3 unpack_all.py` unpacks every RefPack block of `~/gf_work/GODFATH1.VIV` into `~/gf_work/chunks`.
3. `python3 find_collectibles.py` writes `collectibles.json`: 100 film reels (position and entity id) and 100 safes (position and object table key).

`entities.py` lists entities of given types (`python3 entities.py <hex types> out.json`). `refpack.py` is the decompressor the others use.

The disc image, the ISO and the chunks folder are not in the repo.

## Map Collectibles patch (`map_collectibles/`)

Builds `../MapCollectibles/SLUS-21385_D850707E.pnach` from `collectibles.json`.

1. Make a 32 MB memory dump of the running game (any save state in free roam): on the Deck, `head -c 33554432 /proc/<pcsx2 pid>/fd/<n> > dump.bin`, where `<n>` is the descriptor that points to `/dev/shm/pcsx2_<pid>`.
2. `GF_DUMP=dump.bin python map_collectibles/build.py` checks the hooks and the free memory in the dump and writes the .pnach. The dump is only used to look up each safe's place in the game's building list.
3. `GF_DUMP=dump.bin python map_collectibles/build.py live` writes `live.json`; on the Deck `python3 live_write.py <pid> <fd> < live.json` writes the patch into the running game (add `--replace` over an earlier test version). Save a state and load it so the new code runs.

`asm.py` is the MIPS assembler, `mips.py` the disassembler, `emu.py` a small PS2 CPU emulator used to run the patch code on a dump, `gsicon.py` decodes and encodes the game's 16x16 map icons, `validate.py` runs the PCSX2 patch database's file checks.
