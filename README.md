# Generals

A mod for vanilla C&C Generals: Zero Hour (Steam): more stable, faster map ticks, modern quality of life,
in one own exe that leaves the Steam install untouched. See `goal.md`; read `to-do.md` first; decisions
are logged in `changelog-decisions.md`.

## Build

Needs Visual Studio 2022 Build Tools (C++ x86, Windows SDK, ATL/MFC, CMake).

```powershell
powershell -ExecutionPolicy Bypass -File mod\build.ps1
```

Output: `%USERPROFILE%\GeneralsBuild\win32\GeneralsMD\Release\generalszh.exe` (outside OneDrive).
For now start it with `-setCwd "<Steam>\steamapps\common\Command & Conquer Generals - Zero Hour"`.

## Delivery: one exe

`generals.exe` is the whole game in one file: the launcher (`mod/launcher/launcher.c`) with Zero Hour appended
as a zho pak (`mod/pak/zhopak.h`). It contains EA's game files, so it is built and delivered locally only
(`W:\Command and Conquer Generals ZH\generals.exe`), never pushed to GitHub.

```powershell
powershell -ExecutionPolicy Bypass -File mod\release-full.ps1            # build, pack, copy to W:
powershell -ExecutionPolicy Bypass -File mod\release-full.ps1 -Publish   # + public update (coordinator only)
powershell -ExecutionPolicy Bypass -File mod\pack.ps1 -GameDir <dir>     # pack only
```

- The launcher writes only the programs (game exe, DLLs, Miles plugins) to the run folder; the game reads all
  other files straight from `generals.exe` (`engine/Core/GameEngineDevice/.../Win32Device/Common/ZhoPak.cpp`).
- Everything it writes is in `Documents\My Games\Command and Conquer Generals Zero Hour\`: options, saves,
  replays, maps, `run\` (the programs while the game runs), `update\`, and the logs `launcher.log` and
  `zho-files.log`. No registry, no %TEMP%, nothing next to the exe (except the exe itself on an update).
- Self-update: at start it checks the releases of this repo for a newer `zh-online-<version>.pak` (our GPL
  files only), keeps it in `update\`, uses it at once and rewrites `generals.exe` with it while the game runs.
  Off: `ZHO_NOUPDATE=1` or a file `no-update` in the profile folder.
- The mod version (`mod/VERSION`) is shown small in the bottom-left corner of the main menu.
- Tests: `ZHO_TEST=1` (no update check unless `ZHO_UPDATE_URL` is set, own run folder `run-test`),
  `ZHO_SAVES=<folder>` (profile folder elsewhere).

## Command line (TwoFly, shortcuts)

`generals.exe` passes its command line on to the game. With a join or host switch it skips the settings window
and goes straight to the multiplayer screen. When the target cannot be reached it stays in the normal multiplayer
screen (never a dead end) and writes the reason to `Logs\game.log` in the profile folder. Passwords never appear
in a log (`launcher.log` shows `-password ***`).

| Switch | What it does |
|--------|--------------|
| `--update-only` | Runs the normal self-update (same checks, same files and the same place as a normal start: `update\<version>.pak`, the content paks, the exe rewritten in place), then exits. No settings window and no game. It never shows a dialog that waits for a click. Started hidden, it shows nothing. **Exit code** `0` = up to date or updated, `1` = update failed (offline, bad download), `2` = updates are off (`no-update` file or `ZHO_NOUPDATE=1`). `launcher.log` gets an `update-only: ...` line that says which. |
| `-steamJoin <account id>` | Online (Steam): joins that friend's game (what Steam's *Join game* passes). |
| `-join <ip or name>` | LAN: joins the game hosted at that address as soon as it is listed. If it is not listed (yet, or on another network), it asks that host directly. It tries every 3 s for 20 s, then stays in the LAN screen. |
| `-password <pw>` | With `-join`: the host's password. With `-host`: players can join only with this password. The game shows as `<name> [password]` in the browser. |
| `-host lan\|online` | Creates a game in the LAN or Online (Steam) screen and waits in its setup screen. The host still presses Start when everyone is in. Online needs Steam: without it, the main menu says why. |
| `-gameName <name>` | The game's name in the browser, up to 32 characters (default: the host's player name). |
| `-hostMap <map>` | The map, by its folder name (`"Tournament Desert"`), by the name shown in the game, or by its path under `Maps` (`"Maps\Tournament Desert\Tournament Desert.map"`). Only multiplayer maps. If the map is not found, the last map is used (logged). `-map` is EA's switch to load a map at once, so this one is `-hostMap`. |
| `-players <n>` | At most n players (2..8): the other open slots are closed. |
| `-startingCash <n>` | Starting money: the nearest amount in the setup screen's list (the log says which one was picked). |
| `-superweapons on\|off` | `off` checks *Limit Superweapons*. |
| `-who all\|friends` | Online only: `friends` shows the game to your Steam friends only (*Friends only*). |

Example: `generals.exe -host lan -gameName "Friday night" -hostMap "Tournament Desert" -players 4 -startingCash 20000 -superweapons off -password secret`.

The game name and the password check need this version on both sides (`MSG_ZHO_GAME_TITLE` and the password hash
in the join request, `engine/Core/GameEngine/Include/GameNetwork/ZhoQuickPlay.h`). Only the same build plays together anyway.

## Repo

| Path | What |
|------|------|
| `engine/` | game source: EA's GPL-3.0 code, imported from TheSuperHackers/GeneralsGameCode (subtree) |
| `mod/` | our build, pack and release scripts; `mod/launcher` (the one-file exe), `mod/pak` (its archive format) |
| `goal.md`, `to-do.md`, `changelog-decisions.md` | goals, work list, decisions |

## Game install (this PC)

| What | Where |
|------|-------|
| Zero Hour (Steam app 2732960) | `C:\Program Files (x86)\Steam\steamapps\common\Command & Conquer Generals - Zero Hour` |
| Profile, saves, maps, replays | `Documents\Command and Conquer Generals Zero Hour Data` |

License: GPL-3.0 (`LICENSE.md`). EA's game files are never part of this repository.
