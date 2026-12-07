# Changelog and decisions

## 2026-12-07 (high fps)
- Research report on modern resolutions and 60 FPS: logic stays at 30 Hz (lockstep, determinism, all
  frame-based timers), the render rate is raised and interpolated. A 60 Hz logic mode like Generals Online's
  is possible later but costs months of retuning.
- Render fps decoupled from game speed (`FramePacer` decoupled mode): the INI/skirmish/script fps limit now
  only sets the game speed; the render rate has its own limit, by default the display refresh rate.
  Options.ini keys: `DecoupledRenderFps` (yes), `MaxRenderFps` (0 = refresh rate, a number, or `uncapped`),
  `RenderInterpolation` (yes). Headless runs keep the old coupling.
- Drawables of logic objects and their turrets are drawn between the previous and current logic frame
  (`Drawable::applyRenderInterpolation`, `W3DModelDraw::interpolateTurret`). Jumps over 100 units snap.
  Render-only, so it cannot desync; costs up to one logic frame (33 ms) of visual latency.
- Hor+ field of view: 4:3 vertical view kept on wide displays, extra view at the sides up to
  `MaxViewAspectRatio` in Options.ini (default 16:9, so ultrawide gives no multiplayer advantage).

## 2026-12-07
- End result (user): Generals Zero Hour packed together into one .exe, delivered to
  `W:\Command and Conquer Generals ZH`. That exe holds EA data, so it is local only, never in the repo.
- GitHub repo: public, `patatties/generals-zero-hour-online` (user). The mod source goes there; the packed exe only to W:.
- Auto-update (user): existing exe's and modded installs update themselves at launch. `CLAUDE.md`/`AGENTS.md` added with the user's rules.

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
- **No fork** (user decision): own project. The engine source is imported into `engine/` as one squashed
  `git subtree` commit (upstream commit 7cd970487); this repo is GPL-3.0 (`LICENSE.md`) because it
  contains that code. Test replays (`GeneralsReplays`) live outside the repo in `%USERPROFILE%\GeneralsBuild`.
- Goal extended with quality of life (user): good multiplayer interface, Steam direct join + server
  browser, modern resolutions, high fps, stable multiplayer without crashes or desyncs.
- First build (`mod/build.ps1`, VS 2022 x86 + ATL/MFC component) works. Exe outside the Steam folder with
  `-setCwd <steam dir>` loads the vanilla data; Steam folder verified unchanged.
- First measurement: retail replay 2v6 Hard AI (8 players, 11:35, 20,850 frames), headless with
  `-ignoreReplaySyncErrors`: 103 s, ~4.9 ms/tick. The retail replay desyncs from frame 110 with our MSVC
  build (expected: not retail compatible), so the real baseline will use our own replays.
- Feasibility study written (`docs/haalbaarheid.md`): all goals feasible; realistic tick target ~2x
  average and most >33 ms spikes gone (pathfinding = 70% of time in 8-AI games per upstream); key lever is
  turning off `RETAIL_COMPATIBLE_*` (fixes, GameMath, new pathfinder). Verified: exe not large-address-aware;
  EA's `steam_api.dll` in the game folder exports the lobby/P2P/invite functions; Generals Online's client
  is public GPL-3 and has a Steam-networking transport to learn from.
