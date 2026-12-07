# To-do

All open work. Done items move to `changelog-decisions.md`. Feasibility study and phase order: `docs/haalbaarheid.md`.

## Decisions needed (user)
- [ ] Retail-compatible mode off (all ~500 upstream fixes, some change gameplay) or only crash/desync fixes
- [ ] Steam app id 2732960 for Steam features (dev on test app 480)
- [ ] Mod name + profile folder (Documents or %LOCALAPPDATA%)
- [x] GitHub repo: public `patatties/generals-zero-hour-online` (GPL-3.0)

## Base
- [ ] Exe finds the Steam install itself (registry/Steam library) and passes it as working dir; can live in any folder
- [ ] Check the exe writes nothing to the Steam folder in normal play (only Documents)
- [ ] Embed mod files in the exe (resource archive mounted by the file system); single-file exe incl. DLLs
- [ ] Auto-update at launch for existing exe's and modded installs (GitHub releases)
- [ ] Own name/version/icon for the exe; own user data folder or a subfolder, so vanilla settings stay vanilla
- [ ] Test helper `mod/test`: windowed, never takes focus/mouse/keyboard, 10% volume (rules from the other game projects)

## Stability
- [ ] Crash reporting: crash dump + log in the user data folder
- [ ] Large address aware / memory limits; known crash bugs
- [ ] Desync: CRC logging per frame, compare tool for two logs

## Map ticks (large 8-player maps)
- [ ] Benchmark script: headless replay, ms/tick, per-subsystem timing (profile build)
- [ ] Own baseline replays (7 AI) recorded with our exe on the large vanilla 8-player maps
- [ ] Optimize the hot paths (pathfinding, AI, object updates, ...); every change checked against the baseline

## Quality of life
- [x] High fps: render rate decoupled from game speed, units/turrets interpolated between logic frames (branch `feat/render-60fps`)
- [x] Hor+ field of view for widescreen (capped at 16:9 by default)
- [ ] Test the high-fps build in a real match on the notebook (smoothness, no desync between two mod exe's)
- [x] Interpolate health bars, ammo/container pips and captions with the drawn position (selection decals still to check)
- [ ] UI: uniform scaling with left/center/right anchors for menus and control bar (no more stretching on 16:9/21:9), UI scale option
- [ ] Options menu: max render fps, borderless/vsync; ship DXVK as optional d3d8.dll
- [ ] Higher resolution control bar textures
- [ ] Multiplayer interface: lobby, player list, ready/start, chat
- [ ] Steam: lobbies (server browser), invite/join friend, P2P transport (Steam networking)
