# Bundled custom maps

generals.exe ships with 116 popular custom Zero Hour maps. On first start, and again when the mapset changes, the
game copies them into `Documents\My Games\<user data folder>\Maps\`. They show up under "Unofficial maps".

| File | What it does |
|---|---|
| `manifest.json` | The sources: GenPatcher `packs` and other `mapSources` (tournament map packs), with download URLs, size, sha256, and which maps from each are bundled. `mapsetVersion` triggers an install of new maps when it changes. |
| `fetch-maps.ps1` | Downloads the sources to `build/maps-cache/`, checks the sha256 and writes `build/bundled-maps/<Map>/...` plus `bundled-maps.version`, the converted map art to `build/bundled-art/Art/...`, and `build/map-sources/maps.sources` for the game's own map download. Map files never go into git. |
| `convert-art.ps1` | Turns the packs' `.webp`/`.avif` map textures into `.tga` (used by `fetch-maps.ps1`). |
| `CREDITS.md` | Sources and map authors. |
| `test/run-test.ps1` | Builds `InstallBundledMaps` with `zig c++` and test stubs, and runs it against a temporary user data folder. |
| `test/test-fetch-rename.ps1` | Tests the dot renaming of map folders. |
| `test/test-single-and-art.ps1` | Tests that only map files are taken from a downloaded archive, and the image to `.tga` conversion. |
| `test/run-download-test.ps1` | Builds the game's map download (`MapDownloadsCore.cpp`) with MSVC x86 and tests it against a local HTTP server (`serve.ps1`): zip, 7z (also a real GenPatcher pack), rar, single `.map`, nothing overwritten, a second run does nothing, sha256 mismatch, offline source, mirror fallback. |

Engine side: `engine/GeneralsMD/Code/GameEngine/Source/Common/System/BundledMaps.cpp`. `GameEngine::init` calls
`InstallBundledMaps("BundledMaps\\", TheGlobalData->getPath_UserData())` right before it builds `TheMapCache`.
The engine reads the maps through `TheLocalFileSystem`, so they come from the pak inside generals.exe, or from a real
`BundledMaps\` folder in the working directory when there is no pak. The function writes only below the user data
folder:

- `Maps\<Map>\...`: new files only. An existing file is never overwritten, so maps a player edited stay as they are.
- `bundled-maps.version`: written once every file has been copied. If it is the same or newer, nothing happens at start.
- `bundled-maps.log`: one line per install run, with how many files it copied, kept or failed.

Without bundled maps (no `BundledMaps\bundled-maps.version`) the call does nothing.

## Which packs

The GenPatcher Community Map Pack has four parts:

| Pack | id | Bundled |
|---|---|---|
| Skirmish & multiplayer | `mskr` | all 67 ZH maps, plus the map art in its `ZH/BIG/Art` (see below) |
| AOD & comp-stomp | `maod` | all 36 ZH maps |
| Mod & no-money | `mscr` | the cXn no-money 1v1, 2v2 and 3v3 maps, which are competitive staples, and Casino - Islands Of Fortune v6 (a Casino game-mode map for plain Zero Hour). The other maps belong to mods or game modes. |
| SP/MP co-op missions | `mmis` | no: missions only work in Skirmish, not in LAN or online lobbies |

The packs also hold `CCG/` maps, which are for vanilla Generals; those are not used.

## Competitive maps from other sources

`mapSources` lists downloads that are not GenPatcher packs: the map packs World Series organisers attach to their
GameReplays.org posts, and single-map downloads. Each download is unpacked into its own new, empty folder, nothing in
it is run, and only the maps listed in the manifest are taken, and of those only `.map`, `.tga`, `.ini`, `.str`,
`.txt` and `.wak` (water waves) files from the map's own folder. A map keeps the folder name it has in the tournament pack (for example
`Tiny Tactics ZH v2`), so it matches the copy other players have.

| Source | Maps |
|---|---|
| `gr-ws2026` (World Series 2026 pack) | Arabia v2, Koujou Okawa v3, Oxygen 1, Tremble v2 |
| `gr-ws2025` (World Series 2025 pack) | Battle Plan ZH v3, Shivas Paradise v4, Thermopylae v5, Tiny Tactics ZH v2 |
| `gr-canyonfrost` (World Series 2021 download) | Canyon Frost ZH v1 |

Not bundled: Casino Island v1_06 (DR_Detox), because no download without a login could be found.

To add a map: add it to an existing source's `maps` (with `mapFile`, its path inside the download, when there is
more than one `.map`), or add a source with its `url`, `archive` (`zip`, `rar`, `7z` or `map`), `size` and `sha256`.
Check that the name is not one of the official maps or already bundled (`fetch-maps.ps1` refuses duplicates), raise
`mapsetVersion` and add the map to `CREDITS.md`.

## Map art

Ten `mskr` maps use textures and models that are not in Zero Hour: GenPatcher ships them in `ZH/BIG/Art/` as
`.webp`/`.avif` images (Art/Terrain: InshA1, InshA2, InshB1, InshB2, TKLyo; Art/Textures: ADConc3, ADMtlPipe,
NewWater) and three `.W3D` pipe models. The maps ask for `.tga` files (`Texture = InshA1.tga` in `map.ini`,
`StandingWaterTexture = NewWater.tga`, texture names inside the models). `convert-art.ps1` decodes the images with
Windows' own imaging codecs (WIC through WPF; WebP needs the "WebP Image Extensions" and AVIF the "AV1 Video
Extension" from the Microsoft Store, which Windows 11 normally has) and writes uncompressed `.tga` files with the
same base name, in the same folder. `.W3D` files are copied as they are. The result goes to
`build/bundled-art/Art/{Terrain,Textures,W3D}/`.

The pack step puts that folder into generals.exe as `Art\...`, next to EA's data. The game reads it from there: it is
not copied to the user's profile.

Maps that use it: Instant-Shock Arena v2, Coastal Shock, Echo Isle, Forest of Camelot ZH v4, Forgotten Valley,
Han Dynasty v3, Sand Islands v5, Thy Kingdom Lagoon, Pagasa Fortress, Rain Forests v1.

## Downloads by the game (exes that updated themselves)

An exe updates itself with an update pak from GitHub that holds only our own files, never maps. So that such an exe
still gets the maps of a newer mapset, the pak carries `BundledMaps\maps.sources`: the mapset version, and per source
its URLs (primary first, then mirrors), size, sha256, format (`7z`, `zip`, `rar` or `map`) and the maps to take from
it, with the folder and `.map` name inside the download. No map files. `fetch-maps.ps1` writes it from
`manifest.json`; `mod/pack.ps1` packs it with the mod flag, so it is in the update pak too.

At start, after `InstallBundledMaps` and the first map cache scan, `StartMapDownloads` (engine `MapDownloads.cpp`)
compares that mapset with `<user data>\bundled-maps.version`. Only when it is newer does a background thread
(`MapDownloadsCore.cpp`) do the work, so the game never waits:

- It downloads only the sources of maps that `Maps\<Map>\<Map>.map` lacks, with WinINet (the system's proxy
  settings, 30 s time-out, 2 attempts per URL, then the next URL), at most the manifest's size, and checks the sha256.
- It unpacks in memory (zip with the engine's zlib, 7z with the LZMA SDK in `engine/Dependencies/lzma-sdk`; rar with
  Windows' own `System32\tar.exe`, which reads RAR 4 and 5) and takes only the listed maps, and only
  `.map .tga .ini .str .txt .wak` files. Each map is written to `cache\maps\` and then moved into `Maps\` in one step;
  when the map folder exists already, only the files it lacks are added. Nothing is ever overwritten.
- Temporary files live in `<user data>\cache\maps\` and are removed afterwards. It writes nothing else.
- It logs to `bundled-maps.log`. When every map of the mapset is there it writes the new version; otherwise it shows
  nothing in the game and tries again at the next start. Closing the game stops it (`StopMapDownloads`).
- The map screens refresh the map cache when they open, so maps that arrived meanwhile show up there.
- `ZHO_NO_MAP_DOWNLOAD=1` switches it off (tests, offline use). Headless runs never download, except under `ZHO_TEST=1`.
- `InstallBundledMaps` now only installs a mapset that is newer than the installed one, so an older exe does not
  undo a newer, downloaded mapset.

Map art (`Art\...`) does not come along this way: the engine reads art only from the game folder and the pak, not
from the user's profile, so new art needs a new full exe.

## Updating the mapset

When a source publishes a new file, the sha256 in `manifest.json` stops matching and `fetch-maps.ps1` fails. In
that case:

1. Download the new file.
2. Update `size`, `sha256` and `maps` in `manifest.json`.
3. Raise `mapsetVersion`. Existing installs then get the new maps at their next start (maps they already have are
   left alone).
4. Update `CREDITS.md`.

## Known gaps

- The game searches map folders with `*.`, so it skips folder names that contain a dot. `fetch-maps.ps1` turns
  such dots into `_`, in the folder and in the `<Name>.map`/`.tga`/`.txt` named after it, so that
  `Maps\<Name>\<Name>.map` still matches. `test/test-fetch-rename.ps1` tests this. The current mapset has no
  such maps; this protects future packs.
