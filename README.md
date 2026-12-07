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

## Delivery

End result: Generals Zero Hour packed into one .exe, copied to `W:\Command and Conquer Generals ZH`.
That exe contains EA game data, so it is only built and delivered locally, never pushed to GitHub.

## Repo

| Path | What |
|------|------|
| `engine/` | game source: EA's GPL-3.0 code, imported from TheSuperHackers/GeneralsGameCode (subtree) |
| `mod/` | our build and test scripts |
| `goal.md`, `to-do.md`, `changelog-decisions.md` | goals, work list, decisions |

## Game install (this PC)

| What | Where |
|------|-------|
| Zero Hour (Steam app 2732960) | `C:\Program Files (x86)\Steam\steamapps\common\Command & Conquer Generals - Zero Hour` |
| Profile, saves, maps, replays | `Documents\Command and Conquer Generals Zero Hour Data` |

License: GPL-3.0 (`LICENSE.md`). EA's game files are never part of this repository.
