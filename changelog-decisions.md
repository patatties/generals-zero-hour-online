# Changelog and decisions

## 2026-12-04
- Project folder created. Goal for now: the vanilla game.
- Generals Online removed completely: uninstaller run (GO exes, EasyAntiCheat files, plugins, EOS SDK,
  Sentry, Discord RPC removed from the game folder), `GeneralsOnlineData` and `GeneralsOnlineCrashData`
  deleted from Documents. The shared `EasyAntiCheat_EOS` Windows service is left in place (other games
  such as Helldivers 2 may use EAC).
- GenPatcher leftovers removed (`CustomContentMaps.big`, `game.dat-GAMING-PC.log`,
  `Documents\Command and Conquer Generals Data`), plus the profile: 578 downloaded maps, map previews,
  replay, crash dumps and the ini files (they held Generals Online/community settings). Only
  `Save\steam_autocloud.vdf` kept.
- Steam verify: 1 file restored, `Data\INI\INIZH.big` (had been replaced). Install is vanilla again.
- Goal set (see `goal.md`): stability + map-tick optimization, own single exe, vanilla files untouched.
  Base: EA's GPL-3.0 source via TheSuperHackers/GeneralsGameCode.
- Multiplayer/replays: **mod-only** (user decision). Simulation optimizations may change game logic;
  network games only against players with the same mod exe. A vanilla/retail-compatible build is not a goal.
- Target maps for tick optimization: large 8-player maps (with many AI armies).
- Toolchain: VS 2022 Build Tools (C++ x86, Windows 11 SDK, CMake) installed via winget (user approved).
- Engine: TheSuperHackers/GeneralsGameCode cloned into `engine/` (own git repo, ignored by this repo for
  now), with the `GeneralsReplays` submodule. Their `AI_POLICY.md` forbids autonomous AI agents from
  opening pull requests/comments: **we never submit anything upstream**; we only pull their changes.
- Measuring tool: the engine's headless replay mode (`-headless -replay x.rep -jobs N`).
