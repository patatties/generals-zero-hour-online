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
- [ ] Modern resolutions + high fps: check what the engine already has, make it the default
- [ ] Multiplayer interface: lobby, player list, ready/start, chat
- [ ] Steam: build and test online play on Windows with two Steam accounts (code in `docs/steam.md`)
- [ ] Steam: launch option or helper so a Steam "Join game" starts our exe when it is not running on the `NetSocket` interface

## Netcode (`docs/netcode.md`)
- [x] One transport interface (`NetSocket`) for LAN/UDP, Steam and other backends
- [ ] Non-retail network protocol (larger packets), adaptive retransmit (RTT based instead of 2 s), smaller frame grouping
- [ ] Join check: protocol version + hash of exe/simulation build, data and map; refuse mismatches in the lobby
- [ ] Desync diagnostics: per-subsystem CRC dump and a bundle on mismatch
- [ ] On mismatch drop only the player that differs (instead of ending the match)
- [ ] Later: resync / reconnect via savestate
