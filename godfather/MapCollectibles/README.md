# Map Collectibles

Marks every film reel and safe you have not collected yet on the pause map in The Godfather.

## What it shows

- **Brown X:** a film reel not yet picked up.
- **Pink X:** a safe not yet cracked.
- **Films** and **Safes** rows in the map legend (press Square for Show/Hide Menu).

Once you pick up a reel or crack a safe, its X is gone the next time you open the map. The patch reads your progress from the game, so existing saves work.

## How it works

1. All 100 film reels and 100 safes, with their positions, were taken from the game disc.
2. Each time the map opens, the patch checks which of them the game has marked as collected.
3. It adds an X for each one that is left, using a recoloured copy of the map's own X.

## Requirements

- [PCSX2](https://pcsx2.net)
- The Godfather, US release, serial SLUS-21385, CRC D850707E. The patch does not load for other regions or versions.

## Install

1. Copy `SLUS-21385_D850707E.pnach` into the `patches` folder inside PCSX2's data folder. On a Steam Deck this is `/home/deck/.config/PCSX2/patches/`.
2. Open the game's Properties in PCSX2, go to Patches and tick **Map Collectibles**.
3. Start the game.

If the `patches` folder already has a `SLUS-21385_D850707E.pnach` of yours, copy the `[Map Collectibles]` section into it instead of replacing the file.

## Tools

The scripts that made this patch are in [tools](../tools).

## Contact

Questions or bug reports: eeriegoesd@gmail.com, [eeriegoesd.com](https://eeriegoesd.com) or [Report Issue](https://github.com/EerieGoesD/eerie-mods/issues)

## Support

If you'd like to support my mods or other projects, feel free to [buy me a coffee](https://buymeacoffee.com/eeriegoesd).
