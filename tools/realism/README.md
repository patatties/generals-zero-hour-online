# Realism mod: generated unit models

A "realism" look for Zero Hour units, made **from scratch by scripts**: the USA **Paladin** is drawn as an
**M1A2 Abrams** in desert sand (version 4: the owner's reference photo, with crew in the hatches), the USA **Crusader** as a **Leopard 2A6**, and the USA
**Aurora** bomber as an **F-35A Lightning II** with open bays and bombs (see "The jet swap" below; the **Stealth
fighter** stays EA's). (The Abrams started on the Crusader;
it moved to the Paladin, the bigger tank, when the Leopard 2 came.) Batch A adds seven USA ground units: the **Humvee** as an
**HMMWV M1151**, the **Ambulance** as an **M997**, the **Tomahawk** launcher as an **M142 HIMARS**, the **Avenger**
as an **M-SHORAD Stryker**, the **Microwave tank** as a **Stryker with a Leonidas HPM**, the **Sentry Drone** as a
small tracked **robotic combat vehicle** and the **Dozer** as an armoured D9-class dozer. Only the look changes. INI files, bones,
weapons and the simulation stay the same, so games stay in sync with players who don't have it.

No model or texture is downloaded or copied. EA's files are only **read** at build time, to take over
the bone table of the model being replaced. Generated `.w3d`, `.dds`, `.big` and `.pak` files never
go into git; `build.ps1` makes them again.

## Real-units (the switch)

The pre-launcher has a checkbox **Real-units** (Launcher.ini `RealUnits`, default off). On, it starts the
game with `ZHO_REALISM=1` and the game mounts `zh-content-realism.pak`; off (`ZHO_REALISM=0`), the game does
not mount it at all and reads exactly the files it read before (engine `Common/ZhoRealUnits.h`, used by
`ZhoPak.cpp` and `BIGFileSystem.cpp`; `zho-files.log` says `Real-units: on/off`). The launcher downloads the
pak from the GitHub release "content" only while the switch is on. A normal install (no pre-launcher) uses
`RealismMod.big` in the game folder only with `-realUnits` on the command line (or `ZHO_REALISM=1`).

Test runs (`-background`) skip the pre-launcher: set `ZHO_REALISM=1` yourself (`stillshots.ps1` and
`showcase.ps1` do).

## Build and release

```powershell
powershell -ExecutionPolicy Bypass -File tools\realism\build.ps1 -Render
powershell -ExecutionPolicy Bypass -File tools\realism\build.ps1 -Units f35 -Out %USERPROFILE%\GeneralsBuild\realism-f35 -Render
```

The release builds it too: `mod\release-full.ps1` runs `build.ps1 -IfChanged` (it only bakes again when a script
in `tools\realism` changed: `realism-source.txt` in the output holds their hash) and `mod\pack.ps1` copies
`zh-content-realism.pak` next to `generals.exe` (`-RealismDir`, `-NoRealism`; a warning when it is missing or
older than the scripts). From there it goes the way of every content pak: next to the exe on W:\ and to the
GitHub release "content" with `-Publish`. `-Units abrams,f35` (the table `$allUnits`, default all) builds some units only (for trying; such a build
is not stamped as the release's).

### Bake cache (only changed units bake again)

Each unit bakes into its own folder `units\<unit>` and leaves `units\<unit>\bake-manifest.json` there.
The next build skips the unit's Blender bake when the manifest's key is the same and every file it lists under
`units\<unit>\Art` is still there with the same SHA-256 (and nothing else is). `bakecache.py` computes the key
(SHA-256) from:

* the unit's script and every module it imports, **transitively** (Python's `ast` over every `import` /
  `from ... import`, also inside functions; resolved in the script's folder, `models\` and `tools\realism`, the
  folders the scripts put on `sys.path`; CRLF counts as LF, and the Cycles thread-count lines
  `sc.render.threads(_mode) = ...` are left out: a bake with 3 or 12 threads is byte-identical). So `style.py`, `rmlib.py`, `w3dwrite.py`, `weather.py`, `overlord.py` for
  the Emperor, and so on are found without a hand list. Data files the sources name with a literal relative path
  (`"x.json"`, `.png`, `.npz`, ...) next to them or in `tools\realism` are hashed too;
* `bigtool.py` (it extracts the originals the bake reads);
* the unit's `$allUnits` entry, without the keys that only the always-run steps after the bake use (`Cameo`,
  `RealName`, `Labels`, `Images`, `Templates`, `KeepImages`, `TemplateNames`, `Renders`, `Sounds`, `Kind`): any
  other key, also a new one, re-bakes the unit when it changes;
* `-Size`, `-Samples` and the Blender command line; Blender's version (and `blender.exe`'s size and date) and
  Python's version;
* EA's files the bake reads: every `W3D.big` / `W3DZH.big` entry the entry's `Extract` names (name, size, SHA-256).

`build.ps1` prints per unit `skip` or `BAKE` and why (`key changed: sources[models/style.py]`, `output missing`,
...); `-PlanOnly` prints only that and stops. `-Force` bakes every unit again (and records new manifests).
The bone check (`bonecheck.py`) and the shadow check (`shadowcheck.py`, where the branch has it) run on **every**
unit, cached or not. Real names, cameos, sounds and the packs run on every build (they take minutes): the units'
`Art` files are copied together into `out\` for them first (a file two units both make: the later unit in the
table wins, with a warning when they differ).

`-Jobs N` (default 2) bakes N units at once: N Blender processes at below-normal priority, each writing only into
its own `units\<unit>` folder (and its own `<unit>.log`); they read the extracted originals in `orig\`, which are
extracted for all units before the first bake starts, and Blender's temporary files are per process. `-Jobs 1` is
the old one-at-a-time bake. Each Blender still takes the thread count `rmlib.py` sets (`sc.render.threads`,
today all logical CPUs minus 4; the build farm's setting may be all cores), so `-Jobs N` runs N times that many
threads: the bakes share the CPU at below-normal priority, and what runs in parallel is mostly the single-threaded
part of a bake (geometry, numpy painting, DDS and W3D writing) next to the other unit's Cycles bake. On this laptop
(8 cores / 16 threads) `-Jobs 2` baked 6 units in 940 s against 1403 s for `-Jobs 1`; more than 2-3 mostly costs
memory (a bake takes 1-3 GB).

A build that stopped part way (a failed check, a reboot) needs nothing special: run it again, the units that
finished are cached. `-Keep -Units a,b` stays for the other case: bake only `a,b` (the cache applies to them too)
but pack **every** unit, the others from their last bake in `units\<unit>` whatever its key (or, for an output
folder from before the cache, what is left in `out\`, which `-Keep` does not wipe); it stops when a unit's models
are missing. Use it to ship one fixed unit without re-baking units whose scripts changed but were not meant to be
rebuilt yet. The shadow check gets `--ini INIZH.big` for `Infantry` entries (it skips models that every object
draws with a non-volume shadow), for cached units as well.

Cache keys and manifests hold no absolute paths: sources are keyed by their path relative to `tools\realism`,
the EA files by archive and entry name, outputs by their path under `units\<unit>`. A build from another worktree
or commit, into the same `-Out`, re-uses every unit whose inputs are the same (the build farm's fixed
`-Out ...\realism-farm` keeps its cache between jobs).

`-IfChanged` (release-full.ps1) stays an outer guard: when the hash of every script in `tools\realism`
(`realism-source.txt`, the same hash `pack.ps1` checks) is unchanged since the last full build, it stops at once
(no cameos, no packs). When it differs, the build runs and the bake cache decides per unit what bakes again.

What the key cannot see: a module imported in a way `ast` cannot follow (`__import__`, `importlib`, `exec`: the
plan prints a warning for such calls), a data file opened through a computed path (`os.path.join(HERE, name)`),
an EA original a script reads from `orig\` without listing it in its `Extract`, and Blender add-ons or Python
packages outside Blender's own (the bake scripts use none). When in doubt, `-Force`.

Needs Blender 4.2 LTS, the OpenSAGE W3D plugin and Python 3.12 under `%USERPROFILE%\GeneralsBuild\tools`,
and a Zero Hour install (found through Steam, or pass `-SteamDir`). Blender bakes with Cycles on the
**CPU** at below-normal priority, so the GPU and the desktop stay free. A unit takes 3 to 10 minutes at `-Size 2048`; all of them 2-4 hours when nothing is cached.

Output goes to `%USERPROFILE%\GeneralsBuild\realism`:

| file | use |
|---|---|
| `out\Art\W3D\*.w3d`, `out\Art\Textures\RM_*.dds` | the loose files (`avpaladin*`, `avleopard*`, `avaurora*`, `avhummer*`, `avambulance*`, `avtomahawk*`, `avavnger*`, `avthundrblt*`, `avsentry*`, `avconstdoz_a*` and the `avconstdoz_d*` debris) |
| `RealismMod.big` | a normal Zero Hour install: put it in the game folder, start with `-realUnits` |
| `zh-content-realism.pak` | the one-file `generals.exe`: `mod\pack.ps1` puts it next to the exe |
| `renders\<unit>_*.png` | turntable renders of the exported files (`-Render`) |
| `realunits\` | names, image INI and cameos: `Data\ZHO\RealUnitNames.txt`, `Data\INI\MappedImages\HandCreated\RM_Cameos.ini`, `Art\Textures\RM_Cameo_*.tga`, `cameo-preview\*.png`, `realunits-report.txt` |
| `sounds\` | weapon sounds (entries with `Sounds`): `Data\Audio\Sounds\rm_*.wav`, `Data\INI\SoundEffects\RM_RealUnitSounds.ini`, `Data\ZHO\RealUnitSounds.txt` |
| `units\<unit>\Art\...` | what the unit's bake made (the packed files), and `units\<unit>\bake-manifest.json`: its cache key, what went into it and the SHA-256 of every file under `Art` |
| `units\<unit>\build-report*.txt`, `units\<unit>\preview*\` | triangle counts, texture PNGs, `bake.npz`, the `.blend` scene: for inspection (before the bake cache these were in `out\`) |
| `<unit>.log` | the unit's Blender log (from its last bake) |

## Real names and cameos

With Real-units on, each realism unit also shows its **real name** (build-button tooltip, selected unit, the general's
promotion button: `OBJECT:Paladin` -> "M1A2 Abrams") and a **new cameo** rendered from the new model (build button,
selection portrait, promotion button). The descriptions stay the original's: the units work the same. Off, nothing of
this is loaded (it all lives in the realism pak).

* **Names**: the pak carries `Data\ZHO\RealUnitNames.txt` (`LABEL = text`, UTF-8). The engine (`GameText.cpp`,
  `applyRealUnitNames`, only when `zhoRealUnits()`) replaces the text of those labels after loading the string table,
  for every language (real names are the same everywhere). Labels keep their hotkey: "&Paladin" becomes
  "M1A2 Abrams (&P)" (or the `&` goes before the same letter if the new name has it; the appended letter is always a
  capital: "Aven&ger" gives "(&G)"). `game.log`:
  `real units: N names ...`.
* **Cameos**: the pak carries `Data\INI\MappedImages\HandCreated\RM_Cameos.ini`, which defines EA's images again
  (`SAPaladin`, `SAPaladin_L`, ...) on `Art\Textures\RM_Cameo_<name>.tga`. The game loads it after EA's
  `TextureSize_512` files and a mapped image read twice takes the last values, so no engine change is needed. Each
  texture is 512 x 256 (portrait 240 x 192 at 0,0, button 120 x 96 at 256,0) but declared as 256 x 128, so the
  coordinates and sizes are the originals' (120 x 96, 60 x 48) at twice the detail.
* **Sync**: only display data changes. Strings and mapped images are not in the INI CRC (`GameEngine.cpp`: the CRC
  covers Object, Weapon, Science, ... INI text, read before any label is translated; MappedImages and CommandButtons
  are loaded without it), and no Object/CommandButton/Science INI is touched.
* **Which labels and images**: `realunits.py` reads Object, CommandButton and Science INI from `INIZH.big`: the unit's
  templates are the objects drawing with its models (here also the Laser, Superweapon, Boss and Air Force generals'
  versions; the Laser general's own Crusader uses `AVLaserTnk` and is left alone), their DisplayName, SelectPortrait
  and ButtonImage, the TextLabel and ButtonImage of every button that builds them, and the science a promotion button
  buys. Objects with `KindOf IGNORED_IN_GUI` are left out: their name and images never show (the Avenger's separate
  laser turret object draws with `AVAvnger_G` but carries EA's copy-pasted speaker-tower images). A label or image that
  another object also uses stops the build with an error. The USA Dozer has no entry: its label `OBJECT:Dozer` and its
  cameo are shared with the China and GLA dozers.
* **Adding a unit** is one entry in `build.ps1`'s `$allUnits` (with its model script): `RealName = 'HMMWV'` and
  `Cameo = @{ Name = 'Hmmwv'; Kind = 'ground'; Yaw = 24; ... }` (in match mode, the default, the keys describe EA's
  picture: see "Cameos must look like EA's" below). Camera keys (cameo.py): `Kind` ground|air, `Yaw`
  (0 = its front, 90 = its left side), `Pitch`, `Lens`, `Fit` (height|width: what `Fill` measures; height by default on the ground), `Fill` (the unit's height or width over the frame's, > 1 crops, e.g. a long
  gun), `ButtonFill`, `X`/`Y` (where the unit's middle goes), `Bank`/`Climb` (aircraft), `Sun`, `SunHeight`, `Team`,
  `Hide` (mesh names not drawn, e.g. the HMMWV's upgrade turret: `'TURRETUP01,HOUSECOLOR03'`; as in the game, the
  meshes on the hidden mesh's bone's descendant bones go too; muzzle flashes, afterburners and headlight beams are
  never drawn), `Extra` (more models drawn at the same origin, e.g. `@('nvloutpost_b')`). Match the side EA's cameo shows: `Yaw = 42` puts the front to
  the left (Crusader, Humvee, Ambulance, Avenger, Microwave tank), `-42` to the right (Paladin, Tomahawk, Sentry Drone).
  Optional `Templates` (more templates) and `Labels` (`@{ 'OBJECT:X' = 'text' }`, `$null` keeps one), `TemplateNames =
  $true` (the unit's templates show `RealName` themselves, for a shared `OBJECT:` label: `RealUnitTemplateNames.txt`). Entry keys
  added with the aircraft: `Images = @('SACRaptor')` (images this unit may take over although other buttons show them
  too: they show this unit), `KeepImages = $true` (rename only, the pictures stay EA's), `Kind = 'air'` (the renders
  get `render.py --ground auto`: the ground plane goes just under each group's lowest point, so the bellies show).
  `Invoke-Blender` also fails when the Blender log holds a Python `Traceback` (Blender itself exits 0 then). A model other
  than the first that has its own image (the Superweapon Aurora's `AVAuroraSW`) gets its own texture
  (`RM_Cameo_F35SW`).
* **In-game check**: `cameoshots.ps1 -Pak <pak> -Out <dir> -Exe <generals.exe> [-Building AmericaAirfield] [-Player FactionChina]
  [-Hover 494,638] [-RealUnits 0]` plays a background skirmish where the local player is a USA side that sits still
  (engine test switch `ZHO_AUTOSKIRMISH_PLAYER`, `-background` only), the stress spawn puts the building in front of
  each command centre, and the scene hook selects the local one (`WM_APP + 0x5A1`, cmd 6). At 1280 x 720 the first
  build button is at 494,638, the next ones 54 pixels further right.
* **Trying cameos without baking again**: `build.ps1 -Out <dir> -CameosOnly` takes the models already in
  `<dir>\out` and redoes names, cameos and packs (about 2 minutes); look at `realunits\cameo-preview`. `-Cameos RM_Cameo_X[,..]` renders only those textures
  (the others keep their last render), `-CameoFit` fits the keys (step 2 below) and stops, `-CameoKeys` only draws
  the entries' keys over EA's portrait (`_keys.png`) and saves the original's points for quick checks.

### Cameos must look like EA's (the rule)

The owner's rule for every realism unit with a new cameo (all of them, including those already merged): **the
build-button picture and the selection portrait look the same as EA's original cameo of that unit, the only
difference being that the vehicle shown is the new unit.** Same painted background, camera angle, crop, the unit's
size and place in the frame, light direction, colour grading and button bevel; the same number of units (the A-10
formation, the second Comanche, the MiG flight, the Inferno's battery). No new backdrops, no "nicer" angles.

`cameo.py` does this by default ("match" mode), with EA's own picture as the starting point:

1. **EA's picture**: `realunits.py` finds the images a texture replaces (the unit's `SelectPortrait` and
   `ButtonImage`), and their texture and coordinates in EA's MappedImage INI; `build.ps1` extracts EA's UI textures
   (`EnglishZH.big`, `*UserInterface512*`) and the original W3D files into `<Out>\orig`, and `cameo.py` reads EA's
   unit textures straight from `TexturesZH.big` / `ZH_Generals\Textures.big`. All at build time from the player's
   own install; nothing of EA's is committed.
2. **Where the old unit is**: EA's original model is posed with the entry's Cameo keys. In match mode the keys
   describe **EA's picture**: `Yaw`/`Pitch` (`Bank`/`Climb` for aircraft) = how EA's picture sees the unit, `X`/`Y` =
   the centre of the original unit's box in EA's portrait (frame fractions from the centre, +y up), `Fill` = its size
   (`Fit`: `area` = root of width x height by default, or `height` / `width`). Its silhouette is where the old unit was.
3. **The new unit in its place**: the new model with the same angle, framed so that its box has the same centre and
   size: same place, same scale in the frame. Rendered on transparent film (a shadow catcher under ground units),
   lit by a strong key light (`Sun`, `SunHeight`: put it where EA's light comes from), its brightness, contrast and
   brightness and contrast pulled towards EA's unit (`Grade`, default 0.5) with its highlights no whiter than EA's;
   its own hues and paint (camouflage, team colour) stay, saturation is only ever raised. Sharpened like EA's paintings. Rendered at 480 x 384
   (4x the game's 120 x 96 portrait) and averaged down to the texture's 240 x 192 (button: 8x, to 120 x 96).
   If the new model faces another way than EA's (the Pion's gun fires over the rear), `Turn = 180` turns the new
   unit alone, so it faces where EA's unit faces. Check the facing in every picture: a mirrored or opposite unit is
   the most common miss.
   `FitSolid = $true` frames both units by their solid meshes only: alpha-blended ones (rotor blur discs, EA's and
   ours, found by their W3D shader) are left out of the boxes, so a translucent disc does not shrink the unit (the
   keys then describe EA's model without its blur props). Meshes whose texture name contains "blur" render alpha
   blended (cameo.py, render.py), as in the game.
4. **The old unit out**: its silhouette (grown by `Pad` pixels, default 6 at 240 x 192) is cut out of EA's picture
   and rebuilt by `camfill.py`: a smooth membrane through the hole's edge for the low frequencies (a sky or haze
   comes back as a clean gradient), detail from exemplar inpainting (Criminisi: patches of the picture nearby, never
   from the old unit's rim) and film grain as strong as the picture around it; `Erase = 'x0,y0,x1,y1;...'` cuts out more (rectangles in the portrait's frame
   fractions) where the painting differs from EA's in-game model (a raised gun, a laser emitter). Then the new unit
   goes on top.
   `Sky = y` (frame height, +y up): above it the hole is a plain sky, rebuilt from a smooth fit of the sky around
   it (the Abrams' laser, the Pion's barrel). `Texture = 0` fills with grain only, where the patches nearby are a
   pattern that must not repeat (the UGV's fence).
5. **The button**: EA's button is the same painting, zoomed and cropped differently: cameo.py finds that crop by image
   registration (`cameo: ... button view x,y,s (found, score ...)`; `ButtonView = 'x,y,s'` overrides it) and draws
   the same units into EA's button; EA's 2-pixel bevel stays.
6. **More units in EA's picture**: `Copies = @(@{ X = ..; Y = ..; Fill = ..; Yaw = ..; ... }, ...)` (missing keys
   are the unit's), drawn behind the main one.
7. **A second model with its own EA picture** (the King Raptor's `SAKingRap` for `avraptorag`, the Combat Chinook,
   the Assault Troop Crawler, the Superweapon Aurora): `Views = @{ avraptorag = @{ Yaw = ..; ... } }`.

`Match = $false` gives the old look (v1: a generated desert backdrop, the unit framed by `X`/`Y`/`Fill`/`ButtonFill`).
Without EA's picture or the original model (no Zero Hour install) cameo.py falls back to it too.
The Battlemaster (T-62A) and the China dozer (forklift) cameos are redone by their own branches with this tool.
EA's picture ends up in the built pak (it is the cameo's background), as EA's own textures do in every mod.

**How a new unit gets a cameo that matches its original** (T-62A, forklift dozer, ...):

1. In the unit's `$allUnits` entry give `Cameo = @{ Name = 'T62A'; Kind = 'ground'; Yaw = 40; Pitch = 15 }`: a
   rough guess of EA's angle (`Yaw = 42` front to the left, `-42` to the right; `Pitch` the camera's height), no
   `X`/`Y`/`Fill`.
2. Fit: `build.ps1 -Out <dir> -Units <unit> -CameosOnly -CameoFit` (models already built in `<dir>`). It fits the
   original model to EA's portrait (outline on the picture's edges, inside unlike the ring around it, EA's texture
   colours where the picture's are; several starts around the guess), prints
   `cameo-fit: RM_Cameo_X score ..: Yaw = ..; Pitch = ..; X = ..; Y = ..; Fill = ..` and writes
   `realunits\cameo-preview\RM_Cameo_X_fit.png` (EA's portrait x4, the original model's outline as fitted, green) and
   `_keys.png` (as the entry's keys put it, red). Look at it; if the outline is off, change the guess and fit again
   (or adjust the numbers by hand: they are only where the old unit is).
3. Put the keys into the entry (a build without `X`/`Y`/`Fill` also fits on its own, but fixed keys keep the
   result stable), add `Copies` for more units in EA's picture and `Erase` for leftovers of the old unit.
4. `build.ps1 -Out <dir> -Units <unit> -CameosOnly` and compare `realunits\cameo-preview\RM_Cameo_X_portrait2x.png`
   / `_button2x.png` with `_ea_portrait.png` / `_ea_button.png`. Then the in-game build panel (`cameoshots.ps1`).

## Real sounds (the A-10's gun)

With Real-units on, an A-10C salvo sounds as it does near the target of a real strafe: first the 30 mm rounds landing
(a dense crackle of bursts), and a moment later, because the rounds fly faster than sound, the gun itself: a loud, deep
tearing "BRRRRT" of 65-70 rounds a second, rolling back from the landscape after it stops. Off, it plays EA's gun sound
as before.

* **The sound** is made by `sounds.py` from scratch (numpy: sine waves and seeded noise, no recording; the same
  output on every run), one salvo per wav. The impacts (1.0-1.5 s): per round a sharp crack, a low thump and a spray
  of dirt, at the firing rate but scattered in time, a low rumble that builds, a short diffuse room, about 6 dB
  softer than the gun. Then a gap (0.35-0.75 s) and the gun, as long as the salvo: per round a crack, a mid "slap" and
  a low thump, 14-15 ms apart so they fuse into a buzz whose pitch is the firing rate (the barrels spin up over
  0.15 s); a noise layer opened by every round for the tearing grain; soft saturation; a low-pass for a few hundred
  metres of air; a low shelf so the buzz lives in its harmonics (small speakers); then the report (echoes 0.3-1.2 s
  late and a 2 s rolling tail, dull). Three variants (`rm_a10gau8_a/b/c`: salvo 1.2 s at 69/s, gun 0.5 s after the
  impacts; 1.5 s at 66/s, 0.35 s; 1.0 s at 70/s, 0.75 s; 5.2-5.8 s in all), 44100 Hz mono 16-bit PCM like EA's gun
  sound `vspewe1a-c` (mono: the game places it in 3D). Level: the gun part's RMS 0.25 (EA's samples 0.18-0.2, of
  which the game stacks up to three), peaks under -0.5 dBFS, event `Volume = 80` as EA's. The first version's casing
  pings were dropped (Peter, after a real strafe video: impacts first, then the BRRRT).
* **Impacts at the impact point?** The impacts are baked into the same wav, played at the A-10. Playing them where
  the rounds land would need a second, per-impact sound hook in the weapon code; the jet fires from at most 450
  units, so at RTS distance the difference is small, and the bake keeps the engine change to the one remap.
* **Which sound the gun had**: `Weapon A10ThunderboltVulcan` (used only by `AmericaJetA10Thunderbolt` and its
  `AirF_`, `Lazr_`, `SupW_` copies) has `FireSound = SpectreGunshipGattlingWeapon`, which the AC-130's
  `SpectreGattlingGun` plays too. So replacing EA's wav files (`vspewe1a-c`) would change the AC-130 as well, and the
  INI can't change (Weapon.ini is in the INI CRC). The missiles (`A10ThunderboltMissileWeapon`) have no fire sound and
  stay as they are.
* **How it is hooked up**: the pak carries a new event `RM_A10Gau8` (`Data\INI\SoundEffects\RM_RealUnitSounds.ini`;
  the audio INI is loaded without the INI CRC, and `Data\INI\SoundEffects\*.ini` after EA's), the wavs
  (`Data\Audio\Sounds\rm_a10gau8_*.wav`) and `Data\ZHO\RealUnitSounds.txt` with the line
  `A10ThunderboltVulcan = RM_A10Gau8`. The engine (`WeaponStore::applyRealUnitSounds`, Weapon.cpp, only when
  `zhoRealUnits()`) sets that weapon template's fire sound to the event in `postProcessLoad`, after the INI CRC is
  taken. `game.log`: `real units: 1 weapon fire sounds ...`.
* **Why it stays in sync**: `FiringTracker::shotFired` hands a fire sound without `FireSoundLoopTime` to the audio
  system and forgets it (nothing in the logic waits on it or reads it back; the audio picks its variant with the
  audio random, not the logic's). Weapons with a `FireSoundLoopTime` (looping fire sounds, whose timing the logic
  follows) are refused. Sync check: an all-AI game with A-10s (stress spawn) recorded with Real-units on and off and
  each replay played back with it on and off: no mismatch.
* **One salvo per strafe**: the game asks for the fire sound at every shot (the A-10 fires every 2 logic frames for 3-4
  s of a strafe). The event has `Limit = 1` without `interrupt`: the first shot plays a whole salvo, the shots during it
  are dropped (also from a second A-10 at the same time), and the next salvo starts with the first shot after it ended.
  Not a `ZHO_*` name on purpose: those get a distance delay (`AudioEventRTS::zhoDistanceDelayMsec`), and a delayed
  request counts against its own limit when it is due, so a `Limit = 1` event would never play.
* **Adding a sound**: an entry in `sounds.py`'s `SOUNDS` (weapon, event, variants, INI text, generator) and
  `Sounds = @('<name>')` in the unit's `build.ps1` entry. Listen to `sounds.py <dir> <name> --demo <dir>`.

## Files

| file | what it does |
|---|---|
| `models\abrams.py` | the Abrams: geometry, UVs, bakes, the five W3D files of the Paladin |
| `models\leopard2.py` | the Leopard 2A6: geometry, UVs, bakes, the five W3D files of the Crusader |
| `models\leopard2_paint.py` | the Leopard's textures (abrams_paint's canvas and helpers): German three-tone camouflage, crosses, damage |
| `models\abrams_paint.py` | the first Abrams' textures (style 1; its canvas, drawing helpers and track texture are shared by the other units) |
| `models\abrams_sand_paint.py` | the Abrams' textures (version 4, style 2): clean light desert sand (`us_sand`), the L4 and corner-bracket stencils, crew and stowage colours, damage |
| `models\f16.py` | the F-16 (not built: see "The jet swap"): geometry, UVs, bakes, fitted to the Stealth fighter's bones |
| `models\f16_paint.py` | the F-16's textures (`style.py`, style 2): two-tone grey, decals, stores, damage |
| `scale.md` | the realism scale curve (S per real size, compressed for big vehicles) and every unit's S, real and game size |
| `models\weather.py` | the weathering pass every unit gets on top of its paint (the standard: see "Weathering"): AO depth, near-black seams with a lit lip, grime, mottle, streaks traced down the surfaces, dust, edge highlights, chips, EA-style damage |
| `texmeasure.py` | measures a texture's painted look (EA's through their W3D UVs, ours from the saved bakes): the numbers of the weathering standard |
| `models\style.py` | the shared Generals-style paint ("style 2", numpy) of the batch A units: the originals' value blocks (light tops, dark olive sides), black outlines, decals (star-in-shield emblem, stencils, chevrons, hazard stripes, tactical signs), team colour in big solid `HOUSECOLOR*` areas, damage; built on `abrams_paint`'s canvas |
| `models\china_style.py` | the China look on top of style 2 (EA's China skins, measured in `china-style.md`): scheme `pla_ea` (green olive), panel shading, dark green smudges and runs, a stronger lit bevel, cream road-wheel rims (`wheels()`), the plain red star (`star()`); `compose(c, variant, blotch=0)` replaces `style.compose` in a China unit's paint module |
| `models\hmmwv.py`, `hmmwv_paint.py` | HMMWV M1151 on the Humvee (`avhummer*`) |
| `models\m997.py`, `m997_paint.py` | M997 ambulance on the Ambulance (`avambulance*`) |
| `models\himars.py`, `himars_paint.py` | M142 HIMARS on the Tomahawk (`avtomahawk*`; the missile `avtomahawk_m` stays) |
| `models\mshorad.py`, `mshorad_paint.py` | M-SHORAD Stryker on the Avenger (`avavnger*`, the turret object `avavnger_g*`) |
| `models\leonidas.py`, `leonidas_paint.py` | Stryker with a Leonidas HPM on the Microwave tank (`avthundrblt*`) |
| `models\ugv.py`, `ugv_paint.py` | tracked robotic combat vehicle on the Sentry Drone (`avsentry*`) |
| `models\dozer.py`, `dozer_paint.py` | armoured D9-class dozer on the USA Dozer (`avconstdoz_a*`, debris `avconstdoz_d1-d5`) |
| `rmlib.py` | Blender helpers: primitives (loft, prism, tube, ...), atlas unwrap, CPU bake (AO, edge and height masks), export |
| `w3dwrite.py` | W3D writer: hierarchy, meshes, HLOD; copies the original bone table exactly |
| `w3d.py` | W3D reader (`python w3d.py file.w3d` prints bones and meshes) |
| `dds.py` | DXT1 encoder with a full mip chain (numpy) |
| `bigtool.py` | BIG archive list, extract and pack |
| `bonecheck.py` | compares bones of original and new files (name, parent, position, rotation; tolerance 0.001) |
| `shadowfix.py` | makes every shadow-casting mesh clean for the engine's stencil shadow volumes (run by `w3dwrite.py`; see Shadows) |
| `shadowcheck.py` | repeats the engine's shadow-volume code on a W3D file and reports meshes that would streak or lose shadow pieces (`build.ps1` step 3b; `python shadowcheck.py <file or dir>`) |
| `render.py` | imports a W3D with the OpenSAGE plugin and renders turntable angles |
| `showcase.ps1` | in-game comparison shots: plays a replay with and without the pak, in the background |
| `stillshots.ps1` | in-game shots of a unit standing still from 5 sides, at RTS distance and zoomed in, with and without the pak |
| `realunits.py` | names and images of a unit: finds its object templates, labels and cameo images in EA's INI, writes the name file, the MappedImage INI and the cameo jobs (with the EA images each texture replaces and where they are in EA's UI textures) |
| `camfill.py` | rebuilds the part of EA's cameo picture the old unit covered (membrane + exemplar inpainting + grain; numpy only) |
| `cameo.py` | renders the cameos (build button and selection portrait) in Blender: the new unit in EA's own cameo picture, at the original's angle, place and size (match mode; `--fit` fits the keys), or the v1 desert look (`Match = $false`) |
| `realunits.py` | names and images of a unit: finds its object templates, labels and cameo images in EA's INI, writes the name file, the MappedImage INI and the cameo jobs |
| `cameo.py` | renders the cameos (build button and selection portrait) from the new W3D files in Blender |
| `sounds.py` | synthesizes the Real-units weapon sounds (numpy, from scratch: the A-10's GAU-8 salvo, impacts then gun) and writes their AudioEvent INI and `Data\ZHO\RealUnitSounds.txt` |
| `cameoshots.ps1` | in-game shots of a USA build panel (War Factory, Airfield) with the cameos, and posted mouse moves for the name tooltip |
| `overview.py` | one grid of the still shots: rows = view, columns = original / new at RTS distance and zoomed (needs Pillow) |

## What the Crusader is made of (findings; the Leopard 2 and, before it, the Abrams)

* Model `AVLeopard` (`W3DTankDraw`) for `AmericaTankCrusader`, `SupW_` and `CINE_`. The Laser general's
  Crusader uses `AVLaserTnk` and is not touched.
* `AVLeopard_D`: REALLYDAMAGED and RUBBLE. `_D1`: the hulk (`DeadCrusaderHulk`). `_D2`: the turret that
  flies off (`OCL_CrusaderTurret`). `_D3`: the barrel debris.
* 21 bones: `CHASSIS`, `TREADFX01-04`, `SMOKE01-05`, `TURRET`, `BARREL01`, `TURRETFX01` (muzzle flash),
  `TURRETMS01` (shot origin), `HOUSECOLOR02-05`, `TREADSL01`/`TREADSR01`. The INI uses `Turret`, `Barrel`
  (recoil), `TurretFX` and `TurretMS`. `_D` has different bone positions; D1 has 6 bones, D2 and D3 have 2.
* The original has only 245 triangles. The model is about 29 x 17 game units with the muzzle at x = 28.9.
* **Team colour**: the engine recolours the vertex-material diffuse of every mesh named `HOUSECOLOR*`
  (textures named `ZHC*` would also be recoloured). The generated tanks keep that rule: skirt boards, turret
  markings, the bustle tarp and bedrolls and a band on the gun are `HOUSECOLOR*` meshes.
* **The Leopard 2A6 on it** (`leopard2.py`): S = 4.15 game units per metre puts the L/55's muzzle exactly on
  `TURRETMS01` at the gun's real length (muzzle 6.85 m ahead of the turret ring), so the iconic long gun is not
  stretched; the hull is 32 units (Abrams on the Paladin 38). Wedge armour on the turret front, EMES 15 and PERI R17,
  two banks of smoke dischargers, bustle bins and rear box, 7 road wheels, heavy front skirts and scalloped rear
  panels. Paint: Bronzegruen / Lederbraun / Teerschwarz blotches from 3D noise in model space (so they run across
  parts), through the Abrams' light and tone curve; a generic Bundeswehr cross and an armour tactical sign, no
  unit insignia. Team colour as the Abrams had it: skirt boards `HOUSECOLOR02`, turret boards `03`, tarp `04`,
  gun band `05` (no camouflage on them). `_D` drops skirt panels 12 and 23 (the boards stay on panels that are
  kept), the hulk 11, 12, 20, 22, 23.
* **Triangles** (Leopard): `avleopard` 6452, `avleopard_d` 6296, `avleopard_d1` 4328, `avleopard_d2` 1116,
  `avleopard_d3` 500.
* **Treads**: meshes named `TREADS*` with a `LINEAR_OFFSET` texture mapper (vertex-material attribute
  `0x40000`, args `UPerSec=...`) have their U scrolled by `W3DTankDraw`. The new tracks use 0.262 U per
  game unit, the original's ratio, so they don't slide against the ground.

## What the Paladin is made of (findings, Abrams)

* Model `AVPaladin` (`W3DTankDraw`) for `AmericaTankPaladin`, `Lazr_`, `SupW_` and `Boss_` (the Laser general's
  hides `TurretFX01`). `AVPaladin_D`: REALLYDAMAGED and RUBBLE; `_D1`: the hulk (`DeadPaladinHulk`); `_D2` (turret)
  and `_D3` (barrel) are debris of `OCL_PaladinTankDeathEffect`. Only in Generals' `W3D.big`.
* 30 bones: `CHASSIS`, `SMOKE01-05`, `TREADFX01-04`, `TURRET01` (the INI's `Turret01`), `BARREL01` (pitched 5
  degrees), `TURRETMS01`, `TURRETFX01`, `HOUSECOLOR01` (turret), `02` (barrel), `03` (chassis), `LASER`,
  `FIREPOINT01-07`, `HEADLIGHT01/02`, `TREADSL01/R01`. `LASER` is where the point-defence laser's beam starts
  (`Weapon PaladinPointDefenseLaser`, `LaserBoneName = LASER`; the INI makes it public with `ExtraPublicBone`):
  on the rear of the turret, about 7 units over the turret bone. `_D` is the same skeleton 1.09 units further back
  (every bone; the Abrams' `_D` is moved back as much). `_D1` has 19 bones (no turret). **`_D2` and `_D3` have no
  bones at all**: one plain mesh each (`w3dwrite.write` with no pivots writes that), placed by the OCL offsets
  (-3.599, -0.056, 9.982) and (14.031, 0.039, 10.322), which are their model origins here.
* The original: 253 triangles, 31.7 x 20.9 game units, muzzle at x = 31.8, z = 10.9 (the Crusader's 28.9, 9.7).
* **The Abrams on it**: S = 4.8 game units per metre (4.4 on the Crusader), so the M256 reaches the muzzle bone
  about 0.3 m too long; the hull is 38 units long. The turret ring is put at the height where the gun axis meets the
  muzzle bone (1.74 m); the turret bone is higher, which does not matter for a turret that only turns.
* **Version 4** (owner, 9 Dec: "precies zo" as his reference photo of a desert M1A2, but still Generals): clean light
  desert sand all over (`abrams_sand_paint.py`, style 2, scheme `us_sand`: cream tops, warm tan sides; since the
  weathering standard with `weather.py`: desert earth low down, grime and streaks, near-black seams with lit lips);
  dark only on the tracks, the road wheels' rubber, the front mud flaps, the muzzle, the guns and the vision blocks.
  Straight side skirts with vertical panel seams and a bold dark **L4** on their rear half; a wide flat turret whose
  front is a sharp wedge (the cheeks run back from the mantlet at about 45 degrees and lean back 0.3 m, flat roof);
  a bold dark **corner-bracket square** on each turret side (the owner's favourite: it stays dark); 6-tube smoke
  grenade launchers at the turret's front corners; a bustle rack crammed with khaki and green packs under a big olive
  tarp roll, bags on the turret sides; CITV, the commander's cupola with a .50 M2 and the loader's M240 on its pintle;
  two **crew figures** (olive uniforms, CVC helmets) up in the hatches on the guns: face groups of the turret mesh
  (no new bones, far behind the gun, so the barrel's elevation never meets them), left out of the turret debris.
  The SEPv3's CROWS and the Trophy panels and side launchers of version 3 are gone (the photo has none).
* **Trophy**: one small launcher in sand on a braced mast at the fixed `LASER` bone (its own mesh `LASER` on that
  bone, as the original's laser emitter), so the point-defence beam leaves from a launcher.
* **Team colour** (`abrams.py --hc band`, the default): `HOUSECOLOR01` (turret bone) = a band along the top of each
  turret side over the brackets, the marker panel wrapped round the middle of the tarp roll and two straps;
  `HOUSECOLOR02` (barrel bone) = the three bands near the muzzle. The L4 and the brackets stay dark as on the photo.
  `--hc brackets` (comparison only) makes the brackets and the L4 team-coloured boards (`HOUSECOLOR03` on the chassis
  for the L4) and the gun bands dark: at RTS distance it reads less (thin lines), and red brackets look like a target
  marker, so the band version is the build's.
* **Triangles**: `avpaladin` 6760, `avpaladin_d` 6636, `avpaladin_d1` 3672, `avpaladin_d2` 1916, `avpaladin_d3` 484.
* **In-game shots**: `stillshots.ps1 -StressUnits AmericaTankPaladin -Unit AmericaTankPaladin -Label abrams`.

## Texture style (what the original USA vehicles do)

Zero Hour's USA vehicles (`avleopard`, `avpaladin`, `avtomahawk`, `avhummer`) are 256 x 256 hand-painted textures
for the whole unit (about 9 texels per game unit; the HD pack doubles that). They bake almost all of the lighting
into the paint: luminance quartiles about 0.37 / 0.65 / 0.88, ivory highlights (0.97, 0.955, 0.90), khaki middle
tones (0.68, 0.65, 0.54), dark olive-brown shadows (0.235, 0.21, 0.145), so a desaturated khaki (r:g:b about
1 : 0.96 : 0.83) that stands apart from the orange desert ground. Each panel fades from a light top edge into olive
shadow; panels have black outlines, a light bevel on the lit edge, rows of rivets, black grille slots, and big
brown grime blotches and runs. The damaged textures are the same paint with soot blotches ringed in rust.

`abrams_paint.py` does the same from our own bakes (about 70 texels per metre, 16 per game unit, at 2048):
a sun bake on bevelled normals with cast shadows, AO and short-range AO; a height gradient; painted detail drawn
in model space (panel seams with a lit edge, bolts with a highlight and a shadow, plate grids, blow-off panels,
hatch rims, straps, wheel bolt circles, grille slats, bumper codes, the coalition inverted V); grime runs and
patches from 3D value noise; dust towards the ground; chipped edges; a tone curve onto the originals' value
range and a gradient map through their three tones. `python models\abrams_paint.py <out>\units\abrams\preview\bake.npz <dir>`
paints from saved bakes, for tuning without baking again.

## Weathering (the standard for every realism model)

The owner, after the Abrams v4 and the Leopard 2: the models are good, "but Generals' own models have more depth,
weathering". `models\weather.py` is that pass, shared by every unit: it goes on top of a unit's paint (style 1 or
style 2), in the originals' painted style (soft painted shapes, not photo noise), and it is the standard from now on.

**What EA's textures do.** Measured on the body paint of `avpaladin`, `avleopard` (Crusader), `avtomahawk`,
`avhummer` and `uvscorpion`, mapped through their W3D UVs and world face normals (game units for the radii;
the measuring script reads the `.big` files at run time, nothing of EA's is kept):

| measure (body paint you can see; ours at 2048, Abrams / Leopard 2) | EA (5 units) | before | with `weather.py` (v2) |
|---|---|---|---|
| value of the tops / of the sides (medians) | 0.70-0.90 / 0.41-0.53 | 0.89 / 0.49, 0.43 / 0.33 | 0.87 / 0.30, 0.35 / 0.25 |
| recesses: 2 % / 5 % of texels vs. the mean around them (r = 2 units) | 0.04-0.07 / 0.07-0.20 | 0.20/0.26, 0.25/0.35 | 0.11/0.14, 0.17/0.24 |
| highlights: 95 % / 98 % vs. the mean around them | 1.75-1.86 / 2.06-2.18 | 1.41/1.67, 1.35/1.53 | 1.61/1.98, 1.52/1.81 |
| mottle: median band-pass amplitude (0.4-2.5 units) | 0.070-0.078 | 0.021, 0.021 | 0.077, 0.029 |
| colour variation (hue spread) | 0.19-0.38 | 0.031, 0.19 (camo) | 0.078, 0.18 |
| damaged: value, saturation vs. intact | 0.72-0.86 x, 0.84-1.2 x | 0.69 x, 0.69 x (grey); 0.67 x, 1.2 x | 0.77 x, 0.98 x; 0.78 x, 0.96 x |
| hulk: value, saturation vs. intact | 0.52 x, 0.74 x | 0.50 x, 0.52 x; 0.44 x, 1.2 x | 0.55 x, 0.87 x; 0.53 x, 0.86 x |

v1 (the first pass) brought the mottle, the colour and the damage to EA's; its recess / highlight ratios barely
moved and in game the units still read flatter than the originals. v2 adds what makes most of that difference, the
painted light (the top / side value split, sides falling off towards the ground) and outlines 2-4 texels wide; the
ratios are now about halfway (recesses) and close (highlights). The rest is texel density: EA paints at a few times
lower density, so a painted seam is a bigger share of a panel. The sides sit a little darker than EA's median (with
the game's own sun on top they read about like the Paladin's); `light` < 1 lifts them.

In words: every gap, seam and recess is painted nearly black (the darkest texels are 1/20 of their surroundings);
next to it a light lip (the lit bevel) and panels that darken towards their seams, so each panel reads as a raised
plate; edges facing up catch a light line; inside the panels soft brown-olive grime clouds; the tops are not one
colour; dirt collects low down and in corners. The damaged textures keep the paint's colour (they are not grey):
black soot blotches with a thin light (blistered) rim and a rust band, on paint that is only a little darker.

**What `weather.py` does** (`weather.apply(c, col, variant, W)`, after the paint, extras and decals, before the
outlines; `weather.damage(c, col, variant, W)` for `damaged` / `hc_damaged` / `hulk`). It reads only the unit's canvas:
the Blender bakes of the real geometry (`rmlib.bake`: AO over 1.2 m and over 0.22 m, the sun light with cast shadows,
the convex-edge mask, object-space noises, position and normal per texel) and the drawn lines (`c.dark`, `c.lite`).

| layer | knob | what |
|---|---|---|
| colour | `vary`, `fade` | a tone per part / face group / face orientation, a slow warm-cool drift, sun-faded (lighter, greyer) tops |
| mottle | `mottle` | soft dirt clouds (0.2-1 m, from 3D noise): darker and browner, a few cleaner patches |
| painted light | `light` | EA's value structure baked into the paint: tops lit, sides darker and falling off towards the ground (lighter in their upper part), faces turned down and the underside dark; the sides follow the sun bake a little |
| depth | `depth` | the AO bakes, mostly the short range (corners, gaps, under lips), as a warm olive-brown shadow (`ao_rgb`) |
| lines | `lines` | the drawn seams / bolts / slots near black, a grime halo along them, panels darkening towards their seams (~18 cm), the lit lip beside each line (embossed) |
| grime | `grime` | grime in concave corners (short AO low, not on convex edges) |
| streaks | `streaks`, `streak_len` | oil / soot (and here and there rust) running down from bolts, seams, grilles and the lips of top faces: traced down the real surfaces in a 3 cm voxel grid (`down_trace`), so a streak starts under what it comes from, follows sloped faces and stops where the surface ends |
| dust | `dust`, `dust_height`, `dust_rgb` | dust and dried earth low on the hull, skirts and running gear with a ragged top line; settled dust in the corners of top faces |
| keep | `keep` | the tops back to their median value before the pass (one gain for the whole unit, so the painted light's top / side split stays): weathering adds contrast, it does not darken the unit's lit faces |
| outline | `outline` | dark outline lines 2-4 texels wide (at 2048) along every face-group / part border and the drawn seams, so edges and panel breaks read at RTS distance, as in the originals |
| edges | `edges` | a light bevel on convex edges facing up / the light (`edge_rgb`) |
| chips | `chips` | dark primer chips in small clusters on some edges |
| damage | `soot_rgb`, `blister_rgb`, `burn_rust_rgb` | soot blotches from the unit's hits (`geo["hits"]`) and 3D noise (damaged 24 %, hulk 45 % of the surface), light rim, rust band; the paint keeps its colour (damaged 0.86 x value, 12 % less saturated; hulk 0.66 x, 30 %) |

Team colour stays clean: the `hc` / `hc_damaged` textures get `Weather.hc` (35 %) of every layer, so the
`HOUSECOLOR*` areas keep their depth but read as solid team colour. Decals (unit numbers, the Abrams' L4 and corner
brackets, crosses) are painted before the pass, so they get the same dirt and stay as bold.

**Using it in a unit** (the Abrams and the Leopard 2 do this; nothing else changes):

```python
import weather
WEATHER = weather.Weather(dust_rgb=(0.58, 0.48, 0.34))       # the standard, with the unit's own dirt colour
# style 2 (style.py): pass it to compose; it then replaces style's light DUST / CHIPS and style.damage
return style.compose(c, variant, layers=[(SCHEME, None)], weather=WEATHER)
# own compose (style 1): after paint, extras and markings, before the outlines and the damage
col = weather.apply(c, col, variant, WEATHER)
if variant in ("damaged", "hulk", "hc_damaged"):
    col = weather.damage(c, col, variant, WEATHER)
```

`style.compose(..., weather=None)` (the default) paints exactly as before, so units that don't pass it are unchanged.

**Every unit has it** (realism/weather-all): each style-2 unit sets one `WEATHER` line and passes `weather=WEATHER` to
`style.compose`. Three settings cover them:

| units | `WEATHER` |
|---|---|
| US desert tan: HMMWV, M997, HIMARS, M-SHORAD, Leonidas, UGV, dozer (and the Abrams) | `dust_rgb=(0.58, 0.48, 0.34)`, `grime_rgb=(0.22, 0.17, 0.11)`: desert earth darker than the paint |
| PLA green: T-62A (Battlemaster), ZTZ-99A (Overlord, Emperor), PGZ-09, ZBD-04A (Dragon, ECM), PLZ-05, 2S7, ZBL-08 (Troop crawler, Listening outpost), SX2190, GCZ-110 | `dust_rgb=(0.64, 0.58, 0.45)`, `grime_rgb=(0.17, 0.16, 0.11)`: light dust (the Leopard 2 has the same) |
| aircraft: F-22, F-35A, AH-64E, CH-47F, Mi-17 (Helix), A-10C, AC-130J, C-17, RQ-4, J-10C, H-6K, Y-20A | `dust=0`, `streak_len=0.35`, `fade=0.6`, `light=0.45`, `mottle=0.6`: no ground dust, short exhaust / oil streaks, a softer painted light (a fuselage has no ground to darken towards) |

The T-62A and the Mi-17 got it once they were on main (realism/weather-t62a-mi17); the Mi-17's own earlier
`weather()` pass went with it. The F-35 (Aurora, Alpha Aurora) got it in realism/weather-f35, so every Real-units unit has it now.
Per unit only the colours need a thought: `dust_rgb` (desert units a warm brown earth darker than the paint, green
and grey units a light dust), `grime_rgb`, and for very light schemes `fade` lower (the Abrams has 0.5: its tops are
already cream). Tune from the saved bakes without baking again:
`python models\weather.py <out>\preview-<unit>\bake.npz <unit>_paint <dir> [new,damaged,hulk,hc]`.

## Notes

* **Scale**: built in metres from the turret ring and scaled so the gun meets the fixed muzzle bone (moving the
  bone would change gameplay visuals: the shot origin). The Abrams on the Paladin: 4.8 game units per metre.
* **Exporter**: the models are written by our own `w3dwrite.py`, not the OpenSAGE exporter. That way
  the bone table (names, order, parents, transforms) is copied byte for byte from the original and the
  vertex-material/shader flags for team colour and scrolling treads are exactly what the engine expects.
  The OpenSAGE plugin is only used to **import** for the renders.
* **Shadows**: units with `Shadow = SHADOW_VOLUME` get stencil shadow volumes, built per mesh at run time
  (engine `W3DVolumetricShadow.cpp`): vertices are welded only when their positions are bit-for-bit equal,
  triangles are neighbours when they share an edge in opposite directions (at most 3 each), and the silhouette
  between lit and unlit neighbours (plus the free edges of lit triangles) is extruded away from the sun, for aircraft
  all the way down to the lowest point of the map. The volume is drawn z-pass without caps, so it is only right when
  (1) the silhouette is a closed loop and (2) the mesh itself closes the volume from every side the camera can see.
  Our first models broke both: primitives welded along an edge (3+ triangles on one edge), touching parts with
  opposite winding and zero-area triangles gave loose extruded quads (the black bar from an aircraft down to its
  shadow, and missing pieces in the shadow where a quad subtracted), and one-sided or open parts let the camera look
  into the volume. `shadowfix.py` (called by `w3dwrite.py` for every opaque mesh) drops degenerate triangles, splits the
  mesh along every edge the engine cannot link cleanly (the split points move 0.0002 units, far below a pixel), checks
  the result with the engine's own rules for many light directions, and flags a mesh that is really open as two-sided
  (`W3D_MESH_FLAG_TWO_SIDED`), so its back closes the volume. `shadowcheck.py` runs on every built file (build step
  3b); it also checks the engine's buffer limits (silhouette buffer 5 x vertices; a volume over 4096 vertices or 4096
  indices is not drawn at all, see Size below). The INI is unchanged. EA's own
  models have open edges too, but none of the unbalanced silhouettes.
  **What a new unit must do to pass step 3b**: nothing special, as long as every mesh is written with
  `w3dwrite.write` (directly or through `rmlib.export_w3d`): the writer repairs each opaque mesh itself (blended and
  alpha-tested kinds such as `fx` cast no shadow and are left alone; `shadow=False` in a mesh dict skips the repair (the check still applies),
  only for meshes the INI never shows). A script that writes mesh chunks some other way must run `shadowfix.fix` on
  them. Size: a mesh that is not turning (a hovering helicopter's hull, a parked tank's chassis) keeps its volume in
  a static slot of the engine's `W3DBufferManager`, which has slots of at most 128 x 32 = 4096 vertices and 4096
  indices (6 per silhouette edge); a bigger volume gets no slot and no shadow at all (`volbuf`: the AH-64E's and
  CH-47F's hulls cast none, only their rotors did). A turning mesh uses the shared dynamic buffer (4096 vertices / 8192
  indices). `w3dwrite` therefore cuts a mesh whose worst volume is over 3960 indices into parts on the same bone,
  `<name>`, `<name>_2`, ... (the build log says so; both sides drawn). A plain debris file (no bones, one mesh) cannot be cut: the check
  allows it the dynamic limit and prints a `note` when it is over 4096 indices (no shadow once the piece lies still). The engine hides and shows sub-objects by exact name, so a mesh the INI hides or shows by name
  (`HideSubObject`, `ShowSubObject`, upgrade parts) must stay small enough not to be cut: check the log line. Run
  `python shadowcheck.py <out>\Art\W3D` to see the silhouette sizes (`sil`, `vol`) per mesh.
* **UVs**: W3D takes Blender's v as is (no 1 - v) with the DDS stored top row first. Checked by
  rendering the original through the plugin.
* **Damage**: `_D` loses two skirt panels and gets a scorched texture; the hulk `_D1` loses more panels,
  and its tracks are static meshes on the chassis (a hulk doesn't drive).
* **In-game shots** (`showcase.ps1`): posted mouse-wheel messages zoom the game camera, but posted
  drags, edge scrolls and radar clicks do not move it (the engine reads those through DirectInput or
  the real cursor). So the shots use a replay where the tanks spawn in the start view.
* **Still shots** (`stillshots.ps1`): the engine drops mouse moves while its window is not the active one, so a
  posted middle-drag can't turn the camera either. With `-background` the engine takes `WM_APP + 0x5A1`
  (single player and replays only): pause at a logic frame, camera yaw, pitch and zoom, and centre on a
  Crusader (answers its facing). The script pauses a skirmish a few frames after the stress spawn, so the tank
  stands still, and turns the camera around it.

## The jet swap (F-35 on the Aurora; the Stealth fighter is EA's again)

The owner moved the F-35A, the newer and bigger strike jet, to the Aurora bomber (and the Superweapon general's Alpha
Aurora). The Stealth fighter it stood on goes back to EA's model, name and cameo, so that the jets don't all look
alike. The F-16C, which stood on the Aurora, is then used nowhere: `build.ps1` has no `f16` entry any more. Its
scripts stay (`models\f16.py`, `f16_paint.py`): during the swap they were refitted to the Stealth fighter's bones
(`AVStealth*`, S = 2.8, nose at x = 21.0) and brought to style 2 (AGM-65 / AIM-120 / AIM-9 load-out, decals, checked
fin flash); add an entry back (`Extract = @('art\w3d\avstealth')`, `Models = @('avstealth', 'avstealth_d',
'avstealth_d1')`) to use it there.

Names and cameos follow the models (`realunits.py` finds the templates, labels and pictures from them): the Aurora's
and Alpha Aurora's labels say "F-35A Lightning II" and their pictures (`SAAurora`, `SAFulArAurora`) show
`RM_Cameo_F35` / `RM_Cameo_F35SW`, matched to EA's Aurora pictures (cameo match mode: the Cameo keys describe EA's
picture, so the F-35 took the Aurora's keys). Descriptions stay EA's.

## What the Aurora is made of (findings; the F-35A, before the jet swap the F-16)

* Model `AVAurora` (`W3DModelDraw`) for `AmericaJetAurora`, `AirF_`, `Lazr_` and `Boss_`; `SupW_AmericaJetAurora`
  (the Alpha Aurora) uses `AVAuroraSW` / `AVAuroraSW_D` (only in Zero Hour's `W3DZH.big`, so `build.ps1` extracts from
  `W3D.big` and `W3DZH.big`). `AVAurora_D`: REALLYDAMAGED; `AVAurora_D1`: RUBBLE and the hulk
  (`AmericaJetAuroraHulk`, also for SupW_). `AVAuroraAG(_D)` and `AVAurora_D2-D4` are in the archives but no INI uses
  them: not replaced. There is no afterburner or supersonic model swap: JETAFTERBURNER shows the sub-objects
  `BurnerFX03/04`.
* 12 bones: `ROOTTRANSFORM`, `MESH01` (rotated: the original mesh is authored in a turned frame), `SMOKE01/02`
  (damage smoke), `ENGINE01/02` (lens flares, x = -12.5), `HOUSECOLOR01`, `WEAPONA01` (bomb release, x = 9.4, on the
  centre line, z = 0.53), `BURNERFX03/04` (x = -17.9), `WINGTIP01/02` (contrails, x = -7.5, y = +-16.4). `_D1` has 8:
  no `HOUSECOLOR01`, no burners and no `WINGTIP01` (its left wing is gone). Forward is +x as for every unit.
* The original: 199 triangles (SW 243), 41.2 x 33.4 x 7.3 game units, x from -19.2 to 22.0, z from -2.3 to 5.0.
  It also has a `WEAPONA01` box mesh and an oriented `PICKBOX` (no collision flags) in its HLOD; the engine uses
  neither (selection goes by the INI geometry), so the new model leaves them out, like the Abrams.
* **Team colour**: one mesh `HOUSECOLOR01` with `Housecolor.tga` (tail stripes, wing patches, nose).

### The F-35A on the Aurora

* **Scale**: S = 2.75 (the curve for D = 15.7 m; on the Stealth fighter it was 2.5): 43.1 units long, 29.4 wide
  (the Aurora 41.2 x 33.4). The nose sits where the Aurora's was (x = 22.0), so the wingtips' trailing edges come out
  at the contrail bones' x; the bones are 1.7 units outside the tips. Engine axis at z = 0.9 (the Aurora's 0.84).
  The flames are our crossed quads behind the single nozzle (x = -20.5), hung on both `BURNERFX` bones.
* **Bomber load-out**: the weapon bays stand open (outer and inner doors hanging, dark bay interior), a GBU-31 JDAM
  half out of each bay; two more GBU-31 on the inner wing pylons (stations 3 / 9) and AIM-9X on the outer ones (1 /
  11), the F-35's "beast mode". `WEAPONA01` (where the bombs appear) lies 4.6 m behind the nose on the centre line,
  just in front of the bays (the real bays are further aft; 2 m, about 5 game units, between them).
* **Alpha Aurora** (`AVAuroraSW(_D)`): the same shapes, thermobaric bombs (sand with broad yellow bands and a red
  nose), yellow / black checked fin bands and a yellow spine chevron.
* **Triangles**: `avaurora` 5784 (5768 + 16 afterburner), `avaurora_d` 5040, `avaurora_d1` 3178, `avaurorasw` 5784,
  `avaurorasw_d` 5040.
* **Damage**: `_D` has lost its right stabiliser and the right fin's top, the right pylon's GBU-31 and the left
  AIM-9X; `_D1` (hulk) is burnt out, without canopy, stores, doors and left wing (as EA's hulk).
* **Shadows**: every mesh is a closed shell (intake mouths and the nozzle exit are closed by dark faces, the nozzle is
  one closed ring), so the stencil shadow has no open edge.

## Batch A: the USA ground units (style 2)

Seven units, one script each (`models\<unit>.py` builds, bakes and exports; `<unit>_paint.py` paints with
`style.py`). All are built in metres from the original's fixed bones (the scale S follows the realism scale curve in
`scale.md`, within +-10 %, as far as the bones that matter allow: wheels, muzzle, launcher hinge), keep the original's bone table byte for byte (`bonecheck.py`: identical for all 40
files), and are painted in the Zero Hour originals' stylised look: light tops, dark olive sides, black outlines, a
few big decals and team colour in big solid `HOUSECOLOR*` areas. The cameos (all but the dozer's) are rendered from
the new models; the in-game shots are `stillshots.ps1 -StressUnits <template> -Unit <template> -Label <unit>`.

| unit | EA template (model) | real name | original triangles / bones | new triangles (intact, damaged, hulk, debris) |
|---|---|---|---|---|
| `hmmwv` | AmericaVehicleHumvee (`AVHummer`) | HMMWV M1151 | 357 / 37 | 5572, 5412, 1480, 412 + 64 |
| `m997` | AmericaVehicleMedic (`AVAmbulance`) | M997 Ambulance | 266 / 29 | 3384, 3312, 2724, 380 + 68 |
| `himars` | AmericaVehicleTomahawk (`AVTomahawk`) | M142 HIMARS | 250 / 15 | 6588, 6388, 3272, 208 + 228 + 1388 |
| `mshorad` | AmericaTankAvenger (`AVAvnger`, turret `AVAvnger_G`) | M-SHORAD Stryker | 365 / 26 (turret 219 / 9) | 5832, 5716, 4720; turret 1556, 1352 |
| `leonidas` | AmericaTankMicrowave (`AVThundrblt`) | Stryker Leonidas HPM | 345 / 18 | 5592, 5544, 2568, 216 + 48 + 404 |
| `ugv` | AmericaVehicleSentryDrone (`AVSentry`) | Robotic Combat Vehicle | 473 / 19 | 4860, 4764, 3452, 132 + 292 + 312 |
| `dozer` | AmericaVehicleDozer (`AVConstDoz_A`) | (keeps "Dozer") | 320 / 25 | 6524, 6028, 4328, 240 + 508 + 140 + 96 |

The generals' copies (`AirF_`, `Lazr_`, `SupW_`, `Boss_`, and the Humvee's `CINE_` ones) use the same files, so they
change too (`realunits-report.txt` lists them).

### What the Humvee is made of (HMMWV M1151)

* `AVHummer` (`W3DTruckDraw`): four spinning/steering `TIRE01-04`, `TURRET` (the gunner's turret, `MUZZLE01`,
  `MUZZLEFX01`), `TURRETUP01` (the same turret with the TOW launcher, shown by `Upgrade_AmericaTOWMissile`, with
  `MUZZLEUP01`/`MUZZLEFXUP01` and `HOUSECOLOR03` on a child bone; the TOW leaves from the fixed `WEAPONB01`),
  `FIREPOINT01-05` (the passengers' guns), `EXITSTART/END01-03`, `HEADLIGHT01` (night beam), `SMOKE01-05`.
  `_D`: REALLYDAMAGED; `_D1`: the hulk; `_D2` (a tyre) and `_D3` (a door): debris of `OCL_FinalHumveeDebris`.
* S = 5.30 units per metre from the wheelbase (17.5 units = the HMMWV's 3.30 m). The bones' track is 2.15 m against
  the real 1.82 m: the tyres sit 0.16 m inboard of their bones along the axle, so they still spin true; body 2.31 m
  over the fenders. Tyres 0.52 m in radius so they stand on the ground from the bones' 0.547 m.
* O-GPK turret with the M2 (its muzzle on the original's muzzle bone); the TOW sub-object adds an ITAS launcher on the
  right, the tube's mouth at `WEAPONB01`. Damaged: scorched, mirror, antenna and jerry cans gone, one beam out (EA's
  `_D` has only `HEADLIGHT02`). Hulk: burnt out, the front doors and two tyres gone (they are the debris).
* The cameo hides `TURRETUP01` and `HOUSECOLOR03` (an upgrade, like EA's cameo without the TOW).

### What the Ambulance is made of (M997)

* `AVAmbulance` (`W3DTruckDraw`): `TIRE01-04`, `BACKDOOR01`, the decontamination sprayer `TURRET` (yaw) /
  `TURRETEL` (pitch) 2.33 m up near the box front with `WEAPONA01` (the spray), `HEADLIGHT(S)01/02`,
  `EXITSTART/END01-03`, `SMOKE01-04`. `_D2`/`_D3`: a tyre and a door (debris). `AVAmbulanceSW*` (the Superweapon
  general's own models) are not replaced.
* S = 5.30 as the HMMWV (the same wheel bones). The sprayer, which no M997 has, is a small spray monitor on a
  turntable at the front of the box roof, its nozzle over `WEAPONA01`. Damaged: the rear door ajar on its bone; EA's
  `_D` has no `HEADLIGHT02`, so only one lamp shines. Hulk: burnt out, a crew door and a front tyre gone.

### What the Tomahawk is made of (M142 HIMARS)

* `AVTomahawk` (Zero Hour): a tracked hull, `TURRET` with a launch rail on the right (`TURRETEL`, the INI's
  `TurretPitch`: up to 70 degrees about its rear end) and a radar box (`RADAR`); the missile on the rail is the
  sub-object `MISSILE` (hidden after the shot until reloaded; its fins `HOUSECOLOR03` hang on a child bone), the shot
  leaves at `WEAPONA01`. `_D2`-`_D4`: debris of `OCL_AmericaVehicleTomahawkDie`. The projectile `avtomahawk_m` stays.
* Remodelled after reference photos (side, front, rear, raised; owner's photo): an FMTV 6x6 at the full real length,
  7.6 m (34.7 units, S = 4.57; owner: not kept small, see `scale.md`), 2.4 m wide, cab roof 2.73 m, 1.18 m tyres,
  axles 3.75 m and 1.40 m apart; the truck's centre line 0.25 m right of the bones' y, under the pod. The LSAC
  armoured cab: a faceted box whose near-vertical front is a wide hexagon (big upper, small lower chamfers) running
  into chamfered side facets, flat roof with 5 amber marker lights, hatch ring and camera, two small separate
  windscreens with wipers, a small side window and a slot window, big round bolts on every panel (painted), grab
  rails, steps, mirrors on tube arms; the mesh grille low in the cab front and the separate heavy bumper (headlights,
  indicators, tow shackles); the air-intake box on the cab's right rear corner, the exhaust on the left; stowage
  boxes, fuel tank and the battery box between the cab and the tandem. The truck is three meshes on `CHASSIS`
  (`CHASSIS`, `CAB`, `WHEELS`), each under 3960 shadow-volume indices.
* The launcher-loader module is one 4.1 m olive box against the tan truck that **tilts up whole** on its rear hinge,
  as on the real M142 (owner). EA's bones put the `TURRETEL` pivot only 1.57 m behind the muzzle bone, and anything
  more than ~0.35 m behind that pivot would dive into the deck at `FirePitch` 70; so the module hangs ahead of the
  pivot and the **truck is placed 2.51 m (11.5 units) forward of EA's layout**: the pivot is at the module's rear end,
  where the real hinge is, and the object's position is between the tandem axles (the point a 6x6 turns about). The
  truck runs x = -8.2 to 26.6 units (EA's tank -12.3 to 13.9), so its cab reaches past the INI's 15-unit footprint.
  `TURRETEL` = the module (floor, the wide left housing, the right-hand machinery, the pod between them with six tube
  mouths in its face, the back face with the aft caps, trunnions), `CRANE` (on `TURRETEL`) = the reload booms with
  the U-frame ahead of the face, `MISSILE` = the six caps over the tube mouths (hidden after the salvo until the
  reload: the empty mouths show), `TURRET` = turntable, the cradle the module rests on and the hinge brackets.
  `WEAPONA01` is on the axis of the upper tube of the vehicle's right column, 2.4 m behind its mouth: the rocket
  (EA's `avtomahawk_m`, 5.4 m long, spawned centred on the bone) comes out of the pod's face. `himars.py --check`
  checks every pitch from 0 to 70 degrees: clear of the deck, the ground and the cradle, and the launcher can turn
  full circle in every pitch without touching the cab, intake, exhaust or the equipment box. Team colour: cab roof
  panel and side bands, bumper strip (`HOUSECOLOR01`), two bands round the module and a strip on its left housing
  (a mesh named `HOUSECOLOR02` on the `TURRETEL` bone, so it tilts with it; EA's `HOUSECOLOR02` bone stays empty), the
  caps' rims (`HOUSECOLOR03`, hidden with the caps). Damaged: scorched, left mirror, a mud flap and the roof lights
  gone, the right windscreen cracked. Hulk: the burnt truck without boxes, intake and exhaust; the module flies off as
  `_D4`, the turntable and cradle as `_D3`, the crane as `_D2`.

### What the Avenger is made of (M-SHORAD Stryker)

* Two objects: the vehicle `AVAvnger` (`W3DOverlordTruckDraw`, `TIRE01-04` spin and steer) carries
  `AmericaTankAvengerLaserTurret` (`AVAvnger_G` / `_GD`, `W3DDependencyModelDraw`) at `FIREPOINT01`. That turret
  object turns (`TURRET01`) and elevates (`TURRETEL01`) on its own and fires from `TURRETFX01/02`; it is
  `IGNORED_IN_GUI` (and carries EA's copy-pasted speaker-tower images, which `realunits.py` therefore leaves alone).
  The vehicle paints targets from `TURRETFX03` and shoots missiles down from `LAZERSPOT01/02`. Its hidden `TURRET01`
  mesh is shown only when a GLA bomb truck disguises itself as an Avenger.
* S = 4.6. The RIwP turret goes on `AVAvnger_G`: Stinger pod left (`TURRETFX01`), Longbow Hellfire right
  (`TURRETFX02`), XM914 30 mm and coax in the middle, sight on top. Vehicle: a Stryker A1, axles 1 and 4 on the wheel
  bones (they spin, the front pair steers), axles 2 and 3 fixed on the chassis; a mast-mounted EO/laser head at
  `TURRETFX03`, the RPS-42 radar panels on short masts at `LAZERSPOT01/02`; the disguise copy is a fixed RIwP raised
  45 degrees. `_D` drops two armour tiles and a radar; `_GD` loses the lower Hellfire.

### What the Microwave tank is made of (Stryker Leonidas HPM)

* `AVThundrblt` (`W3DTankDraw` without turret: the whole vehicle turns to the target). Its beam
  (`MicrowaveDisableStream`, `LaserBoneName = WEAPON02`) starts high on the rear, where EA's open "lid" is;
  `PROJECTORGLOW09` has a lens flare at the roof front; `TREADSL`/`TREADSR` scroll.
* S = 4.2 (hull 29.2 units, EA's 28.7; the array top at 17.5, EA's lid 17.7). A flat phased-array panel on a yoke on
  the rear roof, its face centre exactly on `WEAPON02`; a power module (generator, fans, exhaust) in front of it; an
  EO/IR sensor head with its window on `PROJECTORGLOW09`. The draw module has no wheel bones, so the tyres' tread
  bands are the `TREADSL`/`TREADSR` meshes with U running round each tyre (whole repeats per turn): the treads run
  round when it drives, so the wheels look like they roll. `_D`: the array sags on EA's lower beam bone. Debris
  `_D2`-`_D4`: the array, a bin, the power module.

### What the Sentry Drone is made of (robotic combat vehicle)

* `AVSentry` (`W3DTankDraw`): turret `TURRET01`; the gun is the sub-object `TURRETUP09` (shown by
  `Upgrade_AmericaSentryDroneGun`, also the recoil bone), muzzle flash `TURRETFX01`. A looping 3 s animation inside the
  model spins `OBJECT01` (the rear radar fin) and sways `HOUSECOLOR03` (the whip antenna).
* A generic THeMIS-class tracked UGV (no brand), S = 4.8 (the tracks fill the original's footprint exactly). The
  mission module turns on `TURRET01` with an EO/IR head, a twin-panel radar on a mast (`OBJECT01`, one turn per loop,
  our own animation), the whip antenna with a team-coloured pennant (`HOUSECOLOR03`) and, with the upgrade, a remote
  weapon station with a .50 cal (`TURRETUP09`). Compromise: our muzzle is 1.8 m ahead of the pivot (x = 6.1), the
  original's muzzle bones are at x = 13.6 / 19.2; the flash mesh sits at our muzzle, the weapon's FX still start at
  the fixed bone. Debris `_D2`-`_D4`: sensor head, gun, a bogie (thrown twice).

### What the USA Dozer is made of (armoured D9-class dozer)

* `AVConstDoz_A` (`W3DTruckDraw`) for `AmericaVehicleDozer` and the generals' dozers (the GLA's `AVConstDoz` is not
  touched): four `TIRE` bones (spun and steered), `ARMS` and `BUCKET` with the digging animation
  `AVCONSTDOZ_A.AVCONSTDOZ_A` (`PREATTACK_A`) inside the model, `EXHAUSTFX01/02`, `DIRTFX`, `SMOKE01-05`.
  `_AD`: REALLYDAMAGED/RUBBLE; `_D1`: the hulk (`AmericaDeadDozerHulk`); `_D2`-`_D5`: debris of
  `OCL_AmericaDozerExplode` (an idler, the blade, a push arm, the exhaust stack).
* S = 4.0 (blade 4.26 m = 17.0 units, EA's 17.3; cab roof 15.8, EA's 15.9). The `TIRE` bones are the track idlers
  (a D9's idler height and spacing); tracks, sprocket and idler rims are static, the idler discs spin. The new files
  carry their own digging animation (same name, 151 frames at 30 fps, so `TRANS_DIGGING` timing is unchanged): the
  blade goes down, pushes, lifts with the blade rolled back and returns, turning about the D9's push-arm trunnions.
  Compromises: the exhaust rises behind the cab (where `EXHAUSTFX01` is), the dirt bones are 2 m ahead of the blade.
* No real name or cameo: `OBJECT:Dozer` and the cameo `SNDozer` are shared with the China and GLA dozers.

## Batch B: the USA aircraft (style 2)

Eight aircraft, one script each (`models\<unit>.py`, `<unit>_paint.py`), built the batch A way: in metres, fitted to
the original's fixed bones (`bonecheck.py`: identical for every file), painted with `style.py`. All are at the common
aircraft scale (`scale.md`: S = 2.80 * (D / 15) ** -0.4, D = the larger of length and span / rotor diameter), so the
C-17 is now the biggest aircraft (the Spy drone is the exception: a quarter of its curve, see `scale.md`). In-game shots: `stillshots.ps1 -StressUnits
<template> -Unit <template> -Label <unit>`; `build.ps1` passes `--ground auto` to `render.py` for `Kind = 'air'`
entries, so the renders show the bellies.

| unit | EA template (model) | real name | S | new triangles (intact, damaged, hulk, other) |
|---|---|---|---|---|
| `f22` | AmericaJetRaptor (`AVRaptor`, King Raptor `AVRaptorAG`) | F-22A Raptor | 2.55 | 4104, 4020, 2828 (falling 3700), 256 + 300 + 388; King Raptor 5008, 4710 |
| `f35` | AmericaJetAurora (`AVAurora`, Alpha Aurora `AVAuroraSW`) (was the Stealth fighter) | F-35A Lightning II | 2.75 | 5784, 5040, 3178; Alpha Aurora 5784, 5040 |
| `apache` | AmericaVehicleComanche (`AVComanche`, `AVComancheAG`) | AH-64E Apache | 2.62 | 5252, 4648, 2068, rotor 544 + blade 68; AG the same |
| `ch47` | AmericaVehicleChinook (`AVChinook`, `AVChinookAG`) | CH-47F Chinook | 2.12 (AG 2.54) | 6056, 5832, 5184; Combat Chinook 6540, 6316 |
| `a10` | AmericaJetA10Thunderbolt (`AVWarthog`) | A-10C Thunderbolt II | 2.5 | 6888, 6448, 2172, 496 + 544 |
| `ac130` | AmericaJetSpectreGunship (`AVSGunship`, gun `AVSGunship_Gun`) | AC-130J Ghostrider | 1.89 | 6924, 6230, 3500; gun 364 |
| `c17` | AmericaJetCargoPlane (`AVCargoPln`, ramp `AVCargoPln_A2`) | C-17A Globemaster III (no name/cameo) | 1.69 | 6650, 6496, 4238; ramp 160 |
| `rq4` | AmericaVehicleSpyDrone (`AVSpyDrone`) | RQ-4 Global Hawk | 0.4725 (a quarter of the curve, owner decision) | 3796 |

Notes common to the batch:

* **Animations**: `w3dwrite.py` writes no animation chunks, so units whose INI plays an animation inside the model file
  (`<file>.<file>`) append their own, generated in the script (keys computed, nothing copied): the Apache's and
  Chinook's rotors, the RQ-4's orbit and fan, the C-17's fans and ramp, and the AC-130's and C-17's "effect bone"
  animations, which carry the contrail, smoke and engine bones every frame to where the new airframe has them (the
  hierarchy itself stays EA's for the bone check).
* **Damage**: `style.damage` no longer mottles the whole unit with soot (it read as camouflage on the aircraft). The
  damaged and hulk textures are the paint darkened and greyed, with a few soft burn patches with a faint brown rim.
  The patches sit on the parts that were hit: `geo["hits"] = {"damaged": [...], "hulk": [...]}` in the unit script
  lists face groups (the parts shot away; the patch covers the part and the edge where it was attached) or
  `[x, y, z, r]` spheres in metres (an engine). Without hits (batch A, the tanks) a few spots are picked on the upper
  surfaces (seeded).
* **Names and pictures**: `Images = @('SACRaptor')` (F-22: the carrier's launch button shows the Raptor) and
  `@('SAWarthog')` (A-10: the strike level 3 science buttons; the A-10 objects are `IGNORED_IN_GUI`, so the entry lists them in `Templates`) let the new cameo replace a picture other buttons share.
  `KeepImages = $true` (RQ-4) renames without touching the pictures (its pictures are shared with other buttons). The AC-130's
  general's power labels (`CONTROLBAR:SpectreGunship`, `...FromShortcut`, `SCIENCE:USASpectreGunship1`) are listed in
  `Labels`; the power's picture `SASpGunship` belongs to buttons that build nothing, so it stays EA's. The C-17 has
  no entry for names (its label `OBJECT:CargoPlane` is the China and GLA cargo planes' too, and it has no cameo).
* The Apache's broken-blade debris `AVComanche_D5` is thrown by every helicopter's crash (`OCL_HelicopterHitGround`),
  so with Real-units on a crashing Helix drops an Apache blade.

### What the Raptor is made of (F-22A Raptor)

* `AVRaptor` (and the Air Force general's King Raptor `AVRaptorAG`): contrails `WINGTIP01/02`, afterburners
  (sub-objects `BURNERFX01/02`, shown with `JETAFTERBURNER`), lens flares `ENGINE01/02`, `SMOKE01/02`, the missile
  launch point `WEAPONA01`, `HOUSECOLOR01`. `_D`: REALLYDAMAGED; `_D1B`: RUBBLE (falling, the left wing gone); `_D1`:
  the hulk; `_D2`-`_D4`: debris of `OCL_RaptorDeath*` (the left fin, the right stabilator, the left wing). The missile
  `avraptor_m` stays.
* S = 2.55 (was 1.9): 48 units long, 35 wide (EA's Raptor 36 x 26). The airframe is scaled about the nozzles, which
  stay on the `BURNERFX` bones, so the nose reaches x 30.7 (EA's 19.1). The contrail bones are now 1.6 m inboard of
  the tips, just behind the trailing edge. The debris pieces are cut from the same airframe and placed so that the
  OCL offset puts them back where they were (they are no longer centred on their pivots).
* King Raptor: EA's same model scaled 1.097; ours too, with four AIM-120 on pylons, a darker scheme and checker fin
  bands.

### What the Comanche is made of (AH-64E Apache)

* `AVComanche` (`AmericaVehicleComanche`, `Lazr_`, `SupW_`, `CINE_`) and the Air Force general's `AVComancheAG` (EA's
  is the same helicopter with another rotor-blur texture; it also shares the cameo images). The INI plays
  `AVComanche.AVComanche`, an animation inside the file that spins `PROPELLER01` (hub; the blades on its child
  `AVCOMANCHE_PROP`) and `PROPELLER02` (tail rotor) about their z: ours is generated with the original's layout.
  `MISSILEUPGRADE` (rocket pods, `Upgrade_ComancheRocketPods`), `TURRETFX01` (gun flash), `MUZZLE01`, `WEAPONB*`.
  `_D`: REALLYDAMAGED / RUBBLE; `_D1`: hulk; `_D2`: the rotor flying off (`ComancheBlades`); `_D5`: one broken blade.
* S = 2.62 (was 3.3): rotor 14.6 m (38 units; the Comanche's disc was 50), about 45 x 38 x 13 units. At this scale
  EA's bones are far from the hub (gun 6.65 m ahead and 3.35 m under, tail rotor 8.40 m behind and 2.31 m under), so
  the nose is stretched 1.2x and the boom 1.4x, the airframe hangs 0.45 m lower under a taller mast, the wing spans
  6.2 m (real 5.2) to reach the outer stores, and the tail rotor turns on a ventral fin under the boom (the real one
  is high on the fin). The M230's barrel ends 0.6 m short of `MUZZLE01`; the flash starts at the barrel. EA's
  leftover `NVBUGGY_M` box is left out.
* `_D5` is thrown by every helicopter's crash (`OCL_HelicopterHitGround`): with Real-units on a crashing Helix drops
  an Apache blade.

### What the Chinook is made of (CH-47F Chinook)

* `AVChinook` (`AmericaVehicleChinook`, `AFG_`, `CINE_`, `Lazr_`, `SupW_`) and the Combat Chinook `AVChinookAG`. A
  20-frame loop inside each file spins `PROPELLER01/02` in opposite directions (ours: one turn per 20 frames,
  counter-rotating); the blades are `PROPS01/02` on child bones (hidden by RUBBLE). `RopeStart/RopeEnd`, `EXIT*`,
  `EXHAUST01/02`, `SMOKE01/02`, `WEAPONA01/03` are bones only. `_D`: REALLYDAMAGED and RUBBLE; `_D1`: the hulk. The
  sling load (`AVChinook_A`, skinned net `AVChinook_A1*` with EA's supply crates) is not the helicopter and stays EA's.
* S = 2.12 (was 2.5). The hub bones are 14.06 m apart at this scale (real 11.94): the constant cabin is stretched
  1.29x, so the fuselage is 18.5 m (39 units; EA's 41) instead of 15.9 m, and the pylons stand 1.37 / 1.27 times
  taller with 1.2 m masts. Rotors 18.3 m (38.8 units; EA's 41); 68.6 units with rotors (curve 63.8, +7.5 %).
* Combat Chinook: EA's skeleton is the Chinook's x 1.2, so ours is the same model at 2.54 (+20 %), with a bolted
  armour fighting compartment with firing ports instead of EA's tan bunker (`BUNKER01`).

### What the A-10 is made of (A-10C Thunderbolt II)

* `AVWarthog` (`AmericaJetA10Thunderbolt`, `AirF_`, `Lazr_`, `SupW_`): gun flash `MUZZLEFX01` / `MUZZLE01`, smoke
  trails `ENGINE01/02`, contrails `WINGTIP01/02`, `SMOKE01/02`, six missiles `MISSILE01-06` on their bones with
  team-colour tails `HOUSECOLOR02-07`, launch points `WEAPONA01-06`, `HOUSECOLOR01`. No animation. `_D`: REALLYDAMAGED
  and RUBBLE; `_D1`: hulk; `_D2`/`_D3`: a wing and an engine that rip off. The Maverick `avwarthog_m` stays.
* S = 2.5 (curve 2.63, -5 %): the GAU-8's muzzle on `MUZZLE01`, the wingtips on the contrail bones, the TF34
  exhausts on the `EXHAUST` bones (just where the pods sit on the real jet), the Mavericks on the `MISSILE` bones.
  The bones need the wing about 0.4 m higher than the real low wing and 5 degrees of dihedral on the outer panels
  (real 7). Six AGM-65 on LAU-117 rails, two GBU-12 inboard.
* Its gun fires with the GAU-8 sound (`Sounds = @('a10gau8')`, see "Real sounds" above); EA's gun sound is the
  AC-130 gattling's and stays for the AC-130.

### What the Spectre gunship is made of (AC-130J Ghostrider)

* `AVSGunship` (`AmericaJetSpectreGunship`, `AirF_` 1-3, `Boss_`, `Lazr_`, `SupW_`), the hulk `SpectreHulk` (`_D1`)
  and the 30 mm gun `AVSGunship_Gun` (its own object, drawn in gunship model space; `TURRETEL01` pitches, the barrels
  point out of the left side). EA's file carries a 31-frame animation that swings the fantasy jet's wings on the
  transit/orbit change. The C-130 has fixed wings, so our animation of the same name turns nothing: it only carries
  the effect bones every frame to where our airframe has them (`WINGTIP01/02` to the real wingtips, `SMOKE01` to the
  left outboard nacelle, `ENGINE01/02` to the tail cone). `_GHow`, `_A`, `_D2`-`_D6` are not used and not replaced.
* S = 1.89 (was 2.4): 56 units long (EA's 87), span 76 (EA's 51 to 79). EA's gun bones lie outside our skin at this
  scale: the GAU-23 30 mm sits on a faired blister with its barrel lengthened to 4.1 m to reach the `MUZZLEFX`
  bones; the M102 105 mm barrel ends 3.9 m out from the skin, its flash reaches over EA's two muzzle bones, and the
  shells still leave from EA's bones, 4 units beyond our muzzle. The flashes keep their game size.
* Names: the general's power labels read "AC-130J Ghostrider"; the power's picture `SASpGunship` stays EA's.

### What the Cargo plane is made of (C-17A Globemaster III)

* `AVCargoPln` (`AmericaJetCargoPlane`, `AirF_`, `Lazr_`, `SupW_`, `CINE_U04_`: paradrops, supply drops and the other
  drop powers) with a loop animation in the file (EA's propellers spin, nav lights blink), `_D` / `_D1` (MANUAL), and
  `AVCargoPln_A2`, a separate model holding only the ramp (`DOOR01`) with its own door animation. Ours: the four
  `PROPELLER` bones turn our turbofans' fan discs, and the effect bones are carried every frame to our airframe
  (engine trails from inside the nacelles, contrails from the winglet tips, wing fires on the swept wing). The ramp
  model is rebuilt with our ramp swinging 45 degrees down about its hinge. `_D2`-`_D6` are not used.
* S = 1.69 (was 2.0): the ramp hinge at its real station on `DOOR01`, nose at x 27.8 (EA's 35.9): 82 units long
  (EA's 91), 90 over the winglets (EA's 112). Shapes a little chunkier than real for the Generals look.
* No real name or cameo: `OBJECT:CargoPlane` is the China and GLA cargo planes' too, and it has no cameo.

### What the Spy drone is made of (RQ-4 Global Hawk)

* `AVSpyDrone` (`AmericaVehicleSpyDrone` and the generals' copies; no damaged model). A 91-frame loop in the file
  flies `CHASSIS` round a circle (radius 7.4 units) about the object, turning and banking, and spins `PROPELLER`.
  Ours keeps the turn and bank values, widens the circle 1.5 times (radius 11.1) so the airframe flies round the
  object instead of pivoting on its wing, writes the translation for every frame (no jump in the loop), and spins the
  engine's fan in the intake on `PROPELLER`.
* S = 0.4725, a quarter of the aircraft curve (owner decision, `scale.md`): at the curve's 1.89 it was as big as the
  AC-130 and looked ridiculous at the drone's low flight height. Now 6.9 units long with an 18.9 unit span (EA's
  Predator-like drone 10 x 13). The effect bones stay EA's.
* Renamed, pictures kept (`KeepImages`): its cameo is shared with other buttons.

## Batch C: the China ground vehicles (style 2)

Twelve units, one script each (`models\<unit>.py`, `<unit>_paint.py`), built the batch A way: in metres around the
original's fixed bones (`bonecheck.py`: identical for every file), at the ground scale curve (`scale.md`), painted with
`style.py` in the PLA olive scheme `pla_green` (EA's China vehicles are plain olive with light tops); only the
artillery and recon units (Inferno, Nuke cannon, Listening outpost) get soft sand/brown blotches (`pla_sand`,
`pla_brown`). **Since Dec 10 all of them except the Battlemaster and the dozer are painted with `china_style.py`
instead** (EA's China look: green olive, panel shading, dark green smudges, cream road wheels; the artillery and recon
units get dark green blotches, no sand/brown; see `china-style.md`). Decals are generic and our own: red stars with a cream rim, white three-digit numbers, bumper codes, red
stripes and chevrons (EA's red marks on the China guns), hazard stripes on spades, blades, outriggers and tow points;
no characters, no unit insignia. Team colour is big `HOUSECOLOR*` meshes where EA's have theirs. In-game shots:
`stillshots.ps1 -StressUnits <template> -Unit <template> -Label <unit>`.

| unit | EA template (model) | real name | S | new triangles (intact, damaged, hulk, other) |
|---|---|---|---|---|
| `dragon` | ChinaTankDragon (`NVDragon`) | ZBD-04A Flamethrower | 4.5 | 6932, 6744, 4444, 248 + 1328 |
| `t62a` | ChinaTankBattleMaster (`NVBtMstr`, Nuke general `NVBtMstrNG`) | T-62A | 4.6 | 6864, 6280, 3884, 1372 + 352; NG 7492, 6908 |
| `overlord` | ChinaTankOverlord (`NVOvrlrd`, add-ons `NVOvrlrd_G/_S/_B`) | Type 99A | 4.95 | 7016, 6564, 5472, 104 + 290 + 84; gattling 1136, 1136; tower 1668, 1276; bunker 584, 368 |
| `emperor` | Tank_ChinaTankEmperor (`NVOvrlrdT`) | Type 99A Command | 4.95 | 7530, 6814, (the Overlord's hulk), rubble 5468 |
| `gattlingtank` | ChinaTankGattling (`NVGattTank`) | PGZ-09 SPAAG | 4.5 | 6512, 6236, 3956, 1064 + 816 |
| `inferno` | ChinaVehicleInfernoCannon (`NVInferno`) | PLZ-05 | 4.5 | 6880, 6300, 4592, 1368 + 48 |
| `nukecannon` | ChinaVehicleNukeLauncher (`NVNukeCn`) | 2S7 Pion | 4.05 | 8732 (two gun copies, about 6700 drawn), 8036, 5326, 286 + 76 + 136 |
| `troopcrawler` | ChinaVehicleTroopCrawler (`NVTCrawler`, Assault `NVTClrI`) | ZBL-08 (Assault: "ZBL-08 Assault") | 4.6 | 5796, 5532, 3760, 328 + 280 + 136 + 192; Assault 6952, 6504, 4384 |
| `listeningoutpost` | ChinaVehicleListeningOutpost (`NVLOutpost`, mast `NVLOutpost_A/_B/_C`) | ZBL-08 Recon | 4.39 | 3948, 3756, 2864, rubble 5020; mast 1664 (damaged 1468) each; 200 + 204 + 360 |
| `ecm` | ChinaTankECM (`NVBanshee`) | ZBD-04 EW | 4.5 | 6680, 6104, 4292, 832 |
| `supplytruck` | ChinaVehicleSupplyTruck (`NVSSupplyTk`) | (keeps "Supply Truck"; new cameo) | 4.4 | 6124, 5876, 2840, 168 + 368 + 48 + 132 |
| `forklift` | ChinaVehicleDozer (`NVConstDoz_A`) | Lishi CPCD-70 (China dozers only: `TemplateNames`; new cameo) | 5.0 | 4886, 4622, 3958, 320 + 120 + 96 |

The generals' copies (`Boss_`, `Infa_`, `Nuke_`, `Tank_`, `CINE_`) use the same files, so they change too
(`realunits-report.txt` lists them).

Notes common to the batch:

* **Animations** written by the scripts (same names, frame counts and rate as EA's, channels on EA's pivots, keys
  computed): the Overlord's sensor head (`NVOVRLRD`, 61 frames), its gattling add-on's barrel spin (`NVOVRLRD_G`,
  31) and the propaganda tower's beacon blink (`REDLIGHT01`, frames 15-59); the Emperor's beacon blink; the Gattling
  tank's barrel spin (`NVGATTTANK`, 30); the Nuke cannon's 101-frame deploy; the Listening outpost's mast module
  (`_A` 41 frames: the sensor head sweeps while moving; `_B` 161: the radar turns and the head sweeps when deployed;
  `_C` 41: the unfold); the China dozer's 151-frame dig.
* **Names and pictures**: `Images = @('SNBattlemaster')`, `@('SNOverlord')`, `@('SNGatlingTank')` and
  `@('SNNukeCannon')`: the generals' science buttons ("Battlemaster Training" etc.) share those pictures and now show
  the new cameos. EA's Dragon hulk carries `OBJECT:Overlord`, so the Dragon entry keeps that label (`$null`) and the
  Overlord's renames it. The supply truck's and the dozer's labels are shared with the GLA (and USA) ones, so their
  names stay; the supply truck's cameo `SNSupplyTruck` is its own and is replaced, the dozer's `SNDozer` now shows the forklift and the China dozers get their name per template (`TemplateNames`).
* **Shared files**: the troop crawler's loose tyres `_D2`-`_D5` are also the Listening outpost's debris; the
  Overlord's hulk `_D1` and debris `_D2`-`_D4` are also the Emperor's.
* **Tracks and wheels**: EA's China tread bones are wider than the real vehicles' tracks; the tread meshes hang on
  EA's `TREADS*` bones but are drawn at the real track centres (they still scroll), so most units are narrower than
  EA's. Wheels sit on the `TIRE`/`WHEEL` bones, drawn along the axle where the real track puts them.
* **Side views**: render.py's side view shows the vehicle's LEFT side (+y), front to the image's left; side text
  reads left to right seen from outside on both sides.
* **New cameo keys** (cameo.py): `Hide` now also hides the meshes on the hidden mesh's bone's descendant bones, as the
  game does (`W3DModelDraw::doHideShowBoneSubObjs`), so the Nuke cannon's entry needs only `Hide = 'TURRET01'`;
  `Extra = @('nvloutpost_b')` draws more models at the same origin (the Listening outpost's radar mast, drawn by a
  second `W3DModelDraw`); the framing uses the evaluated meshes in world space (through their bones, as rendered). `cameoshots.ps1 -Player FactionChina -Building ChinaWarFactory` shoots a China build panel.

### What the Dragon tank is made of (ZBD-04A Flamethrower)

* `NVDragon` (`W3DTankDraw`; base, `Boss_`, `Infa_`, `Nuke_`, `Tank_`, `CINE_`): `TURRET` (yaw), `TURRETEL` (pitch),
  both weapons (flame stream, fire wall) leave from `WEAPONA01` on `TURRETEL`; `TREADSL01`/`TREADSR01` scroll; no
  animation, nothing shown or hidden. `_D`: REALLYDAMAGED and RUBBLE; `_D1`: the hulk `ChinaTankDragonDeadHull`;
  `_D2` (a fuel tank, thrown three times) and `_D3` (the turret): debris of `OCL_DragonDebris`.
* S = 4.5 (hull 7.25 m, curve 4.52). A ZBD-04A hull (six road wheels, front sprocket, troop compartment at the rear)
  with a low turret carrying a big flame projector in an armoured cradle, nitrogen bottles on the turret rear and
  three fuel tanks on the rear deck. The trunnions are on `TURRETEL` (2.95 m up), the nozzle ends exactly on
  `WEAPONA01`, which leaves it 0.6 m behind the bow (the turret bone is only 0.8 m ahead of the hull's middle).
* 32.6 units long (EA's 25.2) but 14.9 wide (EA's squat Dragon 21.8): the tread meshes on EA's bones (y +-9.06) are
  drawn at the ZBD-04's track centres (y +-6.2). Team colour: fender plates, turret ring band, the projector's band.

### What the Battlemaster is made of (T-62A)

The owner swapped the first Battlemaster (a Type 96B, `modelsattlemaster.py`, kept for reference; its
`battlemaster_paint.trefoil` is shared) for the classic T-62A (`models	62a.py`, `t62a_paint.py`).

* `NVBtMstr` (`W3DTankDraw`; base, `Tank_`, `CINE_`) and the Nuke general's `NVBtMstrNG`: `TURRET01`, recoil
  `BARREL01`, `MUZZLE01`/`MUZZLEFX01`, `HOUSECOLOR01` (chassis) / `02` (barrel) / `03` (turret), `SMOKE01-05`,
  `TREADFX01/02`, `FLAG`. EA's has no tread meshes; ours adds `TREADSL01`/`TREADSR01` on `CHASSIS`. `_D`:
  REALLYDAMAGED and RUBBLE; `_D1`: hulk; `_D2` (turret) / `_D3` (barrel): debris, single-bone files thrown from the
  turret and barrel bones' places, so the meshes sit at their own places relative to those bones.
* S = 4.6 (curve 4.65 for the real 6.63 m hull, -1 %, so the gun axis on the fixed muzzle bone sits at 1.96 m). The
  hull is drawn 6.20 m long (-6.5 %): the owner found the true length too long. The turret sits over the third road
  wheel as on the real tank (2.55 m behind the nose); the muzzle bone is 4.82 m ahead of it, so the 115 mm gun
  overhangs the nose by 2.27 m (real 2.71). The cast dome (a plan radius per direction scaled per height, lofted: one
  closed mesh). Five big "starfish" road wheels with the T-62's wide gaps between wheels 3-4-5, no return rollers (the
  upper track run lies on the wheels), front idler, rear sprocket. The `FLAG` bone ends up 0.12 m inside the rear deck.
* Paint depth (owner: "more Generals-style depth, fewer flat areas"): `t62a_paint.depth` adds plate vignettes (dark
  towards every plate edge), a mottle, rain streaks, a darker dome skirt and flanks, cast pitting, a weld bead, plate
  seams and bolt rows. The vignettes, mottle and streaks multiply the final colour (compose's `extra` hook): the lit
  tops sit above the tone match's 90th percentile, which squeezes them, so darkening before the match hardly shows.
  Own scheme `pla_green_deep` (pla_green's colours, wider top value spread), more grime, dust and edge chips.
* Kit: Luna L-2G infrared searchlight right of the gun, DShKM on the loader's hatch (the 1972 fit), commander's cupola
  with its IR light, hand rails, whip antenna, snorkel and tarp roll across the turret rear, splash board on the glacis,
  three fuel tanks on the right fender, stowage boxes on the left, two 200 l drums and the unditching log on the rear.
* Team colour: `HOUSECOLOR01` = the fender boxes and fuel tanks, `HOUSECOLOR03` = a band round the dome (open at the
  gun and behind the snorkel) and the tarp roll, `HOUSECOLOR02` = the last 0.6 m of the gun. Decals: red stars with a
  cream rim on the dome sides and the glacis, black stencilled turret number, red / white mud guards, red pinstripe
  along the hull sides, red bands on the drums and the bore evacuator, a wooden log.
* Nuke general's T-62A (EA's has a bigger, ribbed barrel and a pipe loop): a yellow "isotope" canister with trefoils
  and hazard bands behind the turret, coolant pipes arching over the dome, a heavier gun with heat-sink fins and a
  muzzle brake, trefoils instead of the number; own texture and its own cameo `RM_Cameo_T62ANG`. 7492 triangles (7 %
  over the 7000 budget).
* EA's build button label is `CONTROLBAR:ConstructGLATankBattleMaster` (sic); it is renamed with the rest.

### What the Overlord is made of (Type 99A)

* `NVOvrlrd` (`W3DOverlordTankDraw`; base, `Boss_`, `Nuke_`, `CINE_`): two guns (`BARREL01/02`, `MUZZLE01/02`,
  `MUZZLEFX01/02`), `RADARDISH01` (spun by `NVOVRLRD`, 61 frames, loop), four tread meshes `TREADSL01/02`,
  `TREADSR01/02`, `HOUSECOLOR01-04`, and `FIREPOINT01` on the turret bustle, where the add-on objects
  (`W3DDependencyModelDraw`, `IGNORED_IN_GUI`) attach: `_G`/`_GD` gattling (`TURRET01`, `TURRETEL`, `BARREL01/02` spun
  by `NVOVRLRD_G`, 31 frames), `_S`/`_SD` propaganda tower (`SPEAKER01`, `REDLIGHT01` blinks, `NVOVRLRD_S`), `_B`/`_BD`
  bunker (`BUNKER01`, `FIREPOINT01-07`). `_D1`: the hulk; `_D2`-`_D4` (sensor head, barrel section, ERA skirt panel):
  debris, also the Emperor's. `_D5` is unused.
* S = 4.95 (curve 4.51 for the 7.3 m hull, +9.8 %): EA's gun and add-on bones are high (gun axis 2.54 m, add-on
  mount 3.03 m). Hull 36 x 17 units; with the guns 53.4 x 19.6 (EA's Overlord 56.0 x 23.6): smaller than EA's.
* A comic twin-gun 99A: the guns lie on EA's `BARREL` axes, 1.47 m either side of the centre, so the turret is wide,
  the 99A's arrowhead wedge in the middle and a gun in its own mantlet on each cheek; the barrels reach the `MUZZLE`
  bones, about 0.6 m longer than a real L/50 from that ring. Turret roof 2.84 m (real 2.37). `RADARDISH01` is a
  rotating radar paddle with a laser-warning box on a short mast. The bustle carries a riser ring up to
  `FIREPOINT01`: the add-ons (a twin 30 mm-class rotary station, a loudspeaker mast with banners and the red beacon,
  an armoured fighting compartment with a port at each firepoint) sit on it. The four tread meshes are the front and
  rear halves of each track loop.

### What the Emperor is made of (Type 99A Command)

* `NVOvrlrdT` (`W3DOverlordTankDraw`, the Tank general's `Tank_ChinaTankEmperor`): the turret meshes hang on `HANK`
  (child of `TURRET01`): `SPEAKER01` (built in, always shown), `REDLIGHT01` (blinks, `NVOVRLRDT`, 61 frames, frames
  15-59), `BARREL01/02` with `HOUSECOLOR05/06`, `MUZZLE`/`MUZZLEFX01/02`, `FIREPOINT01` (where the Overlord's gattling
  add-on attaches). `_D`: REALLYDAMAGED (same blink); `_D1`: RUBBLE (sunk, turret dropped, a gun broken off, the mast
  snapped). Hulk and debris are the Overlord's files.
* The same tank as the Overlord (overlord.py's hull, running gear and tracks, imported), S = 4.95. Its own bones set
  the rest: `TURRET01` is 1.18 m further back (shorter bustle); the guns lie on the `MUZZLE` axes, wider apart (left
  +1.73 m, right -1.93 m), in armoured outboard pods along the turret sides, 7.8 m from ring to muzzle.
* `FIREPOINT01` is on the turret front, 3.20 m up: an armoured weapon-station plinth carries the gattling add-on.
  `SPEAKER01` is the command module on the bustle: shelter, satcom dish, whips and a telescopic mast with two rings of
  horn speakers, team-colour banners and the red beacon 6.9 m up (where EA's is, fixed by the bone). 7530 triangles
  (7 % over budget).

### What the Gattling tank is made of (PGZ-09 SPAAG)

* `NVGattTank` (`W3DTankDraw`; base, `Boss_`, `Infa_`, `Nuke_`, `Tank_`): `TURRET01`, `TURRETEL01` (the guns rest at
  45 degrees), `BARREL01` (child of `TURRETEL01`) spun by `NVGATTTANK` (30 frames; MANUAL when idle, LOOP at 0.5x-3x
  when firing), `MUZZLE01`/`MUZZLEFX01`, `HOUSECOLOR01-03`, `TREADSL01`/`TREADSR01`. `_D1`: hulk; `_D2` (turret body) /
  `_D3` (the gun pair): plain meshes without bones, as EA's. `_D4` is unused.
* S = 4.5 (hull 7.3 m, curve 4.51). 32.9 units long (EA's chassis 28.2), 14.9 wide (EA's 19 over its tracks). The
  big boxy turret at the rear with the tracking radar on its front, the folding search radar on the roof, ammunition
  panniers on the sides; turret roof 3.32 m (real about 3.0).
* The guns: EA's model has one spinning gun bone on the turret's centre line, so the real cheek-mounted twin 35 mm
  cannot spin with it (they would orbit the turret). They are a comic "rotary twin": both barrels side by side in one
  revolver-style breech drum on the spin axis, in an armoured cradle on the roof; drum and barrels turn when it fires.
  The muzzle brakes end on `MUZZLE01` (barrels 3.4 m from the trunnions, as the real L/90).

### What the Inferno cannon is made of (PLZ-05)

* `NVInferno` (`W3DTankDraw`; base, `Infa_`, `Nuke_`, `CINE_`): `TURRET` (yaw), `TURRETEL` (pitch: up to 45 degrees
  when firing), recoil `BARREL01`, `MUZZLE01`/`MUZZLEFX01`, `HOUSECOLOR01` (barrel bands, recoils) / `02` (turret rear
  box), `HEADLIGHT01/02`, `TREADSL01`/`TREADSR01`; no animation. `_D`: REALLYDAMAGED and RUBBLE; `_D1`: the hulk
  (EA's slumps `CHASSIS` and `TURRET`; ours follows the bones); `_D2` (the gun, no bones) / `_D3` (a stowage bin):
  debris.
* S = 4.5 (hull 7.3 m, curve 4.51). The bones fit the real layout: a rear turret flush with the hull rear, the muzzle
  7.21 m ahead of the trunnions, just the L/52 tube's reach, so the gun is real length (3.7 m over the nose).
  32.9 units long (EA's chassis 32.3), 15.3 wide (EA's 18.3 over its wide tracks); turret roof 3.15 m.
* The mantlet clips the turret front at 45 degrees of elevation (the trunnions are fixed by `TURRETEL`). Olive with
  sand/brown blotches, the artillery's camouflage. The cameo (v2) is EA's Nuke Cannon picture with the gun in its place.

### What the Nuke cannon is made of (2S7 Pion)

* `NVNukeCn` (`W3DTankDraw` with `DeployStyleAIUpdate`; base, `Infa_`, `Nuke_`, `CINE_`). Travel (no animation)
  hides `TURRET01` and shows `TURRETFRONT`/`TURRETBACK`; UNPACKING / PACKING drive `NVNUKECN` (101 frames) MANUAL,
  MOVING plays it backwards; DEPLOYED holds the last frame and shows `TURRET01` (`TURRETEL` pitch at its bind 35
  degrees, recoil `BARREL01`, `MUZZLE01`/`MUZZLEFX01`). Hiding a mesh also hides those on its descendant bones, so the
  firing gun is `TURRET01` and what hangs on `TURRETEL`/`BARREL01`, the travel gun `TURRETFRONT`, `TURRETBACK` and what
  hangs on `ELEVATIONBARREL`/`GUNBARREL`/`LIFTERS`. `_D1`: RUBBLE and the hulk; `_D2`-`_D4` (a carriage chunk, a travel
  lock half, a spade half): debris. `NVNukeCnNG*` are unused; `NVNukeCn_B` (the Strategy Center's shell) stays EA's.
* The PLA has no 203 mm SP gun, so it is the Soviet 2S7 in PLA paint (olive with sand/brown blotches). S = 4.05 (the
  curve for the 10.5 m hull): 42.5 units long (EA's chassis 61), 13.7 wide (EA's 20.5): much smaller than EA's.
* Two gun copies in the file: the firing gun (open mount on a turntable, cradle, the 203 mm tube) and the same meshes
  lowered to horizontal for travel, so the swap at DEPLOYED does not jump; about 6700 of the 8732 triangles are
  drawn at once. The trunnions are 0.5 m higher than real (3.29 m); the tube reaches 8.62 m from them, 15 % short of
  the real L/55 (overhang 1.2 m, real 2.6).
* Our deploy (101 frames): EA's four outriggers become the 2S7's parts. `ARM02`/`ARM04` = the halves of the rear
  spade, swung down 130 degrees (frames 0-45); `ARM01`/`ARM03` = the travel lock, folding back onto the deck (22-55);
  the gun lifts off the lock (12-24) and rises to 35 degrees (55-100). EA's chassis jacks and turret slide are not
  used; `TOE01-12` and `DUST01-04` carry no meshes. The cameo hides `TURRET01` (travel look).

### What the Troop crawler is made of (ZBL-08)

* `NVTCrawler` (`W3DTruckDraw`; base, `Nuke_`, `Tank_`; the `...Empty` and `CINE_` copies draw it with
  `W3DTankDraw`) and the Infantry general's Assault troop crawler `NVTClrI`: `WHEEL01-08` spin (front to rear left 01,
  02, 04, 03, right 08, 07, 06, 05; the front two pairs steer), each wheel its own mesh on its bone; one `HOUSECOLOR`
  mesh; `EXITSTART/END01-03`, `IRFX01` (the sonar pulse), `FLAG`; `NVTClrI` has the hull bone `GENERALS MOD` (a space
  in the name) and `FIREPOINT01-11`. `_D1`: hulks (EA's sinks and rolls `BOX01`; ours follows); `_D2`-`_D5`: four
  loose wheels without bones, also thrown by the Listening outpost.
* S = 4.6 (curve 4.39 for the 8.0 m hull, +5 %): the wheel bones are fixed, 3.12 units up (1.36 m tyres, chunky) and
  5.61 m wheelbase (real about 5.3). 36.8 units long (EA's 44.4), 14 wide (EA's 17). EA's wheel bones are not on the
  tyres' centre line (left bones at the outer faces, right at the inner); the tyres are drawn at the ZBL-08's track
  on those bones, so they spin true and swing a little off centre when steering (as EA's).
* The crawler has no weapon: a 12.7 mm remote station on the roof (the APC fit) and a sensor mast at `IRFX01`.
  Assault ("ZBL-08 Assault", own bake and cameo `RM_Cameo_Zbl08Assault`): bolted add-on armour, parapets with firing
  slits round the rear roof, bar armour on the nose and a four-horn loudspeaker array (its propaganda aura).

### What the Listening outpost is made of (ZBL-08 Recon)

* Two draw modules on one object: `W3DTruckDraw` draws the vehicle `NVLOutpost` (`TIRE01-04` spin, the front pair
  steers; `IRFX` the stealth detector's flare; `_D` REALLYDAMAGED, `_D1` RUBBLE with the radar wrecked on it, `_D3` the
  hulk), and a `W3DModelDraw` draws the mast module on the same origin: `_B`/`_BD` deployed (161 frames: `TURRET01`
  turns once, `SMALLDISH` sweeps twice), `_A`/`_AD` moving (folded, 41 frames: `SMALLDISH` sweeps), `_C`/`_CD` the
  transition (41 frames, ONCE / ONCE_BACKWARDS). All six animations are ours. Debris `_D2` (radar panel), `_D4`
  (an outrigger beam), `_D5` (the pedestal), and the troop crawler's tyres.
* S = 4.39 (curve for the 8.0 m hull). Four wheel bones: axles 1 and 4 on them, axles 2 and 3 fixed on the chassis
  (like the M-SHORAD Stryker); the bones' wheelbase is 5.34 m (real about 4.9: stretched 9 %), the tyres 0.17 m
  outboard of their bones. Hull 8.2 m (38.8 units, EA's 38.4), mission module roof 2.75 m.
* A ZBL-08 with a raised mission module: a flat phased-array radar on a turntable lies face down for travel and swings
  up to lean back 45 degrees when deployed (`_C`: outriggers out 0-18, jacks down 14-34, radar up 8-40), an EO/IR
  head with a small dish on a telescopic mast (`SMALLDISH`), two swing-out stabiliser legs (`ARM05/06`, jacks
  `HOUSECOLOR04/05`) offset outboard so they clear the wheels; the toe petals `TOE13-18` have no mesh (round feet).
  Olive with sand/brown blotches. The cameo draws the deployed mast with the vehicle (`Extra = @('nvloutpost_b')`).

### What the ECM tank is made of (ZBD-04 EW)

* `NVBanshee` (`W3DTankDraw`; base, `Infa_`, `Nuke_`, `Tank_`): `TURRET01` (yaw only, idle-scans), the jamming beam
  from `WEAPONA01` (child of `TURRET01`), `TREADSL01`/`TREADSR02` (EA's numbering), `HEADLIGHT01/02`,
  `BLINKINGLIGHTS` (not used by the INI), team colour `HOUSECOLOR06`; hull bone `CHASIS` (EA's spelling; `CHASSIS` in
  the hulk). No animation. `_D1`: RUBBLE and the hulk; `_D2`: the jammer turret (debris).
* The Dragon's ZBD-04A hull (dragon.py's numbers, copied: the two read as one family), moved 0.30 m back so the
  turret bone falls on the rear roof, S = 4.5: 32.6 x 14.9 units (EA's 27.5 x 19.0). A low equipment turret with a
  big tilted jammer array (2.4 x 1.4 m) whose face centre is exactly on `WEAPONA01`, a small dish, a mast with a
  log-periodic antenna and whips; bicones, a power unit and two beacons (`BLINKINGLIGHTS`) on the hull.
* EA's OCL places the hulk 6.62 units behind the tank (EA's own hulk jumps back as much); left that way.

### What the China supply truck is made of (Shaanxi SX2190-style)

* `NVSSupplyTk` (`W3DTruckDraw`; base, `Boss_`, `Infa_`, `Nuke_`, `Tank_`): `TIRE01-06` spin (the front pair steers),
  each tyre its own mesh; `CARGO01` hidden, shown while CARRYING (ours: crates, a tarp-covered pallet, fuel drums);
  `HOUSECOLOR01` (bed rails) / `02` (boxes under the bed front); `HEADLIGHT01/02`, `EXHAUST01/02`, `FLAG`. `_D`:
  REALLYDAMAGED and RUBBLE; `_D1`: the hulk; `_D2`-`_D5` (a dropside, a tyre, a crate, an exhaust stack): plain
  meshes. `NVSSupplyTk_B` and `NVSupplyTk*` are unused.
* S = 4.4 (curve 4.42 for the 7.8 m truck), and EA's tyre bones fit it (wheelbase 3.71 + 1.38 m, 1.20 m tyres). The
  bones' track (2.74 m) is wider than the truck: the tyres are drawn 0.27 m inboard along the axle. 34.2 units long
  (EA's 34.5), 11.6 wide (EA's 15.9).
* A forward-control 6x6 with a square tilt cab, a spare wheel behind it and a dropside bed with stake posts and a top
  rail (EA's red rails, team colour). Two exhaust stacks for EA's two `EXHAUST` bones (the real truck has one).
  No brand. The name stays "Supply Truck" (`OBJECT:SupplyTruck` is shared with the GLA trucks); the cameo is new.

### What the China dozer is made of (Lishi CPCD-70, a 7-tonne rough-terrain forklift)

Peter's wish: "make the Chinese builder a kind of forklift". `models\forklift.py`, `forklift_paint.py` (the old
GCZ-110 scripts `chinadozer.py`/`_paint.py` stay for reference, without a build entry).

* `NVConstDoz_A` (`W3DTankDraw`, no turret; base, `Infa_`, `Nuke_`, `Tank_`): every bone of EA's file, byte for
  byte (bonecheck). `TREADSL01`/`TREADSR01` are the tyre tread bands (U around the tyre, whole repeats per turn, so
  the tread scroll turns the tyres), `ARMS` = the mast (tilts about its foot pivot, tilt cylinders on the frame),
  `BUCKET` = the fork carriage with backrest and forks (lifts along the mast), `EXHAUST01` = the top of the stack,
  `HEADLIGHT01` = the work lamps on the cab roof, `HOUSECOLOR01` (cab side, hood, counterweight, roof panel),
  `HOUSECOLOR02` (backrest top rail, on `BUCKET`).
* Our `NVCONSTDOZ_A` animation (151 frames, same name and length as EA's, played where EA plays it): the mast tilts
  back 4°, the forks dip, rise 1.2 m with the mast tilted forward 6°, and come back. `_AD` drops the beacon, a mirror,
  the lights and the intake. `_D1` (hulk): the mast hangs 14° forward, right tilt rod and right fenders gone, the
  tyres static. `_D2` = the carriage with forks, `_D3` = a front fender, `_D4` = a rear fender (debris).
* S = 5.0 (curve 5.05 for D = 5.0 m). China style (`china_style.py`, `pla_ea`: EA's green olive, panel shading, smudges): big plain red star on the hood,
  small star on the door, cream rim bands, "513"/"PLA" on the counterweight, hazard stripes on counterweight, mast beam, carriage and
  fork tips, "7T" capacity plate, yellow chevrons on the mast rails.
* Name: `OBJECT:Dozer` is shared with the USA and GLA dozers, so it keeps its text (`Labels = @{ 'OBJECT:Dozer' =
  $null }`) and `TemplateNames = $true` writes `Data\ZHO\RealUnitTemplateNames.txt` (the four China dozer templates
  = "Lishi CPCD-70"), which the engine applies to those templates' display names after the INI is loaded
  (ThingFactory.cpp, Real-units only, client-side: display names are not in the INI CRC). The build button's label
  `CONTROLBAR:ConstructChinaDozer` is China-only (renamed; the description stays EA's).
* Cameo: `Images = @('SNDozer','SNDozer_L')` (the other users are the AI general's identical button and the unused
  GLA template). Match mode on EA's SNDozer picture; `Erase` takes out the old blade and its painted shadow, which the
  forklift does not cover, and `Grain = 1` puts the gravel back into that fill (cameo.py `grain`).

## Batch D: the China aircraft (style 2)

Four units, one script each (`models\<unit>.py`, `<unit>_paint.py`), built the batch B way: in metres around the
original's fixed bones (`bonecheck.py`: identical for every file), at the aircraft scale curve
`2.80 * (D / 15) ** -0.4` (`scale.md`) — except the Mi-17 and the H-6K, which are as big as the EA models they
replace (owner's decision, see below) — painted with `style.py`: PLAAF blue-grey with dark blotches (J-10C, Y-20A,
H-6K) and PLA olive (Mi-17). Decals are generic and our own: red stars with a yellow rim and bar, red/yellow stripes,
serials that cannot be real ones (a letter prefix: `G-2180`, `G-5180`, `G-4091`; the J-10C carries a red nose
number "105"), no unit insignia. Team colour is on the fin tops, wingtips and spine panels. The build writes the
animations the INI asks for itself (w3dwrite writes none): keys computed by the scripts, channels on EA's pivots.
In-game shots: `stillshots.ps1 -StressUnits <template> -Unit <template> -Label <unit>`.

| unit | EA template (model) | real name | S | new triangles (intact, damaged, hulk, other) |
|---|---|---|---|---|
| `mig` | ChinaJetMIG (`NVMig`; Nuke general `NVMigN`) | J-10C Vigorous Dragon | 2.67 | 5044, 4980, 3642, 196 + 64 + 162; Nuke 5044, 4980 |
| `helix` | ChinaVehicleHelix (`NVHelix`, add-ons `NVHelix_G/_S/_B`) | Mi-17 | 4.27 (EA size) | 6698, 6358, 3168, flying rotor 748; gattling 1528, 1468; speaker 1496, 1356; bunker 376, 364 |
| `y20` | ChinaJetCargoPlane (`NVCargoPln`) | (keeps "Cargo Plane"; Y-20A Kunpeng) | 1.77 | 6548, 6454, 4292, ramp 184 |
| `h6k` | ChinaJetCarpetBomber (`NVCBomber`) | (no name or cameo; H-6K) | 3.90 (EA size) | 6150, 5834, 4282 (bay door: the Y-20's ramp) |

The generals' copies (`Boss_`, `Infa_`, `Nuke_`, `Tank_`, `CINE_`) use the same files, so they change too
(`realunits-report.txt` lists them). Only the J-10C and the Mi-17 have a name and a cameo (`RM_Cameo_J10C`,
`RM_Cameo_Mi17`); the cargo plane's label `OBJECT:CargoPlane` is shared with the USA and GLA ones and the bomber is
`IGNORED_IN_GUI`.

Notes common to the batch:

* **Animations and states** (W3DModelDraw): every ConditionState starts as a copy of the DefaultConditionState
  (`ANIMS_COPIED_FROM_DEFAULT_STATE`), so a state without an Animation line plays the default state's animation,
  bound by pivot index. That is how the Y-20's falling hulk and the Helix's RUBBLE SPECIAL_DAMAGED wreck still play
  their default loops (checked in game: the crashing Helix keeps its rotor on the hub), and why the healthy H-6K plays
  nothing (its default state has no animation).
* **Effect bones that the rules keep in place**: where an INI effect is bound to a bone that our airframe does not
  reach and nothing animates, it stays at EA's position: the healthy H-6K's engine trails and contrails (see below).
* **Shared file**: `NVCargoPln_A2` (the Y-20's ramp) is also the H-6K's bomb-bay door; the y20 entry builds it.
* **Scale, two exceptions (owner's decision)**: the Mi-17 and the H-6K follow EA's size, not the curve (which gave
  2.27 / 2.00: rotor 48 against EA's 91, span 67 against EA's 130). Mi-17 S 4.27: main rotor 91.0 units (EA's
  blades sweep ~91-97), fuselage 81 long, 108 with the rotors; H-6K S 3.90: span 130.6 (EA's 130.3), 137.7 long (EA's 121).
  The J-10C and the Y-20A stay on the curve; the J-10C is longer than EA's MiG.
* **Cameos** (v2, EA's pictures): the J-10C entry draws EA's MiG flight (`Copies`, three jets); the Mi-17 entry
  uses match keys set by hand on EA's Helix picture (`-CameoFit` lands the body on the painted rotor blur),
  `FitSolid` (framed by the airframe, not the blur disc), `Grade = 1.0` (EA's tone), `Erase` for the painted rotor
  blur, the tail tip and the far wheel, and `Hide = 'BOMBWING'` (the outriggers show only with the napalm
  upgrade). The Mi-17's olive reads a bright
  yellow-green at 60x48.

### What the MiG is made of (J-10C Vigorous Dragon)

* `NVMig` (base, `Boss_`, `Infa_`, `Tank_`, `CINE_`, `ChinaJetMIGNapalmStriker`) and the Nuke general's `NVMigN`:
  `WINGTIP01/02` (contrails), sub-objects `BURNERFX01/02` (afterburner, hidden until `JETAFTERBURNER`),
  `ENGINE01/02` (lens flare, exhaust), `SMOKE01/02` (damage smoke), `WEAPONA01-04` (napalm missiles), `HOUSECOLOR01`.
  No animation. `_D`: REALLYDAMAGED and RUBBLE; `_D1`: the hulk `ChinaJetMIGHulk` (`SMOKE01-03`); `_D2`-`_D4` (the fin,
  the right ventral fin, the right canard): debris of `OCL_MIGDeathInitial` / `OCL_MIGDeathHitGround`. `NVMig_D1B` is
  commented out in the INI.
* S = 2.67 (D = 16.9 m): 45.1 x 26.0 units (EA's MiG 33.0 x 23.2), scaled about the nozzle exit on the `BURNERFX`
  bones. EA's MiG has in effect one engine position (`BURNERFX01/02` y +-0.74), so both flames hang inside the
  J-10C's single nozzle, as on the F-35. The contrail bones sit on the delta's trailing edge 0.5 m inboard of the
  tips; `WEAPONA01-04` are four missiles on twin rails under one inner pylon per side.
* Nuke general's J-10C: the same airframe in its own darker paint (`RM_J10CN`), same cameo.
* A little chunkier than real (thicker wings and fin, bigger canards).

### What the Helix is made of (Mi-17)

The Helix was first drawn as a Z-8 (the Chinese Super Frelon); the owner then chose the Mi-8 family ("als chinese
heli kunnen we beter de MI-8 pakken"): the PLA flies Mi-171s and Mi-17s. Same rules as the Z-8: EA's size, EA's
bones, every variant and add-on, rotors on our own animation.

* `NVHelix` (`W3DOverlordAircraftDraw`; base, `Boss_`, `Infa_`, `Nuke_`, `Tank_`): default and MOVING
  `NVHELIX.NVHELIX` LOOP, `SMOKE01/02` exhaust; REALLYDAMAGED and RUBBLE `NVHELIX_D` with `NVHELIX_D.NVHELIX_D`;
  RUBBLE SPECIAL_DAMAGED (the wreck burning for about a second) `NVHELIX_D` with the default loop copied in (see
  above). `Muzzle03` / `TurretFX03`: the nose gun. Sub-object `BombWing` hidden until `Upgrade_HelixNapalmBomb`
  (the armed Mi-8's outriggers, bombs from `WEAPONA01/02`). `_D2`: the crashed hull `HelixRubbleHull` (bone `HULL`);
  `_PROP`: the flying rotor `HelixBlades` (its own loop). Add-ons (separate objects on `CHASSISBONE`): `_G`/`_GD`
  chin turret with twin six-barrel gattlings (`TURRET01`, `TURRETEL`, `BARREL01/02` spun by our `NVHELIX_G`),
  `_S`/`_SD` loudspeaker posts beside the cabin with blinking red beacons (`REDLIGHT05/06`), `_B`/`_BD` armoured
  compartments with firing slits on both cabin sides (`BUNKER01`).
* The Mi-17 as modelled (Mi-8MTV / Mi-171): five-blade main rotor turning clockwise seen from above, three-blade tail
  rotor on the LEFT of the pylon (the Mi-17's side), twin engines over the cabin with the round dust filters in front
  of the intakes and the exhausts turned out to the sides, the oil-cooler fan intake behind the gearbox, an IR jammer
  pot, round cabin windows, the sliding door at the left front, clamshell doors under the boom, external fuel tanks on
  both sides (the heater ahead of the right one), tripod main gear, twin nose wheels, flare dispensers on the boom.
  The napalm upgrade gives it the armed versions' outriggers: a rocket pod inboard and the napalm canister on
  `WEAPONA01/02` outboard. The gun sits in a ball in the lower nose glazing (the Mi-8's nose gun position).
* EA's Helix is coaxial (`PROPELLER01` lower hub, `PROPELLER02` upper). Our `NVHELIX` / `NVHELIX_D` (16 frames) carry
  the child bone `NVHELIX_PROPS01` (rotor head and blades) onto the Mi-17's mast (tilted 4.5 degrees forward) and
  turn it about the mast (one turn per 16 frames, clockwise from above), and carry the child bone `NVHELIX_PROPS02`
  (tail rotor) to the hub on the left of the pylon, turned sideways, spinning twice per loop; `SMOKE01/02` go to the
  two exhausts. `PROPELLER01/02` themselves are never animated and carry no mesh: the logic
  (HelicopterSlowDeathBehavior) spawns the flying blades at `BladeBoneName = Propeller01`'s frame-0 position, so
  moving that bone desyncs against players without the mod (the cross-played replay check caught it). A tool that plays no animation shows the
  rotor head on EA's hub; render.py and cameo.py apply frame 0, and in the game the loop plays.
* **Rotor blur, as EA's**: EA's Helix draws its blades as wide translucent sectors (`NVHELIX_PROPS01/02`,
  `AVComanche_p.tga`, alpha blended, no depth write). Ours the same: the meshes `NVHELIX_PROPS01` (five sectors,
  34 degrees of smear behind each blade) and `NVHELIX_PROPS02` (three, 52 degrees) on the rotor bones, kind `blur`
  (w3dwrite: EA's shader), texture `RM_Mi17Blur` (helix.py `blur_texture`: the blade's dark core at the leading
  edge, the smear fading behind it, the yellow and white tip band as a ring; DXT5, `dds.save_dxt5`: the engine's
  DDS loader reads only DXT1-5). The rotor heads and the tail hub stay solid; the damaged model's blur lacks the
  broken blade. The flying broken rotor (`NVHELIX_PROP`) keeps solid blades.
* S = 4.27, EA's size by the owner's decision (the curve gives 2.27 for D = 25.3 m, rotors turning): main rotor
  21.3 m = 91.0 units (EA's ~91), fuselage 81 units, 108 overall with the rotors. The rotor axis is at game x +3.0
  (EA's hub -0.75) and the cockpit is stretched 1.08x ahead of the cockpit bulkhead, so the nose reaches EA's gun
  bones (minigun x 27.1, gattling turret x 25.7). The outrigger tips (`WEAPONA`, 2.9 m behind the mast) sit just
  behind the main gear, the speaker posts just ahead of it, the bunker compartments over the fuel tanks.
* Paint: PLA olive with soft dark green-brown blotches, then the shared weathering standard (`weather.py`, aircraft
  settings): painted light, AO in the recesses, outlines, worn edges and chips, grime and short streaks. Decals: star and bars on the boom, nose
  number "17", fictional serial "G-1717", yellow boom band, red/white tail rotor.
* The rotor debris `HelixBlades` is labelled `OBJECT:Comanche` and the hulk `OBJECT:ComancheHull` (shared with the
  USA helicopters): both labels stay.

### What the Cargo plane is made of (Y-20A Kunpeng)

* `NVCargoPln` (ChinaJetCargoPlane, `Infa_`, `Nuke_`, `Tank_`; paradrops, cluster mines, EMP pulse, reinforcement-pad
  drops): `NVCargoPln.NVCargoPln` LOOP; `_D` in DAMAGED / REALLYDAMAGED (MANUAL frame 0); `_D1` in RUBBLE (plays the
  default loop by pivot index). A second draw module always draws `NVCargoPln_A2`, the ramp (`DOOR01`, hinge x -20.6):
  MANUAL frame 0 closed, ONCE on `DOOR_1_OPENING`, ONCE_BACKWARDS on `DOOR_1_CLOSING`. `_D2`-`_D6` are used by nothing.
* Our `NVCARGOPLN` / `_D` (31 frames): `PROPELLER01-04` carry the four D-30KP-2 fan faces (spinner and fan disc,
  turning) and are moved from EA's propeller places to our fans, so the black engine trails start in the nacelles;
  `WINGTIP01/02` go to our wingtips (+-39.8, EA's +-55), `SMOKE01/03/04` onto our wing and skin; nav lights blink by
  visibility channels with EA's timing (wingtip strobe frames 0-2, beacons dark 15-17). `NVCARGOPLN_A2`: the ramp
  swings 45 degrees down (EA's 70).
* S = 1.77 (D = 47.0 m): 84 x 79.7 units (EA's 96 x 110). The ramp hinge is at its real station; the ramp is a little
  narrower than the real one (+-1.65 m) so it also fits under the H-6K as its bay door.
* The name stays "Cargo Plane"; no cameo (no button or portrait).

### What the Carpet bomber is made of (H-6K)

* `NVCBomber` (ChinaJetCarpetBomber, the carpet-bomb power of China and the Nuke general; `IGNORED_IN_GUI`): no
  animation; `_D` (DAMAGED / REALLYDAMAGED) with `NVCBomber_D.NVCBomber_D` MANUAL frame 0 (EA's file has none: ours);
  `_D1` in RUBBLE (our hulk with the outer wings gone). A second draw module draws `NVCargoPln_A2` (the Y-20's ramp)
  as the bomb-bay door; our bay fairing (`DOOR01`/`DOOR02`) sits just inside it, black where the panel opens. The
  bombs leave from `WEAPONA01` over the bay. `_D2`-`_D4` are used by nothing.
* S = 3.90, EA's size by the owner's decision (the curve gives 2.00 for D = 34.8 m): span +-65.3 (EA's +-65),
  radome tip x +60.0, tail -77.7 (EA's +52.6 / -68.6). The ramp (10.6 units, 2.7 m here) hinges on station 20.7, just
  behind the wing root between the jet pipes; the Y-20's ramp file is unchanged. A Tu-16
  airframe with the H-6K's solid radome, the enlarged D-30KP-2 intakes, no gun turrets, six underwing pylons with
  cruise missiles, main-gear pods behind the wing.
* The healthy bomber plays no animation, so its engine trails (`ENGINE01-04`, y +-20.7 / +-40) and contrails
  (`WINGTIP01/02`, y +-65) start at EA's positions. At EA's size the contrail bones sit at our wingtips' span, 1.6 m
  ahead of the tip and 0.6 m above it (close to the tip); the engine-trail bones stay off the airframe, 2.6-3 m ahead
  of and ~1 m under the wing between the pylons, not at our two nozzles: not fixable inside the bone rules (accepted). Our `NVCBOMBER_D` carries them into the two nozzles and to the wingtips in the damaged states,
  and `SMOKE01` onto the right wing.

## Infantry: USA and China (skinned on EA's skeletons)

Every USA and China infantry model (and the generals' copies, which use the same files) gets a modern soldier behind
Real-units; GLA stays EA's. Names and descriptions stay EA's (no `RealName`).

| EA unit | Becomes | Files (EA skeleton) | Triangles | Team colour |
|---|---|---|---|---|
| Ranger (also the campaign's Chinese Agent) | US Army rifleman, OCP, ECH, XM7 | `airngr_skn`, `airngr_f_skn` | 2626 | plate carrier, shoulder patch |
| Missile Defender | Javelin gunner | `nithnt_skn` | ~2700 | plate carrier, shoulder patch |
| Pathfinder | sniper, boonie, ghillie veil, Mk22 MRAD | `aipfdr_skn` (ZH's) | ~2400 | chest rig, shoulder patch |
| Pilot | USAF aircrew, flight suit, HGU-55/P | `airplt_skn` | ~2000 | survival vest, visor housing |
| Colonel Burton | Special Forces operator, M4A1, knife, charges | `aihero_skn` | ~2800 | plate carrier, shoulder patch |
| Red Guard | PLA rifleman, Type 07, QGF-03, QBZ-191 + bayonet | `nicnsc_skn`, `nicnsc_f_skn` | 2378 | vest, helmet band |
| Tank Hunter | PLA AT gunner, PF-98 | `nimsst_skn` | ~2500 | vest, helmet band |
| Hacker | PLA cyber operator: field terminal, satcom panel, mast | `nihckr_skn` | 2090 | vest, cap band |
| Black Lotus | special operations officer, ponytail, case + uplink dish | `nihero_skn` | 2146 | plate carrier |
| Mini-gunner (Infantry general) | PLA heavy gunner, six-barrel microgun | `nicnsci_skn` | ~2500 | vest, helmet band |

**How it works.** An EA infantry model is one skinned mesh (`<X>_SKN.w3d`) whose HLOD names a separate skeleton
(`<X>_SKL.w3d`); all animations are `<X>_SKL.<anim>`. Our `<X>_SKN.w3d` is a new skin on the same skeleton name, so
every EA animation (walk, fire, die, garrison, flag raising, hacking) drives it unchanged, and EA's skeletons and
animations are not shipped. Like EA's, each vertex follows one bone (rigid skinning; `meshgeometry.cpp`). Props that
EA animates on their own bones (the Hacker's case, lid, antenna and satcom, Black Lotus' case and dish, Burton's
knife and charges, the Pilot's radio, the Missile Defender's pack) are built on those bones; EA hides a prop by
sinking its bone thousands of units underground, which hides ours too.

* `w3dskin.py`: reads skeletons, skins and animations (classic and timecoded), poses them, writes a skin W3D
  (vertices in bone space at the bind pose, `0x0E` influences, EA's skin shader). `infrender.py`: renders skins posed
  by any animation frame, with the ZHCA team colour (preview sheets; `bonecheck.py` also checks skins: same
  skeleton, every influence and sub-object on an existing bone, the muzzle flash kept).
* `models/soldier.py` (rig from EA's bind pose, body builder with bone contexts), `kit.py` (helmets, caps, hair,
  carriers, weapons, props), `infantry.py` (build, bake, paint, write every model of a unit), `infantry_paint.py`
  (camo patterns, the painted Generals light), `inf_common.py` (US / PLA palettes), `inf_<unit>.py` per unit.
* **Texture:** one 256 x 256 `ZHCA_RM_<unit>.tga`, 32-bit, uncompressed (the engine recolours ZHC textures only then):
  the alpha is the team mask (`colour = a * team + (1 - a) * paint`, `a = 1 - alpha`). Painted like EA's: soft top
  light (half-Lambert plus the sun's cast shadows), AO, saturated, faces lifted. More texels for faces and team parts.
* **Weapons** are scaled to reach EA's `MUZZLE01` (at most 1.3x real size, as EA's are oversized too); the muzzle
  flash is our own quads on EA's texture.
* **Cameos stay EA's** (the owner's choice): EA's infantry portraits and buttons are photographs; the HD textures
  upscale them like every EA texture (mod/hdtex).
* Sizes: ~2000-2900 triangles per soldier against EA's 150-250 (a screen of 100 soldiers is ~250k triangles).
* **Sync check:** `synccheck.ps1` records an all-AI skirmish with Real-units on and with it off (the stress test
  spawns the ten infantry units), then plays each replay back headless both ways; all four must exit 0.
