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
