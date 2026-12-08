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
