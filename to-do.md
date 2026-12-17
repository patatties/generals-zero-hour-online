# To-do

All open work. Done items move to `changelog-decisions.md`. Feasibility study and phase order: `docs/haalbaarheid.md`.

## Decisions needed (user)
- [x] Retail-compatible mode off (user 2026-12-07: "helemaal uit")
- [x] Steam app id 2732960 for Steam features (0.9.9: default in `SteamService.cpp` and `steam_appid.txt`; 480 still possible via `Steam.ini AppID = 480` for tests)
- [ ] Mod name + profile folder (Documents or %LOCALAPPDATA%)
- [x] GitHub repo: public `patatties/generals-zero-hour-online` (GPL-3.0)

## Base
- [ ] Exe finds the Steam install itself (registry/Steam library) and passes it as working dir; can live in any folder
- [ ] Check the exe writes nothing to the Steam folder in normal play (only Documents)
- [x] One-file exe: launcher + zho pak, game reads data from the exe (ZhoPak.cpp); first test with the real engine build pending
- [x] Auto-update at launch of generals.exe (public pre-release zh-online-<v>.pak, in-place rewrite)
- [ ] Auto-update for a mod exe used in someone's own Steam folder (no pak): launcher mode without payload
- [x] Icon for generals.exe (Zero Hour's icon from the GPL source tree since tools.ps1; FileVersion/ProductVersion 0.9.9 added in the launcher's VERSIONINFO resource)
- [x] Version in the main menu (mod/VERSION); own user data folder Documents\My Games\Command and Conquer Generals Zero Hour
- [ ] Test helper `mod/test`: windowed, never takes focus/mouse/keyboard, 10% volume (rules from the other game projects)
- [ ] Release notes for players in English (tracker issue gamesdev-tracker#21): rule in CLAUDE.md, `-NotesFile` in `mod/release-full.ps1`; rewrite the notes of the latest releases (text only)

## Stability
- [ ] Crash reporting: crash dump + log in the user data folder
- [ ] Large address aware / memory limits; known crash bugs
- [ ] Desync: CRC logging per frame, compare tool for two logs

## Map ticks (large 8-player maps)
- [x] Benchmark script: headless replay, ms/tick (`mod/bench.ps1`, branch perf/pathfinder-partition)
- [ ] Per-subsystem timing (Tracy profile build) on the target maps
- [ ] Own baseline replays (7 AI) recorded with our exe on the large vanilla 8-player maps
- [ ] Optimize the hot paths (pathfinding, AI, object updates, ...); every change checked against the baseline
  - [x] Step 1, simulation unchanged: upstream open PRs #3713, #3714, #3715, #3513 ported (pathfinder, getClosestObjects)
  - [ ] Step 2, needs the retail-compatible switch off (agree with netcode thread): path-request delay fix (#2455), fixed pathfinder, per-path cell budget, queue overflow, AIGroup
  - [x] Step 3a: binary heap for the A* open list (PR 40)
  - [x] Step 3b: line expansion stops at listed cells, ground-path width memo (Twilight Flame 7 AI: ticks >33 ms 1291 -> 9)
  - [x] Step 0 of the AoE2 DE plan: 1000-unit stress test (`-autoSkirmishStress`, `lan-test.ps1 -Stress`) and stuck metric
  - [ ] Plan steps 1-5 (stalls, two-level pathfinder, group movement, local avoidance, cheaper object updates); lat: mean <5 ms, p99 <10 ms, 0 ticks >33 ms at 1000 units
  - [x] One-off AI player stalls: AI build-spot search spread over ticks (Defcon 6 worst tick 411 -> 14 ms)
  - [x] Plan step 2: block (hierarchical) path search fixed, cell budgets, goal snap, bounded path optimize, AI findDozer once per frame (1000 units: pathfinding 64 -> 24 s, mean 11.1 -> 8.9 ms)
  - [x] Plan step 3: formation move by default (GroupFormationMove), group attack-move spreads goals, EMP mine upgrade spread
  - [ ] Prelauncher checkbox for GroupFormationMove
  - [ ] Formation blocks of 100+ units collide a lot: wider spacing or split into sub-blocks (with plan step 4)
  - [ ] Zone recalculation after building/destroying structures: 13-15 ms per recalc on Twilight Flame (make incremental)
  - [ ] Group ground path (AIGroup::friend_computeGroundPath from AI scripts): up to 28 ms in one call
  - [ ] Step 3: hierarchical pathfinder + shared group paths; then deterministic parallel pathfinding

## Quality of life
- [x] Detailed post-game statistics (AoE2 DE style): tabs Summary, Military, Economy, Technology, Timeline, Charts on the score screen
- [ ] Modern resolutions + high fps: check what the engine already has, make it the default
- [x] Multiplayer screen (AoE2-DE style): Online/LAN switch, server browser with sort/filters/ping, Steam friends panel, friends-only hosting
- [ ] Multiplayer interface: game setup screen (ready/start) in the same modern style
- [x] Anchored UI scaling for menus and control bar (branch `feat/ui-anchored-scaling`), needs a visual check on 16:9 and 21:9
- [ ] UI scale 80% (`UIScale`, branch `feat/ui-scale`): visual check of menus, lobby and control bar on 1280x720, 1920x1080 and 21:9; prelauncher slider for `UIScale`
- [x] High fps: render rate decoupled from game speed, units/turrets interpolated between logic frames (branch `feat/render-60fps`)
- [x] Hor+ field of view for widescreen (capped at 16:9 by default)
- [ ] Test the high-fps build in a real match on the notebook (smoothness, no desync between two mod exe's)
- [x] Interpolate health bars, ammo/container pips and captions with the drawn position (selection decals still to check)
- [ ] Options menu: max render fps, borderless/vsync; ship DXVK as optional d3d8.dll
- [ ] Higher resolution control bar textures
- [ ] Steam: build and test online play on Windows with two Steam accounts (code in `docs/steam.md`)
- [ ] Steam: launch option or helper so a Steam "Join game" starts our exe when it is not running on the `NetSocket` interface

## Netcode (`docs/netcode.md`)
- [x] One transport interface (`NetSocket`) for LAN/UDP, Steam and other backends
- [ ] Non-retail network protocol (larger packets), adaptive retransmit (RTT based instead of 2 s), smaller frame grouping
- [ ] Join check: protocol version + hash of exe/simulation build, data and map; refuse mismatches in the lobby
- [ ] Desync diagnostics: per-subsystem CRC dump and a bundle on mismatch
- [ ] On mismatch drop only the player that differs (instead of ending the match)
- [ ] Later: resync / reconnect via savestate
