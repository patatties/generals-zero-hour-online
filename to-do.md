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
- [x] One-file exe: launcher + zho pak, game reads data from the exe (ZhoPak.cpp); first test with the real engine build pending
- [x] Auto-update at launch of generals.exe (public pre-release zh-online-<v>.pak, in-place rewrite)
- [ ] Auto-update for a mod exe used in someone's own Steam folder (no pak): launcher mode without payload
- [ ] Icon for generals.exe (own GPL-free icon; EA's icon may only go into the local full exe)
- [x] Version in the main menu (mod/VERSION); own user data folder Documents\My Games\Command and Conquer Generals Zero Hour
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
- [ ] Steam: lobbies (server browser), invite/join friend, P2P transport (Steam networking) on the `NetSocket` interface

## Netcode (`docs/netcode.md`)
- [x] One transport interface (`NetSocket`) for LAN/UDP, Steam and other backends
- [ ] Non-retail network protocol (larger packets), adaptive retransmit (RTT based instead of 2 s), smaller frame grouping
- [ ] Join check: protocol version + hash of exe/simulation build, data and map; refuse mismatches in the lobby
- [ ] Desync diagnostics: per-subsystem CRC dump and a bundle on mismatch
- [ ] On mismatch drop only the player that differs (instead of ending the match)
- [ ] Later: resync / reconnect via savestate
