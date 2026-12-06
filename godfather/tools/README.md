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
