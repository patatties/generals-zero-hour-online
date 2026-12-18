# China paint: what EA's China vehicles do, and what `china_style.py` copies

Owner's brief (Dec 9): the China Real-units vehicles looked "plain"; give them the style of EA's own China skins.
The pictures (EA textures, crops, renders, in-game shots) are in `%USERPROFILE%\OneDrive\Gamesdev\claude-generals\realism-share\china-skins\`
(EA's art: never in this repo).

## Measured on EA's textures

Ten China unit atlases (`nvovrlrd`, `nvbtmstr`, `nvdragon`, `nvgatttank`, `nvinferno`, `nvnukecn`, `nvloutpost`,
`nvbanshee`, `nvtcrawler`, `nvsupplytk`; 256 x 256, from `ZH_Generals\Textures.big` / `TexturesZH.big`), painted texels
only (luminance > 0.04):

| | EA China | our Batch C (`pla_green`) |
|---|---|---|
| luminance 10/25/50/75/90 % | 0.15 0.28 0.47 0.70 0.91 | 0.19 0.38 0.51 0.51 0.51 (the upper half one flat value) |
| dark / mid / light tone | (0.17 0.17 0.10) (0.48 0.50 0.35) (0.87 0.88 0.75) | (0.22 0.22 0.15) (0.46 0.44 0.32) (0.56 0.53 0.40) |
| mid-tone r : g : b | 1 : 1.03 : 0.74 (green olive) | 1 : 0.96 : 0.70 (khaki) |
| local contrast (mean abs. lum minus 3 px blur) | 0.13 - 0.17 | 0.07 - 0.08 |

Rendered with the same light (`render.py`, side view), EA's Inferno: green pixels median (0.37, 0.42, 0.30), lum
quartiles 0.27 / 0.39 / 0.48; the tops are NOT much lighter than the sides (front 3/4: 0.28 / 0.39 / 0.46). Ours had
tops up to 0.85 (pale cream).

## The look, in words

* **Green, not khaki.** A mid green olive with near-black olive shadows and pale mint-ivory highlights.
* **Every panel shaded on its own** ("pillow" panels): a light middle that falls off into a dark olive rim at each
  seam, a thin white bevel on the lit edge, black slots, grilles and vents.
* **Dirty.** Big soft dark green smudges over the whole unit with bleached pale patches between them, and dark
  runs down the sides. No sand or brown camouflage anywhere (EA's China units are all one green).
* **Tops and sides about equally light** (unlike the USA units' ivory tops over dark khaki sides).
* **Road wheels** cream rims with a dark ring and a cream hub; tracks dark with light links.
* **Decals**: plain dark red stars (no rim) on light panels, some yellow/black hazard stripes, a few white numbers;
  no Chinese characters. Team colour on separate `HOUSECOLOR*` meshes with EA's light grey `Housecolor2.tga`
  (blocks on the gun muzzle, mantlet, turret sides; ~8-12 % of the visible surface).
* "Comic but recognisably real": real shapes and details, value contrast pushed far beyond a real vehicle's.

## What `models\china_style.py` does

`china_style.compose(c, variant, blotch=0.0)` is `style.compose` with:

* scheme `pla_ea`: EA's ramp, tone targets top 0.20 / 0.30 / 0.41 / 0.52 / 0.66 and sides 0.12 / 0.21 / 0.32 /
  0.45 / 0.60 (tuned on renders against EA's Inferno, not on the texture numbers: our bakes already carry the light);
  `pla_ea_dark` for the artillery/recon blotches (`blotch=0.22`, replaces the old sand/brown camouflage);
* `shade()`: style 2's light with more grime (`GRIME` 0.55), **panel shading** (`PANEL_*`: rims along seams, slots
  and hard edges, a blur normalised per atlas island), **mottling** (`MOTTLE*`: domain-warped 3D noise, dark smudges
  and pale patches), a stronger lit bevel (`EDGE_LIFT`) and dark green **runs** (`RUNS`);
* a greenish grey dust instead of the USA sand;
* the weathering standard (`weather.py`, each unit's `WEATHER`) with olive grime and dust (`WEATHER_GRIME`,
  `WEATHER_DUST`): its own brown tones turned the green khaki (paint mid r:g:b 1 : 0.91 : 0.67; with olive
  1 : 0.99 : 0.69, EA 1 : 1.03 : 0.74). How much weathering stays the unit's own `WEATHER`.

Helpers for unit paint modules: `china_style.wheels(c, disc, best, rad)` (EA's cream road-wheel rims),
`china_style.star(c, u, v, R, where)` (EA's plain red star), `china_style.RED`. Knobs at the top of the module;
change them there, not per unit. A unit that doesn't import it paints exactly as before (`style.compose`'s new
`shade_fn` / `dust_rgb` arguments default to the old behaviour), so the USA units are unchanged.

Units on it: Dragon, Overlord (+ add-ons), Emperor, Gattling tank, Inferno, Nuke cannon, Troop crawler (+ Assault),
Listening outpost, ECM tank, Supply truck. Not on it: the Battlemaster (becomes a T-62A in another thread) and the
China dozer (becomes a forklift in another thread); both can switch by replacing their `style.compose(...)` with
`china_style.compose(c, variant)`.

Fast loop without baking: `bake.npz` in `<out>\out\preview-<unit>\` + a unit's `paint()` (numpy) + `render.py --tex`.

## EA tune (Dec 11, follow-up)

In game the first version read as a pale khaki green next to EA's own units: the game's light washes our models out
more than EA's, and the tone match fixes luminance (a darker ramp alone changes nothing). The tune:

* `VALUE` 0.78 and `SATURATION` 1.10: the body paint after the tone match, darker and a little more colourful;
* a greener `pla_ea` ramp and lower tone targets; fewer pale patches (`MOTTLE_LIGHT` 0.25);
* `BEVEL` / `BEVEL_RGB`: lit convex edges blend towards a pale mint white (EA's highlights);
* `compose(..., grey=mask)` / `GUN_RGB`: grey gun barrels as EA's (Dragon, Overlord, Emperor, Gattling, Inferno,
  Nuke cannon pass their barrel object).

Found by in-game shots against EA (`stillshots.ps1`, the same camera), not on texture numbers.
