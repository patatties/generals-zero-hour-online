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
| `out\build-report.txt`, `out\preview\abrams.blend` | triangle counts; the scene, for inspection (the Abrams) |
| `out\build-report-leopard2.txt`, `out\preview-leopard2\` | the same for the Leopard 2 |
| `out\build-report-f16.txt`, `out\preview-f16\` | the same for the F-16 (`f16.blend`, texture PNGs, `bake.npz`) |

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
  parts); style 2: a light green base with big soft brown and a few black blotches, a generic Bundeswehr cross on the
  hull rear and an armour tactical sign, and (a USA unit here) the USA emblem on the turret sides. Team colour (style
  2): a stripe along the whole skirt `HOUSECOLOR02` (each board in its panel's face group, so `_D` drops the boards
  with the panels), a band along the turret sides and bustle bins plus a roof stripe `03`, tarp `04`, the last
  0.95 m of the gun `05` (as EA's Crusader). `_D` drops skirt panels 12 and 23, the hulk 11, 12, 20, 22, 23.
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
* **Team colour** (style 2): `HOUSECOLOR03` (chassis) = a stripe along the whole skirt (boards in the panels' face
  groups: `_D` drops them with panels 13 and 21), `HOUSECOLOR01` (turret) = a band along the top of both turret sides
  and a stripe across the roof, `HOUSECOLOR01B` = the bustle tarp, bedrolls and CROWS panel, `HOUSECOLOR02` (barrel)
  = the last 0.95 m of the gun. The USA emblem sits on the turret sides under the band.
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

## Style 2: the shared style (`models\style.py`)

Peter's verdict on the first tanks next to the original Paladins: the originals are more comic-like, lighter, and
their team colours are much clearer. For every unit: "clearly recognisable as the real vehicle, but also clearly over
the top, comic-like, and in line with the normal Generals units", "with clearly many decals and colour stripes, like
the original Generals designs; not too much, it must look vanilla". `models\style.py` is that style in one place
(numpy only; it imports just the generic helpers of `abrams_paint`, so any unit can use it). Its docstring is the
manual; in short:

* **Values**: measured on `avpaladin.dds` through the model's UVs and face normals: tops median 0.90 luminance,
  sides 0.39 (Crusader 0.75 / 0.58, Aurora about 0.77 everywhere). The style tone-matches top faces and vertical
  faces **separately** (`TOP_Q`, `SIDE_Q`, per scheme), so tops are cream and sides dark; little grime (`GRIME`),
  little dust, no chipping, bold panel lines (`LINE_SCALE`) and bolts, black outlines at sharp island edges.
* **Schemes** (`SCHEMES`): `us_tan`, `nato_green/brown/black`, `pla_green/sand/brown`, `gla_sand/rust`,
  `air_grey/air_dark`; `style.scheme()` adds one. A scheme sets the hue; the luminance comes from the targets.
* **Use**: `c = style.Canvas(maps, geo)` (the old canvas with bolder lines and a colour decal layer), the unit's own
  `detail(c)`, then `return style.compose(c, variant, layers=[("us_tan", None)])`. Camouflage = weighted layers
  (`style.camo_weights`); a unit's own paint classes go in `extra=fn(c, col, shade)`.
* **Decals**: `emblem` (the USA star-in-shield, our own design: a dark shield with a light rim and bar, a white star),
  `text` (unit numbers, bumper codes; 3 x 5 block font A-Z 0-9), `chevron`, `arrow`, `no_step`, `hazard`, `small_star`,
  `tactical`, `vent`, `stripe`. Density as the originals: one big emblem per side, one or two codes or chevrons per
  face, a few stencils.
* **House colour** is geometry (meshes `HOUSECOLOR*`): big solid areas in the originals' places: a stripe along
  the whole skirt or body side, a band along the turret or cab side, the whole muzzle end of the gun (EA's Crusader:
  the last 0.9 m), a roof stripe; aircraft: fin top, outer wing panels, stabiliser tips. `style.hc_board` and
  `style.hc_band` build them with an `rmlib.Builder`; the HOUSECOLOR texture (`variant='hc'`) is light and flat, so
  the multiplied team colour reads saturated.
* The Abrams, Leopard 2 and F-16 use it (`paint()` in their paint modules; style 1 is kept as `paint_v1`). The
  Leopard keeps a Bundeswehr cross on the hull rear but carries the USA emblem and team colours (a USA unit).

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
  `HOUSECOLOR01` mesh (on that bone) is real geometry, not a decal: the outer wing panels from 3.3 m out with the
  launcher rail roots, the top of the fin from 1.55 m with its antenna fairing, and the stabilisers from 1.85 m out
  (style 2: about twice the area of before). No coplanar overlays, so nothing flickers. The USA emblem sits under the
  cockpit.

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
