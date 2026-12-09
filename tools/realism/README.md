# Realism mod: generated unit models

A "realism" look for Zero Hour units, made **from scratch by scripts**: the USA **Paladin** is drawn as an
**M1A2 SEPv3 Abrams** with the Trophy protection system, the USA **Crusader** as a **Leopard 2A6**, and the USA
**Aurora** bomber as an **F-16C Fighting Falcon** (Block 50/52). (The Abrams started on the Crusader; it moved to
the Paladin, the bigger tank, when the Leopard 2 came.) Only the look changes. INI files, bones,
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
powershell -ExecutionPolicy Bypass -File tools\realism\build.ps1 -Units f16 -Out %USERPROFILE%\GeneralsBuild\realism-f16 -Render
```

The release builds it too: `mod\release-full.ps1` runs `build.ps1 -IfChanged` (it only bakes again when a script
in `tools\realism` changed: `realism-source.txt` in the output holds their hash) and `mod\pack.ps1` copies
`zh-content-realism.pak` next to `generals.exe` (`-RealismDir`, `-NoRealism`; a warning when it is missing or
older than the scripts). From there it goes the way of every content pak: next to the exe on W:\ and to the
GitHub release "content" with `-Publish`. `-Units abrams,f16` (the table `$allUnits`, default all) builds some units only (for trying; such a build
is not stamped as the release's).

Needs Blender 4.2 LTS, the OpenSAGE W3D plugin and Python 3.12 under `%USERPROFILE%\GeneralsBuild\tools`,
and a Zero Hour install (found through Steam, or pass `-SteamDir`). Blender bakes with Cycles on the
**CPU** at below-normal priority, so the GPU and the desktop stay free. A run takes about 10 minutes
at `-Size 2048`.

Output goes to `%USERPROFILE%\GeneralsBuild\realism`:

| file | use |
|---|---|
| `out\Art\W3D\*.w3d`, `out\Art\Textures\RM_*.dds` | the loose files (`avpaladin*`, `avleopard*`, `avaurora*`) |
| `RealismMod.big` | a normal Zero Hour install: put it in the game folder, start with `-realUnits` |
| `zh-content-realism.pak` | the one-file `generals.exe`: `mod\pack.ps1` puts it next to the exe |
| `renders\<unit>_*.png` | turntable renders of the exported files (`-Render`) |
| `realunits\` | names, image INI and cameos: `Data\ZHO\RealUnitNames.txt`, `Data\INI\MappedImages\HandCreated\RM_Cameos.ini`, `Art\Textures\RM_Cameo_*.tga`, `cameo-preview\*.png`, `realunits-report.txt` |
| `out\build-report.txt`, `out\preview\abrams.blend` | triangle counts; the scene, for inspection (the Abrams) |
| `out\build-report-leopard2.txt`, `out\preview-leopard2\` | the same for the Leopard 2 |
| `out\build-report-f16.txt`, `out\preview-f16\` | the same for the F-16 (`f16.blend`, texture PNGs, `bake.npz`) |

## Real names and cameos

With Real-units on, each realism unit also shows its **real name** (build-button tooltip, selected unit, the general's
promotion button: `OBJECT:Paladin` -> "M1A2 Abrams") and a **new cameo** rendered from the new model (build button,
selection portrait, promotion button). The descriptions stay the original's: the units work the same. Off, nothing of
this is loaded (it all lives in the realism pak).

* **Names**: the pak carries `Data\ZHO\RealUnitNames.txt` (`LABEL = text`, UTF-8). The engine (`GameText.cpp`,
  `applyRealUnitNames`, only when `zhoRealUnits()`) replaces the text of those labels after loading the string table,
  for every language (real names are the same everywhere). Labels keep their hotkey: "&Paladin" becomes
  "M1A2 Abrams (&P)" (or the `&` goes before the same letter if the new name has it). `game.log`:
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
  buys. A label or image that another object also uses stops the build with an error.
* **Adding a unit** is one entry in `build.ps1`'s `$allUnits` (with its model script): `RealName = 'HMMWV'` and
  `Cameo = @{ Name = 'Hmmwv'; Kind = 'ground'; Yaw = -50 }`. Camera keys (cameo.py): `Kind` ground|air, `Yaw`
  (0 = its front, 90 = its left side), `Pitch`, `Lens`, `Fill` (unit width over frame width, > 1 crops, e.g. a long
  gun), `ButtonFill`, `X`/`Y` (where the unit's middle goes), `Bank`/`Climb` (aircraft), `Sun`, `SunHeight`, `Team`.
  Optional `Templates` (more templates) and `Labels` (`@{ 'OBJECT:X' = 'text' }`, `$null` keeps one). A model other
  than the first that has its own image (the Superweapon Aurora's `AVAuroraSW`) gets its own texture
  (`RM_Cameo_F16SW`).
* **In-game check**: `cameoshots.ps1 -Pak <pak> -Out <dir> -Exe <generals.exe> [-Building AmericaAirfield]
  [-Hover 494,638] [-RealUnits 0]` plays a background skirmish where the local player is a USA side that sits still
  (engine test switch `ZHO_AUTOSKIRMISH_PLAYER`, `-background` only), the stress spawn puts the building in front of
  each command centre, and the scene hook selects the local one (`WM_APP + 0x5A1`, cmd 6). At 1280 x 720 the first
  build button is at 494,638, the next ones 54 pixels further right.
* **Trying cameos without baking again**: `build.ps1 -Out <dir> -CameosOnly` takes the models already in
  `<dir>\out` and redoes names, cameos and packs (about 2 minutes); look at `realunits\cameo-preview`.

## Files

| file | what it does |
|---|---|
| `models\abrams.py` | the Abrams: geometry, UVs, bakes, the five W3D files of the Paladin |
| `models\leopard2.py` | the Leopard 2A6: geometry, UVs, bakes, the five W3D files of the Crusader |
| `models\leopard2_paint.py` | the Leopard's textures (abrams_paint's canvas and helpers): German three-tone camouflage, crosses, damage |
| `models\abrams_paint.py` | the Abrams' textures from the bakes (numpy): light, panel lines, bolts, stencils, grime, damage |
| `models\f16.py` | the F-16: geometry, UVs, bakes, the five W3D files of the Aurora |
| `models\f16_paint.py` | the F-16's textures (uses `abrams_paint`'s canvas and drawing helpers): two-tone grey, markings, damage |
| `rmlib.py` | Blender helpers: primitives (loft, prism, tube, ...), atlas unwrap, CPU bake (AO, edge and height masks), export |
| `w3dwrite.py` | W3D writer: hierarchy, meshes, HLOD; copies the original bone table exactly |
| `w3d.py` | W3D reader (`python w3d.py file.w3d` prints bones and meshes) |
| `dds.py` | DXT1 encoder with a full mip chain (numpy) |
| `bigtool.py` | BIG archive list, extract and pack |
| `bonecheck.py` | compares bones of original and new files (name, parent, position, rotation; tolerance 0.001) |
| `render.py` | imports a W3D with the OpenSAGE plugin and renders turntable angles |
| `showcase.ps1` | in-game comparison shots: plays a replay with and without the pak, in the background |
| `stillshots.ps1` | in-game shots of a unit standing still from 5 sides, at RTS distance and zoomed in, with and without the pak |
| `realunits.py` | names and images of a unit: finds its object templates, labels and cameo images in EA's INI, writes the name file, the MappedImage INI and the cameo jobs |
| `cameo.py` | renders the cameos (build button and selection portrait) from the new W3D files in Blender |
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
* **Trophy**: four radar panels (front cheek sides, rear bustle corners) and a launcher on each turret side, and a
  third launcher on a braced mast at the fixed `LASER` bone (its own mesh `LASER` on that bone, as the original's
  laser emitter), so the beam leaves from a launcher.
* **Team colour**: `HOUSECOLOR03` (chassis) = the skirt boards, `HOUSECOLOR01` and `HOUSECOLOR01B` (on the
  turret's `HOUSECOLOR01` bone) = the turret markings and the bustle tarp, bedrolls and CROWS panel, `HOUSECOLOR02`
  (barrel) = the band on the thermal sleeve.
* **Triangles**: `avpaladin` 6284, `avpaladin_d` 6256, `avpaladin_d1` 3928, `avpaladin_d2` 1804, `avpaladin_d3` 456.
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
range and a gradient map through their three tones. `python models\abrams_paint.py <out>\preview\bake.npz <dir>`
paints from saved bakes, for tuning without baking again.

## Notes

* **Scale**: built in metres from the turret ring and scaled so the gun meets the fixed muzzle bone (moving the
  bone would change gameplay visuals: the shot origin). The Abrams on the Paladin: 4.8 game units per metre.
* **Exporter**: the models are written by our own `w3dwrite.py`, not the OpenSAGE exporter. That way
  the bone table (names, order, parents, transforms) is copied byte for byte from the original and the
  vertex-material/shader flags for team colour and scrolling treads are exactly what the engine expects.
  The OpenSAGE plugin is only used to **import** for the renders.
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

## What the Aurora is made of (findings, F-16)

* Model `AVAurora` (`W3DModelDraw`) for `AmericaJetAurora`, `AirF_`, `Lazr_` and `Boss_`; `SupW_AmericaJetAurora`
  uses `AVAuroraSW` / `AVAuroraSW_D` (only in Zero Hour's `W3DZH.big`, so `build.ps1` extracts from `W3D.big` and
  `W3DZH.big`). `AVAurora_D`: REALLYDAMAGED; `AVAurora_D1`: RUBBLE and the hulk (`AmericaJetAuroraHulk`, also for
  SupW_). `AVAuroraAG(_D)` and `AVAurora_D2-D4` are in the archives but no INI uses them: not replaced. There is no
  afterburner or supersonic model swap: JETAFTERBURNER shows the sub-objects `BurnerFX03/04`.
* 12 bones: `ROOTTRANSFORM`, `MESH01` (rotated: the original mesh is authored in a turned frame), `SMOKE01/02`
  (damage smoke), `ENGINE01/02` (lens flares, x = -12.5), `HOUSECOLOR01`, `WEAPONA01` (bomb release, x = 9.4),
  `BURNERFX03/04` (x = -17.9), `WINGTIP01/02` (contrails, x = -7.5, y = +-16.4). `_D1` has 8: no `HOUSECOLOR01`,
  no burners and no `WINGTIP01` (its left wing is gone). Forward is +x as for every unit.
* The original: 199 triangles (SW 243), 41.2 x 33.4 x 7.3 game units, x from -19.2 to 22.0, z from -2.3 to 5.0.
  It also has a `WEAPONA01` box mesh and an oriented `PICKBOX` (no collision flags) in its HLOD; the engine uses
  neither (selection goes by the INI geometry), so the F-16 leaves them out, like the Abrams.
* **Team colour**: one mesh `HOUSECOLOR01` with `Housecolor.tga` (tail stripes, wing patches, nose). The F-16's
  `HOUSECOLOR01` mesh (on that bone) is real geometry, not a decal: the outer wing panels with the launcher rail roots,
  the fin cap with its antenna fairing and the stabiliser tips. No coplanar overlays, so nothing flickers.

### The F-16C

* **Scale**: 2.8 game units per metre, built in metres from the nose tip. The jet is then as long as the Aurora
  (42 units with the pitot; real 15.0 m), the nose where the Aurora's nose was, the wingtip AIM-9s under the contrail
  bones' x. Span 27.9 units over the missiles (real 9.96 m) against the Aurora's broader 33.4: the contrail bones sit
  about 1 m outside the missile tips. The engine axis is at z = 1.0 (the Aurora's engines at 0.84); the lowest point
  (intake lip) is at -2.8, the Aurora's at -2.3. The afterburner flames are our own crossed quads behind our nozzle
  (x = -19.5), hung on the original BURNERFX bones; the lens-flare bones stay over the rear fuselage.
* **Parts**: lofted fuselage (superellipse sections), chin intake with lip and dark duct, strakes, gold-tinted bubble
  canopy with the seat and helmet painted in, dorsal fairing, fin with drag-chute housing, all-moving stabilisers
  (10 degree anhedral), canted ventral fins, tail booms, nozzle petals. Bomber load-out: four Mk 84 (stations 3, 4,
  6, 7) with sway braces, AIM-120 on 2/8, AIM-9 on the wingtips, Sniper and HTS pods on the intake cheeks. The
  Superweapon general's jets (`AVAuroraSW`) carry thermobaric bombs inboard (other paint, same shapes).
* **Triangles**: `avaurora` 6084 (6068 airframe + 16 afterburner), `avaurora_d` 5154, `avaurora_d1` 3074,
  `avaurorasw` 6084, `avaurorasw_d` 5154.
* **Paint** (`f16_paint.py`): the Abrams' method (sun, AO and short AO bakes, tone match, painted lines with a lit
  edge, rivet rows, grime) with the USAF "Hill Gray II" scheme: FS 36118 on the spine, strakes and inner upper wing
  with soft-sprayed edges, FS 36270 elsewhere, both as three-tone ramps kept light like Zero Hour's own aircraft.
  Low-vis markings (SW tail code and serial, star-and-bar on the intakes and wings), formation lights, darker leading
  edges, refuelling receptacle, gun port soot, heat-tinted nozzle, olive Mk 84 with yellow bands, white missiles.
* **Damage**: `_D` is scorched and has lost its right stabiliser, the left AIM-9, a Mk 84 and the right AIM-120;
  `_D1` (hulk) is burnt out, without canopy, stores and left wing (the original hulk also loses its left wing).
* **In-game shots**: no AI owns an Aurora at the start, so the engine's stress spawn got a test switch:
  `ZHO_STRESS_UNITS=<template>[,...]` (read only with `-background`) replaces its unit lists
  (`GameLogicDispatch.cpp`, `doStressSpawn`); `stillshots.ps1 -StressUnits AmericaJetAurora -Unit AmericaJetAurora
  -Label f16` uses it. The jet spawns in front of each command centre and is paused 4 frames later, before it moves.
  `overview.py <shot dir> f16 overview.png --name F-16C` makes the grid.
