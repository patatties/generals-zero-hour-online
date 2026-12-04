# Goal

A mod for vanilla Command & Conquer Generals: Zero Hour (Steam) that:

1. Makes the game **much more stable** (crashes, hangs, memory/out-of-memory, desyncs).
2. **Optimizes map ticks** (simulation frame time) heavily for specific heavy maps.
3. Leaves **all vanilla files untouched**: nothing in the Steam folder is changed or added.
4. Is **one own .exe** that contains all mod files and uses the vanilla game data as much as possible
   (it reads the `.big` files from the Steam install).

## Approach

- Base: EA's released Zero Hour source code (GPL-3.0), through the community fork
  TheSuperHackers/GeneralsGameCode, which builds a replacement game exe with modern MSVC + CMake and
  already carries many stability fixes. Our exe = that code + our patches.
- One file: mod data (our `.big`/INI overrides, if any) is embedded in the exe and mounted as an extra
  archive by the engine's file system, on top of the vanilla archives (same idea as GTA2's `vfs.c`).
- Measuring: deterministic replays of the target maps, run headless, timing the logic tick, before and
  after each change.
- License: the source is GPL-3.0, so this repo's engine code is GPL-3.0 too. EA's game data is never in
  the repo.
