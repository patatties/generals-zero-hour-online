# Bundled custom maps

generals.exe ships with 106 popular custom Zero Hour maps. On first start, and again when the mapset changes, the
game copies them into `Documents\My Games\<user data folder>\Maps\`. They show up under "Unofficial maps".

| File | What it does |
|---|---|
| `manifest.json` | The packs: download URLs, size, sha256, and which maps from each pack are bundled. `mapsetVersion` triggers a reinstall when it changes. |
| `fetch-maps.ps1` | Downloads the packs to `build/maps-cache/`, checks the sha256 and writes `build/bundled-maps/<Map>/...` plus `bundled-maps.version`. Map files never go into git. |
| `CREDITS.md` | Source and map authors. |
| `test/run-test.ps1` | Builds `InstallBundledMaps` with `zig c++` and test stubs, and runs it against a temporary user data folder. |

Engine side: `engine/GeneralsMD/Code/GameEngine/Source/Common/System/BundledMaps.cpp`. `GameEngine::init` calls
`InstallBundledMaps("BundledMaps\\", TheGlobalData->getPath_UserData())` right before it builds `TheMapCache`.
The engine reads the maps through `TheLocalFileSystem`, so they come from the pak inside generals.exe, or from a real
`BundledMaps\` folder in the working directory when there is no pak. The function writes only below the user data
folder:

- `Maps\<Map>\...`: new files only. An existing file is never overwritten, so maps a player edited stay as they are.
- `bundled-maps.version`: written once every file has been copied. If it already matches, nothing happens at start.
- `bundled-maps.log`: one line per install run, with how many files it copied, kept or failed.

Without bundled maps (no `BundledMaps\bundled-maps.version`) the call does nothing.

## Which packs

The GenPatcher Community Map Pack has four parts:

| Pack | id | Bundled |
|---|---|---|
| Skirmish & multiplayer | `mskr` | all 67 ZH maps |
| AOD & comp-stomp | `maod` | all 36 ZH maps |
| Mod & no-money | `mscr` | only the cXn no-money 1v1, 2v2 and 3v3 maps, which are competitive staples. The other maps belong to mods or game modes. |
| SP/MP co-op missions | `mmis` | no: missions only work in Skirmish, not in LAN or online lobbies |

The packs also hold `CCG/` maps, which are for vanilla Generals; those are not used.

## Updating the mapset

When GenPatcher publishes new packs, the sha256 in `manifest.json` stops matching and `fetch-maps.ps1` fails. In
that case:

1. Download the new packs.
2. Update `size`, `sha256` and `maps` in `manifest.json`.
3. Raise `mapsetVersion`.
4. Regenerate `CREDITS.md`.

## Known gaps

- `mskr` also ships custom terrain textures and models in `ZH/BIG/Art/` (`.webp`/`.avif` images and a few `.W3D`
  files). GenPatcher turns these into a `.big`. They are not bundled yet. These maps reference them, so they may
  show missing textures:
  - Instant-Shock Arena v2
  - Coastal Shock
  - Echo Isle
  - Forest of Camelot ZH v4
  - Forgotten Valley
  - Han Dynasty v3
  - Sand Islands v5
  - Thy Kingdom Lagoon
  - Pagasa Fortress
  - Rain Forests v1

  The fix is to convert the images to `.tga`/`.dds` and add them to the pak under `Art\`.
- The game searches map folders with `*.`, so it skips folder names that contain a dot. `fetch-maps.ps1` turns
  such dots into `_`, in the folder and in the `<Name>.map`/`.tga`/`.txt` named after it, so that
  `Maps\<Name>\<Name>.map` still matches. `test/test-fetch-rename.ps1` tests this. The current mapset has no
  such maps; this protects future packs.
