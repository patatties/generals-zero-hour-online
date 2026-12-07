# Goal

A mod for vanilla Command & Conquer Generals: Zero Hour (Steam) that:

1. Makes the game **much more stable** (crashes, hangs, memory/out-of-memory, desyncs).
2. **Optimizes map ticks** (simulation frame time) heavily for large 8-player maps.
3. Leaves **all vanilla files untouched**: nothing in the Steam folder is changed or added.
4. Is **one own .exe**: the end result is Generals Zero Hour packed together into a single .exe
   (user decision 2026-12-07), delivered to `W:\Command and Conquer Generals ZH`. That packed exe
   contains EA game data, so it is built and delivered locally only, never published. Dev builds can
   still read the `.big` files from the Steam install.
   Every existing exe and modded install **auto-updates at launch** to the latest mod version
   (user rule 2026-12-07); the mod version is shown small in the main menu.
5. Has the quality-of-life features of a modern version:
   - a good multiplayer interface;
   - Steam: direct join (invite / join friend) and a server (lobby) browser;
   - modern resolutions (widescreen, high DPI) and high fps (render decoupled from the 30 Hz logic);
   - stable multiplayer sessions: no crashes, no desyncs (and a clear report if one ever happens).

Multiplayer and replays are mod-only: they only need to work against players with the same mod exe.

## Approach

- Our own project, not a fork. EA's released Zero Hour source code (GPL-3.0) is imported into `engine/`
  from TheSuperHackers/GeneralsGameCode (it builds with modern MSVC + CMake and already carries many
  fixes, high-fps and resolution work). We take from it whatever gives the best result and change it
  freely; their later changes can still be pulled in (`git subtree pull`). We never submit anything to
  their project (their AI policy forbids AI agents from doing so).
- One file: mod data is embedded in the exe and mounted as an extra archive by the engine's file system,
  on top of the vanilla archives (same idea as GTA2's `vfs.c`).
- Measuring: deterministic replays of the target maps, run headless, timing the logic tick, before and
  after each change.
- License: this repo contains GPL-3.0 code, so it is GPL-3.0 (`LICENSE.md`). EA's game data is never in
  the repo.
