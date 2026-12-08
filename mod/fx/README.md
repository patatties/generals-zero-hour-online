# Explosion effects (FX quality)

Extra layers on Zero Hour's explosions: a short flash, a turbulent fireball, a shockwave ring on the ground,
a dust ring that rolls outward, embers and debris that arc down under gravity, a light pulse, and (Ultra) a
smoke column that keeps rising and drifting for a few seconds. EA's own effects stay as they are; ours are
added on top.

Everything here is visual and client side. FXLists only make sound, particles, light and camera shake, and
they already differ per player (the shroud decides what each player sees), so nothing here reaches the
lockstep simulation. Every player loads the same INI files whatever quality they chose, so the INI CRC in the
lobby stays the same too.

## The setting

`Options.ini` key `FXQuality` (the pre-launcher shows it under Display):

| value     | what plays                                                                 |
|-----------|----------------------------------------------------------------------------|
| `Classic` | EA's effects only, and EA's camera shake, exactly as before               |
| `High`    | + our layers (default when the key is missing)                             |
| `Ultra`   | + smoke columns and extra embers over destroyed buildings                  |

Env `ZHO_FX_QUALITY=0|1|2` overrides it (tests). Under load our layers go first: near the particle cap
(65% drops one level, 85% two) or when the dynamic LOD falls below High, so EA's effects keep their particles
in an 8-player late game.

Camera shake (High and Ultra): a smooth falloff with distance, and shakes that pile up saturate softly, so a
barrage of small hits does not hammer the view while one big blast still does.

## Files

- `Data/INI/FXList/ZHO_Explosions.ini`: `FXListExtend <EA FXList> HIGH|ULTRA` blocks (engine: FXList.cpp).
  An extend block adds nuggets to an existing FXList; it does not copy or change EA's definition.
- `Data/INI/ParticleSystem/ZHO_Explosions.ini`: our particle systems (`ZHO_*`), all new.
- `make-textures.ps1`: generates the particle textures `Art\Textures\ZHOfx_*.tga` from noise (our own art,
  no EA textures used). `mod/pack.ps1` runs it and packs everything with the mod files (update pak too).

Higher resolution versions of EA's own FX textures are the HD texture work's job, not this folder's.

## Testing

`ZHO_FX_DEMO=<FXList>[,<FXList>...][@<frames>]` plays those FXLists where the camera looks, one after another
every `<frames>` client frames, so a background run can screenshot explosions without a battle:

```powershell
$env:ZHO_FX_QUALITY='2'; $env:ZHO_FX_DEMO='FX_GenericTankDeathExplosion,FX_StructureMediumDeath@90'
.\mod\test\zh.ps1 start -Exe <dist>\generals.exe -GameArgs '-xres 1280 -yres 720 -replay test.rep -ignoreReplaySyncErrors'
.\mod\test\zh.ps1 shot -Out fx.png -Run <game pid>
```
