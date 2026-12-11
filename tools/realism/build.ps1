# Builds the realism mod's models ("Real-units" in the pre-launcher) and packs them. Everything is generated from our
# scripts; EA's files are only READ, at build time, for the bone tables of the models we replace (so the game's
# turret, recoil, muzzle flash, smoke and damage bones stay identical).
#
#   powershell -ExecutionPolicy Bypass -File tools\realism\build.ps1 [-Out <dir>] [-Units abrams,...] [-Size 2048]
#           [-Samples 48] [-SteamDir <ZH install>] [-Render] [-Keep] [-Force] [-Jobs 2] [-PlanOnly]
#
# Bake cache (bakecache.py, README "Bake cache"): a unit whose inputs did not change since its last bake in
# <Out>\units\<unit> is not baked again (-Force: bake anyway). A build that stopped part way: run it again.
# -Keep -Units a,b: bake only a,b, then names, cameos, sounds and packs for EVERY unit, the others from their last
# bake (units\<unit>, or a pre-cache <Out>\out); each unit's models must be there by then.
#
# Output (outside the repo, default %USERPROFILE%\GeneralsBuild\realism):
#   out\Art\W3D\*.w3d, out\Art\Textures\RM_*.dds    the loose files
#   RealismMod.big                                  for a normal Zero Hour install (game folder); only used when
#                                                   the game runs with -realUnits or ZHO_REALISM=1
#   zh-content-realism.pak                          for the one-file generals.exe: mod\pack.ps1 puts it next to the
#                                                   exe (the launcher brings zh-content-*.pak into the profile; the
#                                                   game mounts this one only with the pre-launcher's Real-units on)
#   renders\<name>_*.png                            renders from 4 views, and sheets (-Render)
param(
    [string]$Out = (Join-Path $env:USERPROFILE 'GeneralsBuild\realism'),
    [string[]]$Units = @(),
    [int]$Size = 2048,
    [int]$Samples = 48,
    [string]$SteamDir = '',
    [switch]$Render,
    [switch]$CameosOnly,    # keep the models in -Out (out\Art\W3D, out\Art\Textures) and redo only names, cameos and packs
    [string]$Cameos = '',   # only these cameo textures (comma list, e.g. RM_Cameo_Abrams); the others are not redone
    [switch]$CameoKeys,     # with -CameosOnly: like -CameoFit without the search: only *_keys.png (the original model where the keys put it)
    [switch]$CameoFit,      # with -CameosOnly: only fit the original models to EA's portraits (cameo.py --fit only; prints the keys found,
                            # writes realunits\cameo-preview\*_keys.png / *_fit.png) and stop: to derive or check a unit's Cameo keys
    [switch]$Keep,          # -Keep -Units a,b: bake only a,b; pack EVERY unit, the others from their last bake (see above)
    [switch]$IfChanged,     # release-full.ps1: only build when the scripts changed since the last build in -Out
    [switch]$SourceHash,    # print the hash of the scripts the build depends on and stop (pack.ps1)
    [switch]$Force,         # bake every unit again, ignoring the per-unit bake cache (bakecache.py)
    [int]$Jobs = 2,         # bake this many units at once (one Blender each, below normal priority)
    [switch]$PlanOnly,      # print which units the bake cache would bake or skip, and stop
    [switch]$Local,         # bake on this machine only: no sharing with the build farm (tools\buildfarm)
    [switch]$BakeOnly       # stop after the bakes and their checks (no cameos, no packs): the build farm's unit jobs
)
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$repo = Split-Path (Split-Path $here -Parent) -Parent

# what the generated art depends on: the Python scripts and this one (not the test scripts; a different -Size or
# -Samples is not tracked)
$srcFiles = Get-ChildItem $here -Recurse -File -Include *.py, build.ps1 | Where-Object { $_.FullName -notmatch '__pycache__' } |
    Sort-Object { $_.FullName.Substring($here.Length).ToLowerInvariant() }
$srcHash = ($srcFiles | ForEach-Object { $_.FullName.Substring($here.Length).ToLowerInvariant() + ':' + (Get-FileHash $_.FullName -Algorithm SHA256).Hash }) -join "`n"
$srcHash = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($srcHash))).Replace('-', '').ToLowerInvariant()
if ($SourceHash) { return $srcHash }
$stamp = Join-Path $Out 'realism-source.txt'
if ($IfChanged -and -not $Force -and (Test-Path (Join-Path $Out 'zh-content-realism.pak')) -and (Test-Path $stamp) -and (Get-Content $stamp -Raw).Trim() -eq $srcHash) {
    "Real-units: $(Join-Path $Out 'zh-content-realism.pak') is current"
    return
}
$tools = Join-Path $env:USERPROFILE 'GeneralsBuild\tools'
$blender = Join-Path $tools 'blender-4.2.9-windows-x64\blender.exe'
$addon = Join-Path $tools 'OpenSAGE.BlenderPlugin'
$python = Join-Path $tools 'python\python.exe'
foreach ($t in $blender, $python) { if (-not (Test-Path $t)) { throw "$t not found (Blender 4.2 LTS and Python 3.12 under GeneralsBuild\tools)" } }

# The units. RealName: the unit's real name (realunits.py finds every label that names it: object DisplayName, build
# button, science; the description stays). Cameo: how cameo.py renders its build button and selection portrait from
# the new model (Name: texture RM_Cameo_<Name>; Kind ground|air, Yaw, Pitch, Lens, Fill, X, Y, Bank, Climb, Sun, Team, Hide, Extra:
# see cameo.py). Optional: Templates (more object templates than those drawing with Models), Labels (@{ label = text
# or $null }), Images (images to replace although another button uses them too). Script: blender -b --python <script> -- --orig <dir> --out <dir> --size N --samples N, writing
# <out>\Art\W3D\<models>.w3d and <out>\Art\Textures\RM_*.dds. Extract: name parts of EA's models in W3D.big / W3DZH.big (bones
# only). Models: every file that must keep the original's bones. Renders: <name> = models, one render.py run each.
# Kind = 'air': aircraft (the renders put the ground just under the model so the belly shows). KeepImages = $true: rename only
# (the unit's pictures are shared with another unit and stay EA's). Sounds: sounds.py generators (the wavs, their AudioEvent and
# Data\ZHO\RealUnitSounds.txt, which makes a weapon fire with that event; engine: WeaponStore::applyRealUnitSounds).
$allUnits = [ordered]@{
    abrams = @{     # M1A2 in desert sand (version 4, the owner's reference photo), on the Paladin
        Script  = 'models\abrams.py'
        Extract = @('art\w3d\avpaladin')
        Models  = @('avpaladin', 'avpaladin_d', 'avpaladin_d1', 'avpaladin_d2', 'avpaladin_d3')
        Renders = [ordered]@{ abrams = @('avpaladin'); abrams_damaged = @('avpaladin_d', 'avpaladin_d1') }
        RealName = 'M1A2 Abrams'
        Cameo   = @{ Name = 'Abrams'; Kind = 'ground'; Yaw = -43; Pitch = 4; X = 0.02; Y = -0.14; Fill = 0.72; Sky = -0.12; Erase = '-0.08,-0.03,0.49,0.18;-0.34,0.0,-0.16,0.22;-0.27,0.1,-0.1,0.3;-0.15,0.25,0.0,0.42;-0.05,0.38,0.12,0.5' }
    }
    leopard2 = @{   # Leopard 2A6, on the Crusader
        Script  = 'models\leopard2.py'
        Extract = @('art\w3d\avleopard')
        Models  = @('avleopard', 'avleopard_d', 'avleopard_d1', 'avleopard_d2', 'avleopard_d3')
        Renders = [ordered]@{ leopard2 = @('avleopard'); leopard2_damaged = @('avleopard_d', 'avleopard_d1') }
        RealName = 'Leopard 2A6'
        Cameo   = @{ Name = 'Leopard2'; Kind = 'ground'; Yaw = 25; Pitch = 10; X = 0.0; Y = 0.0; Fill = 0.95; Erase = '-0.5,0.1,0.5,0.46;-0.32,-0.45,0.0,0.0' }
    }
    # f16 (models\f16.py, F-16C Fighting Falcon): not built. It stood on the Aurora, then briefly on the Stealth fighter;
    # the owner keeps EA's Stealth fighter ("for recognisability"), so the F-16 is used nowhere. The scripts stay.
    hmmwv = @{   # HMMWV M1151 (with the TOW upgrade parts), on the Humvee
        Script  = 'models\hmmwv.py'
        RealName = 'HMMWV M1151'
        Templates = @('CINE_Humvee')   # the cinematic Humvee (CVHUMVEE model) shares the name label
        Cameo   = @{ Name = 'Hmmwv'; Kind = 'ground'; Yaw = 24; Pitch = -2; X = -0.01; Y = -0.13; Fill = 0.83; Hide = 'TURRETUP01,HOUSECOLOR03'; Erase = '-0.4,-0.25,-0.15,0.25;0.38,-0.5,0.5,-0.05' }
        Extract = @('art\w3d\avhummer')
        Models  = @('avhummer', 'avhummer_d', 'avhummer_d1', 'avhummer_d2', 'avhummer_d3')
        Renders = [ordered]@{ hmmwv = @('avhummer'); hmmwv_damaged = @('avhummer_d', 'avhummer_d1') }
    }
    m997 = @{    # M997 HMMWV ambulance, on the Ambulance
        Script  = 'models\m997.py'
        RealName = 'M997 Ambulance'
        Cameo   = @{ Name = 'M997'; Kind = 'ground'; Yaw = 33; Pitch = 47; X = 0.04; Y = 0.0; Fill = 0.91; Erase = '0.15,-0.3,0.5,-0.1;0.32,-0.3,0.5,0.4' }
        Extract = @('art\w3d\avambulance')
        Models  = @('avambulance', 'avambulance_d', 'avambulance_d1', 'avambulance_d2', 'avambulance_d3')
        Renders = [ordered]@{ m997 = @('avambulance'); m997_damaged = @('avambulance_d', 'avambulance_d1') }
    }
    himars = @{  # M142 HIMARS, on the Tomahawk launcher
        Script  = 'models\himars.py'
        RealName = 'M142 HIMARS'
        Cameo   = @{ Name = 'Himars'; Kind = 'ground'; Yaw = -36; Pitch = -6; X = 0.07; Y = -0.04; Fill = 0.8; Erase = '-0.5,0.04,-0.1,0.32;-0.1,0.14,0.2,0.5;0.08,0.12,0.34,0.5;0.2,0.22,0.5,0.5' }
        Extract = @('art\w3d\avtomahawk')
        Models  = @('avtomahawk', 'avtomahawk_d', 'avtomahawk_d1', 'avtomahawk_d2', 'avtomahawk_d3', 'avtomahawk_d4')
        Renders = [ordered]@{ himars = @('avtomahawk'); himars_damaged = @('avtomahawk_d', 'avtomahawk_d1') }
    }
    mshorad = @{ # M-SHORAD Stryker, on the Avenger
        Script  = 'models\mshorad.py'
        RealName = 'M-SHORAD Stryker'
        Cameo   = @{ Name = 'Mshorad'; Kind = 'ground'; Yaw = 49; Pitch = 28; X = -0.04; Y = -0.14; Fill = 0.71; Erase = '-0.5,0.1,0.2,0.5;0.25,-0.45,0.5,0.05;0.2,0.05,0.5,0.45;-0.5,-0.18,-0.2,0.12' }
        Extract = @('art\w3d\avavnger')
        Models  = @('avavnger', 'avavnger_d', 'avavnger_d1', 'avavnger_g', 'avavnger_gd')
        Renders = [ordered]@{ mshorad = @('avavnger', 'avavnger_g'); mshorad_damaged = @('avavnger_d', 'avavnger_d1') }
    }
    leonidas = @{ # Stryker with the Leonidas HPM, on the Microwave tank
        Script  = 'models\leonidas.py'
        RealName = 'Stryker Leonidas HPM'
        Cameo   = @{ Name = 'Leonidas'; Kind = 'ground'; Yaw = 52; Pitch = 44; X = 0.07; Y = -0.08; Fill = 0.62; Erase = '0.15,0.12,0.5,0.5' }
        Extract = @('art\w3d\avthundrblt')
        Models  = @('avthundrblt', 'avthundrblt_d', 'avthundrblt_d1', 'avthundrblt_d2', 'avthundrblt_d3', 'avthundrblt_d4')
        Renders = [ordered]@{ leonidas = @('avthundrblt'); leonidas_damaged = @('avthundrblt_d', 'avthundrblt_d1') }
    }
    ugv = @{     # small tracked UGV, on the Sentry drone
        Script  = 'models\ugv.py'
        RealName = 'Robotic Combat Vehicle'
        Cameo   = @{ Name = 'Ugv'; Kind = 'ground'; Yaw = -55; Pitch = 7; X = 0.12; Y = -0.01; Fill = 0.96; Texture = 0; Erase = '-0.1,0.15,0.3,0.5' }
        Extract = @('art\w3d\avsentry')
        Models  = @('avsentry', 'avsentry_d', 'avsentry_d1', 'avsentry_d2', 'avsentry_d3', 'avsentry_d4')
        Renders = [ordered]@{ ugv = @('avsentry'); ugv_damaged = @('avsentry_d', 'avsentry_d1') }
    }
    dozer = @{   # armoured D9-style dozer, on the USA Dozer
        Script  = 'models\dozer.py'
        # no RealName/Cameo: the name label OBJECT:Dozer and the cameo SNDozer are shared with the China and GLA dozers
        Extract = @('art\w3d\avconstdoz')
        Models  = @('avconstdoz_a', 'avconstdoz_ad', 'avconstdoz_d1', 'avconstdoz_d2', 'avconstdoz_d3', 'avconstdoz_d4', 'avconstdoz_d5')
        Renders = [ordered]@{ dozer = @('avconstdoz_a'); dozer_damaged = @('avconstdoz_ad', 'avconstdoz_d1') }
    }
    f22 = @{     # F-22A Raptor, on the Raptor and the Airforce general's King Raptor
        Script  = 'models\f22.py'
        Kind    = 'air'          # renders: the ground just under the model (render.py --ground auto)
        RealName = 'F-22A Raptor'
        Images  = @('SACRaptor')   # the carrier's launch button (Command_AircraftCarrierFire) shows the Raptor too
        Templates = @('AmericaJetAircraftCarrierRaptor')   # the carrier's Raptor (model PSCarRapt) shares name and images
        Labels  = @{ 'OBJECT:Raptor' = 'F-22A Raptor' }      # also the DisplayName of AvalancheSound (an invisible sound object)
        Cameo   = @{ Name = 'F22'; Kind = 'air'; Yaw = 0; Pitch = 4; Bank = 0; Climb = 0; X = 0.0; Y = 0.0; Fill = 0.85; Grade = 0.9; Views = @{ avraptorag = @{ Yaw = 80; Pitch = 20; Bank = -30; Climb = -5; X = -0.04; Y = 0.02; Fill = 0.82; Grade = 0.5; Erase = '0.2,-0.5,0.5,-0.15' } } }
        Extract = @('art\w3d\avraptor')
        Models  = @('avraptor', 'avraptor_d', 'avraptor_d1', 'avraptor_d1b', 'avraptor_d2', 'avraptor_d3', 'avraptor_d4', 'avraptorag', 'avraptorag_d')
        Renders = [ordered]@{ f22 = @('avraptor', 'avraptorag'); f22_damaged = @('avraptor_d', 'avraptor_d1b', 'avraptor_d1') }
    }
    f35 = @{     # F-35A Lightning II, on the Aurora and the Superweapon general's Alpha Aurora (until the jet swap it
                 # stood on the Stealth fighter)
        Script  = 'models\f35.py'
        Kind    = 'air'          # renders: the ground just under the model (render.py --ground auto)
        RealName = 'F-35A Lightning II'
        Cameo   = @{ Name = 'F35'; Kind = 'air'; Yaw = 39; Pitch = 18; Bank = 26; Climb = -10; X = 0.06; Y = -0.01; Fill = 0.62; Erase = '-0.45,-0.45,0.05,0.12;0.0,0.05,0.5,0.45;-0.35,0.05,0.05,0.3'; Views = @{ avaurorasw = @{ Yaw = 102; Pitch = 21; Bank = 20; Climb = 6; X = 0.02; Y = 0.14; Fill = 0.49; Erase = '-0.3,-0.2,0.35,0.3;0.05,0.2,0.4,0.5' } } }   # keys of EA's Aurora picture; avaurorasw: the Alpha Aurora's (RM_Cameo_F35SW)
        Extract = @('art\w3d\avaurora')
        Models  = @('avaurora', 'avaurora_d', 'avaurora_d1', 'avaurorasw', 'avaurorasw_d')   # AG and _d2-_d4 are used by nothing
        Renders = [ordered]@{ f35 = @('avaurora', 'avaurorasw'); f35_damaged = @('avaurora_d', 'avaurora_d1', 'avaurorasw_d') }
    }
    apache = @{  # AH-64E Apache, on the Comanche
        Script  = 'models\apache.py'
        Kind    = 'air'          # renders: the ground just under the model (render.py --ground auto)
        RealName = 'AH-64E Apache'
        # OBJECT:Comanche is also the name of the rotor debris objects (ComancheBlades, HelixBlades: never shown);
        # OBJECT:ComancheHull is shared with the Chinook's and Helix's hulls: keep it
        Labels  = @{ 'OBJECT:Comanche' = 'AH-64E Apache'; 'OBJECT:ComancheHull' = $null }
        Cameo   = @{ Name = 'Apache'; Kind = 'air'; Yaw = 90; Pitch = 10; Bank = 0; Climb = -3; X = 0.08; Y = 0.2; Fill = 0.72; Copies = @(@{ Yaw = 80; Pitch = 5; X = -0.06; Y = -0.3; Fill = 0.36 }) }
        Extract = @('art\w3d\avcomanche')
        Models  = @('avcomanche', 'avcomanche_d', 'avcomanche_d1', 'avcomanche_d2', 'avcomanche_d5', 'avcomancheag', 'avcomancheag_d')
        Renders = [ordered]@{ apache = @('avcomanche', 'avcomancheag'); apache_damaged = @('avcomanche_d', 'avcomanche_d1') }
    }
    ch47 = @{    # CH-47F Chinook, on the Chinook and the Combat Chinook
        Script  = 'models\ch47.py'
        Kind    = 'air'          # renders: the ground just under the model (render.py --ground auto)
        RealName = 'CH-47F Chinook'
        Cameo   = @{ Name = 'CH47'; Kind = 'air'; Yaw = 15; Pitch = 5; Bank = 0; Climb = 0; X = -0.12; Y = 0.17; Fill = 0.56; Copies = @(@{ X = 0.31; Y = 0.19; Fill = 0.24 }); Views = @{ avchinookag = @{ Yaw = 46; Pitch = 22; Bank = 2; Climb = 2; X = -0.09; Y = 0.05; Fill = 1.05; Copies = @(); Erase = '-0.5,0.15,0.15,0.5' } } }
        Labels  = @{ 'OBJECT:ComancheHull' = $null }   # the hulk's name is shared with the Comanche and Helix hulks
        Extract = @('art\w3d\avchinook')
        Models  = @('avchinook', 'avchinook_d', 'avchinook_d1', 'avchinookag', 'avchinookag_d')
        Renders = [ordered]@{ ch47 = @('avchinook', 'avchinookag'); ch47_damaged = @('avchinook_d', 'avchinook_d1') }
    }
    a10 = @{     # A-10C Thunderbolt II, on the A-10 strike
        Script  = 'models\a10.py'
        Kind    = 'air'          # renders: the ground just under the model (render.py --ground auto)
        RealName = 'A-10C Thunderbolt II'
        Images  = @('SAWarthog')   # the A-10 strike level 3 science buttons (normal and AirF_) show it too
        # the A-10 objects are IGNORED_IN_GUI (never selectable), so they are listed here: their pictures are the strike's
        Templates = @('AmericaJetA10Thunderbolt', 'AirF_AmericaJetA10Thunderbolt', 'Lazr_AmericaJetA10Thunderbolt', 'SupW_AmericaJetA10Thunderbolt')
        Sounds  = @('a10gau8')     # sounds.py: the GAU-8 burst for its gun A10ThunderboltVulcan (EA's is the AC-130 gattling's)
        Cameo   = @{ Name = 'A10'; Kind = 'air'; Yaw = 55; Pitch = 30; Bank = 15; Climb = 0; X = 0.05; Y = -0.07; Fill = 0.75; Pad = 9; Copies = @(@{ Yaw = 75; Pitch = 20; Bank = 10; X = -0.27; Y = 0.35; Fill = 0.2 }, @{ Yaw = 75; Pitch = 20; Bank = 10; X = 0.15; Y = 0.35; Fill = 0.22 }) }
        Extract = @('art\w3d\avwarthog')
        Models  = @('avwarthog', 'avwarthog_d', 'avwarthog_d1', 'avwarthog_d2', 'avwarthog_d3')
        Renders = [ordered]@{ a10 = @('avwarthog'); a10_damaged = @('avwarthog_d', 'avwarthog_d1') }
    }
    ac130 = @{   # AC-130J Ghostrider, on the Spectre gunship
        Script  = 'models\ac130.py'
        Kind    = 'air'          # renders: the ground just under the model (render.py --ground auto)
        RealName = 'AC-130J Ghostrider'
        # the general's power: its buttons, their shortcut and the science carry the name too (the power's picture
        # SASpGunship belongs to buttons that build nothing, so it stays EA's)
        Labels  = @{ 'CONTROLBAR:SpectreGunship' = 'AC-130J Ghostrider'; 'CONTROLBAR:SpectreGunshipFromShortcut' = 'AC-130J Ghostrider'
                     'SCIENCE:USASpectreGunship1' = 'AC-130J Ghostrider' }
        Cameo   = @{ Name = 'AC130'; Kind = 'air'; Pitch = 9; Bank = 40 }
        Extract = @('art\w3d\avsgunship')
        Models  = @('avsgunship', 'avsgunship_d', 'avsgunship_d1', 'avsgunship_gun')   # _gun: the 30 mm (SpectreGunshipGattlingCannon); _ghow, _a, _d2-_d6 are used by nothing
        Renders = [ordered]@{ ac130 = @('avsgunship', 'avsgunship_gun'); ac130_damaged = @('avsgunship_d', 'avsgunship_d1') }
    }
    c17 = @{     # C-17 Globemaster III, on the cargo plane (no RealName / Cameo: no build button or portrait, and its
                 # label OBJECT:CargoPlane is shared with the China and GLA cargo planes, so realunits renames nothing)
        Script  = 'models\c17.py'
        Kind    = 'air'          # renders: the ground just under the model (render.py --ground auto)
        Extract = @('art\w3d\avcargopln')
        Models  = @('avcargopln', 'avcargopln_d', 'avcargopln_d1', 'avcargopln_a2')   # _a2: the ramp (its own model and door animation); _d2-_d6 are used by nothing
        Renders = [ordered]@{ c17 = @('avcargopln', 'avcargopln_a2'); c17_damaged = @('avcargopln_d', 'avcargopln_d1') }
    }
    rq4 = @{     # RQ-4 Global Hawk, on the Spy drone
        Script  = 'models\rq4.py'
        Kind    = 'air'          # renders: the ground just under the model (render.py --ground auto)
        RealName = 'RQ-4 Global Hawk'
        KeepImages = $true          # SAScout / SAScout_L are the Scout Drone's pictures too: EA's stay, only the name changes
        # the model's CHASSIS bone is turned ~144 degrees and banked 15 (the orbit animation's base pose), so Yaw is
        # in the model's frame: 84 shows the drone's front left from above; Fill > 1 with a bigger ButtonFill loses it
        Cameo   = @{ Name = 'RQ4'; Kind = 'air'; Yaw = 84; Pitch = 25; Bank = 0; Climb = 0; Fill = 1.12; ButtonFill = 1.0 }
        # OBJECT:SpyDrone is also the special power's shortcut button (Command_SpyDroneFromShortcut): the same unit
        Labels  = @{ 'OBJECT:SpyDrone' = 'RQ-4 Global Hawk' }
        Extract = @('art\w3d\avspydrone')
        Models  = @('avspydrone')   # the only file: AVSpyDrone_d is commented out in the INI and not in the archives
        Renders = [ordered]@{ rq4 = @('avspydrone') }
    }
    # ---- batch C: China ground vehicles (PLA) ----
    t62a = @{   # T-62A (owner's pick, "classic"; was the Type 96B, models\battlemaster.py), on the Battlemaster (NVBtMstrNG: the Nuke general's Battlemaster)
        Script  = 'models\t62a.py'
        RealName = 'T-62A'
        Images  = @('SNBattlemaster')   # the Tank general's Battlemaster Training and paradrop buttons show it too
        Templates = @('CINE_ChinaTankBattleMaster')   # the cinematic Battlemaster (CINE_BttlMstr model) shares the name and images
        Cameo   = @{ Name = 'T62A'; Kind = 'ground'; Yaw = 42; Pitch = 30; Fill = 0.95 }   # gun to the left, seen from high, as EA's Battlemaster; NVBtMstrNG gets RM_Cameo_T62ANG
        Extract = @('art\w3d\nvbtmstr')
        Models  = @('nvbtmstr', 'nvbtmstr_d', 'nvbtmstr_d1', 'nvbtmstr_d2', 'nvbtmstr_d3', 'nvbtmstrng', 'nvbtmstrng_d')
        Renders = [ordered]@{ t62a = @('nvbtmstr', 'nvbtmstrng'); t62a_damaged = @('nvbtmstr_d', 'nvbtmstr_d1', 'nvbtmstrng_d') }
    }
    overlord = @{       # ZTZ-99A, on the Overlord, with its three add-ons (gattling, propaganda tower, bunker on FIREPOINT01)
        Script  = 'models\overlord.py'
        RealName = 'Type 99A'
        Images  = @('SNOverlord')   # the Tank general's Overlord Training button shows it too
        Labels  = @{ 'OBJECT:Overlord' = 'Type 99A' }   # EA's Dragon hulk (ChinaTankDragonDeadHull) carries the Overlord's name too
        Cameo   = @{ Name = 'Type99A'; Kind = 'ground'; Yaw = -35; Pitch = 10; X = -0.05; Y = -0.18; Fill = 0.88; Erase = '-0.1,0.0,0.5,0.38;-0.5,-0.5,0.15,-0.15' }
        Extract = @('art\w3d\nvovrlrd')
        # nvovrlrd_d1 (hulk) and _d2-_d4 (debris) are also what the Emperor leaves (OCL_ChinaTankOverlordDebris); _d5 is unused
        Models  = @('nvovrlrd', 'nvovrlrd_d', 'nvovrlrd_d1', 'nvovrlrd_d2', 'nvovrlrd_d3', 'nvovrlrd_d4',
                    'nvovrlrd_g', 'nvovrlrd_gd', 'nvovrlrd_s', 'nvovrlrd_sd', 'nvovrlrd_b', 'nvovrlrd_bd')
        Renders = [ordered]@{ overlord = @('nvovrlrd'); overlord_addons = @('nvovrlrd_g', 'nvovrlrd_s', 'nvovrlrd_b')
                              overlord_damaged = @('nvovrlrd_d', 'nvovrlrd_d1', 'nvovrlrd_gd', 'nvovrlrd_sd', 'nvovrlrd_bd') }
    }
    emperor = @{        # ZTZ-99A command tank, on the Tank general's Emperor (built-in speaker; it wears the Overlord's gattling add-on)
        Script  = 'models\emperor.py'
        RealName = 'Type 99A Command'
        # guns to the left, low and nearly side-on as EA's Emperor; the tank big, the long guns and the mast's top cropped
        Cameo   = @{ Name = 'Type99ACmd'; Kind = 'ground'; Yaw = 56; Pitch = 0; X = 0.0; Y = 0.02; Fill = 0.82; Erase = '0.15,0.0,0.5,0.5;-0.5,-0.4,-0.25,0.02' }
        Extract = @('art\w3d\nvovrlrdt')
        Models  = @('nvovrlrdt', 'nvovrlrdt_d', 'nvovrlrdt_d1')
        Renders = [ordered]@{ emperor = @('nvovrlrdt'); emperor_damaged = @('nvovrlrdt_d', 'nvovrlrdt_d1') }
    }
    gattlingtank = @{   # PGZ-09 SPAAG, on the Gattling tank (_d4 is unused)
        Script  = 'models\gattlingtank.py'
        RealName = 'PGZ-09 SPAAG'
        Images  = @('SNGatlingTank')   # the Tank general's Gattling Tank Training button shows it too
        Cameo   = @{ Name = 'Pgz09'; Kind = 'ground'; Yaw = -23; Pitch = 16; X = -0.07; Y = -0.12; Fill = 0.82; Erase = '-0.2,0.22,0.5,0.5;0.25,-0.45,0.5,-0.08' }
        Extract = @('art\w3d\nvgatttank')
        Models  = @('nvgatttank', 'nvgatttank_d', 'nvgatttank_d1', 'nvgatttank_d2', 'nvgatttank_d3')
        Renders = [ordered]@{ gattlingtank = @('nvgatttank'); gattlingtank_damaged = @('nvgatttank_d', 'nvgatttank_d1') }
    }
    dragon = @{         # ZBD-04A with a flame projector turret, on the Dragon tank
        Script  = 'models\dragon.py'
        RealName = 'ZBD-04A Flamethrower'
        Labels  = @{ 'OBJECT:Overlord' = $null }        # the Dragon hulk's copy-pasted label belongs to the Overlord entry
        Cameo   = @{ Name = 'Zbd04Flame'; Kind = 'ground'; Yaw = -39; Pitch = 29; X = -0.22; Y = -0.12; Fill = 0.66; Erase = '-0.5,0.0,-0.05,0.3' }
        Extract = @('art\w3d\nvdragon')
        Models  = @('nvdragon', 'nvdragon_d', 'nvdragon_d1', 'nvdragon_d2', 'nvdragon_d3')
        Renders = [ordered]@{ dragon = @('nvdragon'); dragon_damaged = @('nvdragon_d', 'nvdragon_d1') }
    }
    inferno = @{        # PLZ-05 155 mm SPH, on the Inferno cannon
        Script  = 'models\inferno.py'
        RealName = 'PLZ-05'
        Cameo   = @{ Name = 'Plz05'; Kind = 'ground'; Yaw = 122; Pitch = 2; X = 0.26; Y = -0.19; Fill = 0.51; Copies = @(@{ Yaw = 68; Pitch = 10; X = -0.25; Y = -0.19; Fill = 0.28 }); Erase = '-0.13,-0.12,0.27,0.26;-0.45,-0.1,-0.15,0.0' }
        Extract = @('art\w3d\nvinferno')
        Models  = @('nvinferno', 'nvinferno_d', 'nvinferno_d1', 'nvinferno_d2', 'nvinferno_d3')
        Renders = [ordered]@{ inferno = @('nvinferno'); inferno_damaged = @('nvinferno_d', 'nvinferno_d1') }
    }
    nukecannon = @{     # 2S7 Pion-style 203 mm gun in PLA paint, on the Nuke cannon (the PLA has no 203 mm SP gun)
        Script  = 'models\nukecannon.py'
        RealName = '2S7 Pion'
        Images  = @('SNNukeCannon')   # the Nuke Cannon science button shows it too
        Cameo   = @{ Name = 'Pion'; Kind = 'ground'; Yaw = -60; Pitch = 10; X = 0.3; Y = -0.15; Fill = 0.75; Turn = 180; Sky = 0.0; Erase = '0.1,-0.05,0.5,0.5' }
        Extract = @('art\w3d\nvnukecn')
        # the NG files (Nuke general) are unused; nvnukecn_b is the Strategy Center's artillery shell (stays EA's)
        Models  = @('nvnukecn', 'nvnukecn_d', 'nvnukecn_d1', 'nvnukecn_d2', 'nvnukecn_d3', 'nvnukecn_d4')
        Renders = [ordered]@{ nukecannon = @('nvnukecn'); nukecannon_damaged = @('nvnukecn_d', 'nvnukecn_d1'); nukecannon_debris = @('nvnukecn_d2', 'nvnukecn_d3', 'nvnukecn_d4') }
    }
    troopcrawler = @{   # ZBL-08 8x8, on the Troop crawler; NVTClrI = the Infantry general's Assault troop crawler
        Script  = 'models\troopcrawler.py'
        RealName = 'ZBL-08'
        Labels  = @{ 'OBJECT:AssaultTroopTransport' = 'ZBL-08 Assault'; 'CONTROLBAR:Infa_ConstructChinaVehicleTroopCrawler' = 'ZBL-08 Assault' }   # the Infantry general's Assault troop crawler
        Cameo   = @{ Name = 'Zbl08'; Kind = 'ground'; Yaw = 32; Pitch = 25; X = 0.03; Y = -0.01; Fill = 0.9; Models = @{ nvtclri = 'Zbl08Assault' }; Views = @{ nvtclri = @{ Yaw = 27; Pitch = 12; X = -0.02; Y = -0.05; Fill = 0.82 } } }
        Extract = @('art\w3d\nvtcrawler', 'art\w3d\nvtclri')
        # _d2-_d5 (tyres) are also the Listening outpost's debris
        Models  = @('nvtcrawler', 'nvtcrawler_d', 'nvtcrawler_d1', 'nvtcrawler_d2', 'nvtcrawler_d3', 'nvtcrawler_d4', 'nvtcrawler_d5',
                    'nvtclri', 'nvtclri_d', 'nvtclri_d1')
        Renders = [ordered]@{ troopcrawler = @('nvtcrawler', 'nvtclri'); troopcrawler_damaged = @('nvtcrawler_d', 'nvtcrawler_d1', 'nvtclri_d', 'nvtclri_d1') }
    }
    listeningoutpost = @{   # ZBL-08 recon variant, on the Listening outpost (truck NVLOutpost + the mast module _A/_B/_C, own W3DModelDraw)
        Script  = 'models\listeningoutpost.py'
        RealName = 'ZBL-08 Recon'
        Cameo   = @{ Name = 'Zbl08Recon'; Kind = 'ground'; Yaw = -24; Pitch = 6; X = 0.03; Y = -0.04; Fill = 0.9; Extra = @('nvloutpost_b'); Erase = '-0.5,-0.45,-0.2,0.3;-0.4,0.2,-0.05,0.5' }
        Extract = @('art\w3d\nvloutpost')
        Models  = @('nvloutpost', 'nvloutpost_d', 'nvloutpost_d1', 'nvloutpost_a', 'nvloutpost_ad', 'nvloutpost_b', 'nvloutpost_bd',
                    'nvloutpost_c', 'nvloutpost_cd', 'nvloutpost_d2', 'nvloutpost_d3', 'nvloutpost_d4', 'nvloutpost_d5')
        Renders = [ordered]@{ listeningoutpost = @('nvloutpost', 'nvloutpost_b'); listeningoutpost_moving = @('nvloutpost', 'nvloutpost_a')
                              listeningoutpost_damaged = @('nvloutpost_d', 'nvloutpost_bd', 'nvloutpost_d1', 'nvloutpost_d3') }
    }
    ecm = @{            # ZBD-04 electronic warfare variant, on the ECM tank
        Script  = 'models\ecm.py'
        RealName = 'ZBD-04 EW'
        Cameo   = @{ Name = 'Zbd04Ew'; Kind = 'ground'; Yaw = 15; Pitch = 55; X = 0.0; Y = -0.05; Fill = 0.76; Erase = '-0.32,-0.5,-0.15,0.35;0.25,-0.5,0.4,-0.05' }
        Extract = @('art\w3d\nvbanshee')
        Models  = @('nvbanshee', 'nvbanshee_d', 'nvbanshee_d1', 'nvbanshee_d2')
        Renders = [ordered]@{ ecm = @('nvbanshee'); ecm_damaged = @('nvbanshee_d', 'nvbanshee_d1', 'nvbanshee_d2') }
    }
    supplytruck = @{    # Shaanxi SX2190-style 6x6 truck, on the China supply truck (NVSSupplyTk_B and NVSupplyTk* are unused)
        Script  = 'models\supplytruck.py'
        RealName = 'Shaanxi SX2190'
        # the name stays 'Supply Truck' everywhere (OBJECT:SupplyTruck is shared with the GLA supply trucks, like the dozers'
        # label); its own cameo SNSupplyTruck is replaced
        Labels  = @{ 'OBJECT:SupplyTruck' = $null; 'CONTROLBAR:ConstructChinaVehicleSupplyTruck' = $null }
        Cameo   = @{ Name = 'Sx2190'; Kind = 'ground'; Yaw = 46; Pitch = 38; X = 0.03; Y = 0.0; Fill = 0.81; Erase = '-0.2,0.2,0.5,0.45' }
        Extract = @('art\w3d\nvssupplytk')
        Models  = @('nvssupplytk', 'nvssupplytk_d', 'nvssupplytk_d1', 'nvssupplytk_d2', 'nvssupplytk_d3', 'nvssupplytk_d4', 'nvssupplytk_d5')
        Renders = [ordered]@{ supplytruck = @('nvssupplytk'); supplytruck_damaged = @('nvssupplytk_d', 'nvssupplytk_d1') }
    }
    forklift = @{       # rough-terrain forklift, on the China Dozer (nvconstdoz and nvconstdoz_d are unused; was the GCZ-110)
        Script  = 'models\forklift.py'
        RealName = 'Lishi CPCD-70'
        # OBJECT:Dozer is shared with the USA and GLA dozers, so the label keeps its text and the China dozer templates
        # get the name themselves (TemplateNames: engine ThingFactory.cpp); the build button's label is China-only.
        # SNDozer / SNDozer_L: also on the Boss general's build button and the unused GLAVehicleDozer (both show this one)
        TemplateNames = $true
        Labels  = @{ 'OBJECT:Dozer' = $null; 'CONTROLBAR:ConstructChinaDozer' = 'Lishi CPCD-70' }
        Images  = @('SNDozer', 'SNDozer_L')
        Cameo   = @{ Name = 'Forklift'; Kind = 'ground'; Yaw = -50; Pitch = 24; X = -0.02; Y = 0.00; Fill = 0.90; Fit = 'width'; Erase = '0.12,0.24,0.50,-0.50;-0.44,0.47,-0.18,0.18'; Grain = 1.0; Team = '0.80,0.13,0.08' }   # fitted to EA's SNDozer_L (cameo-fit 0.84): front to the right, red team colour; the old blade and its painted shadow, which the forklift does not cover, erased (Grain keeps the gravel)
        Extract = @('art\w3d\nvconstdoz')
        Models  = @('nvconstdoz_a', 'nvconstdoz_ad', 'nvconstdoz_d1', 'nvconstdoz_d2', 'nvconstdoz_d3', 'nvconstdoz_d4')
        Renders = [ordered]@{ forklift = @('nvconstdoz_a'); forklift_damaged = @('nvconstdoz_ad', 'nvconstdoz_d1') }
    }
    # ---- batch D: China air (keep this block together at the end of the table)
    mig = @{     # J-10C, on the MiG (and the Nuke general's MiG, NVMigN)
        Script  = 'models\mig.py'
        Kind    = 'air'          # renders: the ground just under the model (render.py --ground auto)
        RealName = 'J-10C Vigorous Dragon'
        # OBJECT:MIG is also the DisplayName of ChinaJetMIGNapalmStriker (the same MiG, model NVMig) and of a few
        # CINE_U06 cinematic props whose names never show: rename it anyway
        Labels  = @{ 'OBJECT:MIG' = 'J-10C Vigorous Dragon' }
        Cameo   = @{ Name = 'J10C'; Kind = 'air'; Yaw = -90; Pitch = 8; Bank = 10; Climb = 25; X = 0.0; Y = -0.1; Fill = 0.66; Copies = @(@{ Yaw = -52; Pitch = 12; Bank = 12; Climb = 13; X = -0.24; Y = 0.24; Fill = 0.15 }, @{ Yaw = -58; Pitch = 8; Bank = 10; Climb = 11; X = 0.06; Y = 0.3; Fill = 0.12 }) }
        Extract = @('art\w3d\nvmig')     # NVMig* and NVMigN*
        # _d: REALLYDAMAGED / RUBBLE; _d1: hulk ChinaJetMIGHulk; _d2-_d4: debris (OCL_MIGDeathInitial / HitGround);
        # nvmign(_d): Nuke_ChinaJetMIG (same bones, its own paint). NVMig_D1B is commented out in the INI
        Models  = @('nvmig', 'nvmig_d', 'nvmig_d1', 'nvmig_d2', 'nvmig_d3', 'nvmig_d4', 'nvmign', 'nvmign_d')
        Renders = [ordered]@{ mig = @('nvmig', 'nvmign'); mig_damaged = @('nvmig_d', 'nvmig_d1', 'nvmig_d2', 'nvmig_d3', 'nvmig_d4') }
    }
    helix = @{   # Mi-17, on the Helix and its add-ons (gattling, propaganda speaker, battle bunker)
        Script  = 'models\helix.py'
        Kind    = 'air'          # renders: the ground just under the model (render.py --ground auto)
        RealName = 'Mi-17'
        # OBJECT:Comanche is the name of the rotor debris (HelixBlades, model NVHelix_Prop; the Apache entry renames
        # it); OBJECT:ComancheHull is shared with the Comanche's and Chinook's hulks: keep both here
        Labels  = @{ 'OBJECT:Comanche' = $null; 'OBJECT:ComancheHull' = $null }
        Cameo   = @{ Name = 'Mi17'; Kind = 'air'; Yaw = -75; Pitch = 15; Bank = 0; Climb = -14; X = 0.05; Y = 0.06; Fill = 0.74; FitSolid = $true; Grade = 1.0; Erase = '-0.15,0.17,0.42,0.5;-0.5,0.08,-0.38,0.32;0.26,-0.25,0.35,-0.1'; Hide = 'BOMBWING' }   # match keys: EA's Helix picture; BOMBWING: napalm upgrade only
        Extract = @('art\w3d\nvhelix')   # also NVHelixNG(_D) and NVHelix_D1, which no INI uses
        # _d: REALLYDAMAGED / RUBBLE; _d2: the crashed hull HelixRubbleHull; _prop: the flying rotor (HelixBlades);
        # _g/_gd gattling, _s/_sd propaganda speaker, _b/_bd battle bunker: separate objects on CHASSISBONE
        Models  = @('nvhelix', 'nvhelix_d', 'nvhelix_d2', 'nvhelix_prop', 'nvhelix_g', 'nvhelix_gd', 'nvhelix_s', 'nvhelix_sd', 'nvhelix_b', 'nvhelix_bd')
        Renders = [ordered]@{ helix = @('nvhelix', 'nvhelix_g', 'nvhelix_s', 'nvhelix_b'); helix_damaged = @('nvhelix_d', 'nvhelix_d2', 'nvhelix_prop', 'nvhelix_gd') }
    }
    h6k = @{     # H-6K, on the China carpet bomber (no RealName / Cameo: IGNORED_IN_GUI, no button or portrait, and its
                 # label OBJECT:CargoPlane is shared with every cargo plane)
        Script  = 'models\h6k.py'
        Kind    = 'air'          # renders: the ground just under the model (render.py --ground auto)
        Extract = @('art\w3d\nvcbomber', 'art\w3d\nvcargopln_a2')   # _a2: EA's bay door, to check the overlay (y20 builds it)
        # _d: DAMAGED / REALLYDAMAGED; _d1: RUBBLE. NVCBomber_D2-_D4 are used by nothing. The bomber also draws
        # NVCargoPln_A2 (the cargo plane's ramp) as its bomb-bay door: that file is the y20 entry's
        Models  = @('nvcbomber', 'nvcbomber_d', 'nvcbomber_d1')
        Renders = [ordered]@{ h6k = @('nvcbomber'); h6k_damaged = @('nvcbomber_d', 'nvcbomber_d1') }
    }
    y20 = @{     # Y-20A Kunpeng, on the China cargo plane (no RealName / Cameo: no button or portrait, and its label
                 # OBJECT:CargoPlane is shared with the USA and GLA cargo planes)
        Script  = 'models\y20.py'
        Kind    = 'air'          # renders: the ground just under the model (render.py --ground auto)
        Extract = @('art\w3d\nvcargopln')
        # _d: DAMAGED / REALLYDAMAGED; _d1: RUBBLE; _a2: the ramp (its own model and door animation; also drawn by
        # the carpet bomber as its bomb-bay door). _d2-_d6 are used by nothing
        Models  = @('nvcargopln', 'nvcargopln_d', 'nvcargopln_d1', 'nvcargopln_a2')
        Renders = [ordered]@{ y20 = @('nvcargopln', 'nvcargopln_a2'); y20_damaged = @('nvcargopln_d', 'nvcargopln_d1') }
    }

    # ---- infantry (skinned on EA's own skeletons: every EA animation stays; names and descriptions stay EA's,
    # so no RealName; Infantry = skin models: bonecheck checks the skeleton). Cameos: EA's infantry portraits and
    # buttons are photographs of real soldiers: they stay EA's (the owner's choice), upscaled by the HD textures like
    # every other EA texture (mod/hdtex). No Cameo here.
    ranger = @{        # US Army rifleman, XM7
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'ranger')
        Infantry = $true
        Extract = @('art\w3d\airngr')
        Models  = @('airngr_skn', 'airngr_f_skn')
        Renders = [ordered]@{}
    }
    missiledefender = @{        # US Army Javelin gunner
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'missiledefender')
        Infantry = $true
        Extract = @('art\w3d\nithnt')
        Models  = @('nithnt_skn')
        Renders = [ordered]@{}
    }
    pathfinder = @{        # US Army sniper, Mk22 MRAD
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'pathfinder')
        Infantry = $true
        Extract = @('art\w3d\aipfdr')
        Models  = @('aipfdr_skn')
        Renders = [ordered]@{}
    }
    pilot = @{        # USAF aircrew after ejection
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'pilot')
        Infantry = $true
        Extract = @('art\w3d\airplt')
        Models  = @('airplt_skn')
        Renders = [ordered]@{}
    }
    burton = @{        # US Army Special Forces operator
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'burton')
        Infantry = $true
        Extract = @('art\w3d\aihero')
        Models  = @('aihero_skn')
        Renders = [ordered]@{}
    }
    redguard = @{        # PLA rifleman, QBZ-191 with bayonet
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'redguard')
        Infantry = $true
        Extract = @('art\w3d\nicnsc')
        Models  = @('nicnsc_skn', 'nicnsc_f_skn')
        Renders = [ordered]@{}
    }
    tankhunter = @{        # PLA anti-tank gunner, PF-98
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'tankhunter')
        Infantry = $true
        Extract = @('art\w3d\nimsst')
        Models  = @('nimsst_skn')
        Renders = [ordered]@{}
    }
    hacker = @{        # PLA cyber operator, field terminal and satcom
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'hacker')
        Infantry = $true
        Extract = @('art\w3d\nihckr')
        Models  = @('nihckr_skn')
        Renders = [ordered]@{}
    }
    blacklotus = @{        # PLA special operations officer
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'blacklotus')
        Infantry = $true
        Extract = @('art\w3d\nihero')
        Models  = @('nihero_skn')
        Renders = [ordered]@{}
    }
    minigunner = @{        # PLA heavy gunner, microgun (Infantry general)
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'minigunner')
        Infantry = $true
        Extract = @('art\w3d\nicnsc')
        Models  = @('nicnsci_skn')
        Renders = [ordered]@{}
    }
    rebel = @{           # GLA militia rifleman of 2003, AK-47 (and the Toxin general's)
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'rebel')
        Infantry = $true
        Extract = @('art\w3d\uirgrd')
        Models  = @('uirgrd_skn', 'uirgrd_f_skn', 'uirgrdtox_skn', 'uirgrdtoxf_skn')
        Renders = [ordered]@{}
    }
    rpgtrooper = @{      # GLA RPG gunner, RPG-7 (TunnelDefender; the Toxin general's)
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'rpgtrooper')
        Infantry = $true
        Extract = @('art\w3d\uitunf')
        Models  = @('uitunf_skn', 'uitunf_skn2', 'uitunftox_skn')
        Renders = [ordered]@{}
    }
    stinger = @{         # GLA air-defence gunner, SA-7
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'stinger')
        Infantry = $true
        Extract = @('art\w3d\uismsd')
        Models  = @('uismsd_skn')
        Renders = [ordered]@{}
    }
    terrorist = @{       # GLA suicide bomber, explosive vest
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'terrorist')
        Infantry = $true
        Extract = @('art\w3d\uitrst')
        Models  = @('uitrst_skn')
        Renders = [ordered]@{}
    }
    hijacker = @{        # GLA car thief, civilian
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'hijacker')
        Infantry = $true
        Extract = @('art\w3d\uihjck')
        Models  = @('uihjck_skn')
        Renders = [ordered]@{}
    }
    saboteur = @{        # GLA infiltrator, all black (on the worker's skeleton)
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'saboteur')
        Infantry = $true
        Extract = @('art\w3d\uisabotr', 'art\w3d\uiwrkr')
        Models  = @('uisabotr_skn')
        Renders = [ordered]@{}
    }
    jarmenkell = @{      # GLA sniper hero, SVD, long coat on EA's cloth bones
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'jarmenkell')
        Infantry = $true
        Extract = @('art\w3d\uihero')
        Models  = @('uihero_skn', 'uihero_skn2')
        Renders = [ordered]@{}
    }
    worker = @{          # GLA labourer, hard hat and work vest
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'worker')
        Infantry = $true
        Extract = @('art\w3d\uiwrkr')
        Models  = @('uiwrkr_skn')
        Renders = [ordered]@{}
    }
    mob1 = @{            # GLA Angry Mob member 1, civilian
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'mob1')
        Infantry = $true
        Extract = @('art\w3d\uimob')
        Models  = @('uimob01_skn')
        Renders = [ordered]@{}
    }
    mob2 = @{            # GLA Angry Mob member 2, civilian
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'mob2')
        Infantry = $true
        Extract = @('art\w3d\uimob')
        Models  = @('uimob02_skn')
        Renders = [ordered]@{}
    }
    mob3 = @{            # GLA Angry Mob member 3, civilian
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'mob3')
        Infantry = $true
        Extract = @('art\w3d\uimob')
        Models  = @('uimob03_skn')
        Renders = [ordered]@{}
    }
    mob4 = @{            # GLA Angry Mob member 4, civilian
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'mob4')
        Infantry = $true
        Extract = @('art\w3d\uimob')
        Models  = @('uimob04_skn')
        Renders = [ordered]@{}
    }
    mob5 = @{            # GLA Angry Mob member 5, civilian
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'mob5')
        Infantry = $true
        Extract = @('art\w3d\uimob')
        Models  = @('uimob05_skn')
        Renders = [ordered]@{}
    }
    technical = @{       # GLA Technical's gunner and the crew man it throws out when it dies
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'technical')
        Infantry = $true
        Extract = @('art\w3d\uitech')
        Models  = @('uitech_skn', 'uitech_man_skn')
        ShadowAsEA = $true
        Renders = [ordered]@{}
    }
    bikerider = @{       # GLA Combat Cycle's terrorist rider (W3DEnglishZH.big; packed in Data\English\Art\W3D too)
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'bikerider')
        Infantry = $true
        Extract = @('uiter_local')
        Models  = @('uiter_local_skn')
        Localized = @('uiter_local_skn')
        Renders = [ordered]@{}
    }
    partisan1 = @{       # partisan with two submachine guns (Partisan01)
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'partisan1')
        Infantry = $true
        Extract = @('art\w3d\uipart_')
        Models  = @('uipart_skn')
        Renders = [ordered]@{}
    }
    partisan2 = @{       # partisan with an AK-47 (Partisan02)
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'partisan2')
        Infantry = $true
        Extract = @('art\w3d\uipart2')
        Models  = @('uipart2_skn')
        Renders = [ordered]@{}
    }
    partisan3 = @{       # partisan with an AK-47 (Partisan03)
        Script  = 'models\infantry_hd.py'
        LocalOnly = $true
        Args    = @('--unit', 'partisan3')
        Infantry = $true
        Extract = @('art\w3d\uiprtsn3')
        Models  = @('uiprtsn3_skn')
        Renders = [ordered]@{}
    }
}
if (-not $Units) { $Units = @($allUnits.Keys) }
$Units = @($Units | ForEach-Object { $_.Split(',') } | Where-Object { $_ })
foreach ($u in $Units) { if (-not $allUnits.Contains($u)) { throw "unknown unit $u (known: $($allUnits.Keys -join ', '))" } }

if (-not $SteamDir) {
    $steam = (Get-ItemProperty 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SteamPath
    foreach ($r in @($steam, "${env:ProgramFiles(x86)}\Steam") | Where-Object { $_ }) {
        $d = Join-Path $r 'steamapps\common\Command & Conquer Generals - Zero Hour'
        if (Test-Path (Join-Path $d 'ZH_Generals\W3D.big')) { $SteamDir = $d; break }
    }
    if (-not $SteamDir) { throw 'Zero Hour install not found: pass -SteamDir' }
}

New-Item -ItemType Directory -Force $Out | Out-Null
$orig = Join-Path $Out 'orig'
$gen = Join-Path $Out 'out'
if ($CameosOnly) {
    if (-not (Test-Path (Join-Path $gen 'Art\W3D'))) { throw "-CameosOnly: no models in $gen (build them first)" }
} elseif (-not $PlanOnly -and -not $Keep -and (Test-Path $gen)) { Remove-Item -Recurse -Force $gen }

function Start-Blender([string[]]$a, [string]$log) {
    # Cycles bakes on the CPU, below normal priority: the GPU and the desktop stay free
    $p = Start-Process -FilePath $blender -ArgumentList $a -NoNewWindow -PassThru -RedirectStandardOutput $log -RedirectStandardError "$log.err"
    try { $p.PriorityClass = 'BelowNormal' } catch { }
    $null = $p.Handle   # keep the handle, so ExitCode is still there after the process ends
    $p
}
function Complete-Blender($p, [string]$log) {
    $p.WaitForExit()
    # a Python error inside the script does not always end Blender with an error code: look for the traceback too
    $tb = @(Select-String -Path $log, "$log.err" -Pattern '^Traceback \(most recent call last\)' -ErrorAction SilentlyContinue)
    if ($p.ExitCode -or $tb) { Get-Content $log -Tail 30; Get-Content "$log.err" -Tail 30; throw "blender failed ($log)" }
}
function Invoke-Blender([string[]]$a, [string]$log) { Complete-Blender (Start-Blender $a $log) $log }

$origW3d = Join-Path $orig 'Art\W3D'
# EA's pictures and original models for the cameos (cameo.py puts the new unit into EA's picture): read from the
# install at build time, never committed. The UI textures are EnglishZH.big's (SAUserInterface512_00n.tga, ...)
& $python -I (Join-Path $here 'bigtool.py') extract (Join-Path $SteamDir 'EnglishZH.big') $orig 'UserInterface512'
if ($LASTEXITCODE) { throw "extracting EA's UI textures failed" }
foreach ($u in $(if ($CameosOnly) { $Units } else { @() })) {
    foreach ($big in (Join-Path $SteamDir 'ZH_Generals\W3D.big'), (Join-Path $SteamDir 'W3DZH.big')) {
        if (Test-Path $big) { & $python -I (Join-Path $here 'bigtool.py') extract $big $orig @($allUnits[$u].Extract) | Out-Null }
    }
}
# 0. infantry: EA's own textures of its infantry (ZHCA_*): infantry_hd.py makes their HD versions from them and
# from mod\hdtex's 4x upscales (%USERPROFILE%\GeneralsBuild\hdtex\work; read at build time, never committed)
if (-not $CameosOnly -and @($Units | Where-Object { $allUnits[$_].Infantry }).Count) {
    foreach ($big in (Join-Path $SteamDir 'ZH_Generals\Textures.big'), (Join-Path $SteamDir 'TexturesZH.big')) {
        if (Test-Path $big) { & $python -I (Join-Path $here 'bigtool.py') extract $big $orig 'art\textures\zhca_' | Out-Null }
    }
}
# 1. the original models, only for their bones (never packed, never committed)
# (Generals' W3D.big, then Zero Hour's W3DZH.big, which the game prefers: the SupW_ Aurora is only there; and
# W3DEnglishZH.big, the models the game takes from Data\English\Art\W3D first: the Combat Cycle's rider)
$bigs = @((Join-Path $SteamDir 'ZH_Generals\W3D.big'), (Join-Path $SteamDir 'W3DZH.big'), (Join-Path $SteamDir 'W3DEnglishZH.big'))
# (-Keep: every unit's, the cameos of all of them need them)
foreach ($u in $(if ($CameosOnly) { @() } elseif ($Keep) { @($allUnits.Keys) } else { $Units })) {
    foreach ($big in $bigs) {
        if (-not (Test-Path $big)) { continue }
        & $python -I (Join-Path $here 'bigtool.py') extract $big $orig @($allUnits[$u].Extract)
        if ($LASTEXITCODE) { throw "${u}: extracting the original models failed" }
    }
}

# 2. the models and textures: each unit bakes into <Out>\units\<unit> (its own folder, so units can bake side by
# side), unless the bake cache (bakecache.py) has its outputs for the same inputs already: then the bake is skipped.
# The bone and shadow checks run on every unit, baked now or cached.
if (-not $CameosOnly) {
    $unitsDir = Join-Path $Out 'units'
    New-Item -ItemType Directory -Force $unitsDir | Out-Null
    $bv = Get-Item $blender
    $plan = [ordered]@{ root = $here; bigs = $bigs; force = [bool]$Force
        tools = [ordered]@{ blender = "$($bv.VersionInfo.ProductVersion) $($bv.Length)"
                            pythonExe = "$((Get-Item $python).VersionInfo.ProductVersion)" }
        args = [ordered]@{ size = $Size; samples = $Samples; cmd = 'blender -b --factory-startup --python <script> -- --orig <dir> --out <dir> --size N --samples N' }
        units = @($Units | ForEach-Object { [ordered]@{ name = $_; script = $allUnits[$_].Script; entry = $allUnits[$_]
            extract = @($allUnits[$_].Extract); dir = (Join-Path $unitsDir $_) } }) }
    $planJson = Join-Path $unitsDir 'plan.json'
    $planOut = Join-Path $unitsDir 'plan-result.json'
    [IO.File]::WriteAllText($planJson, (ConvertTo-Json -InputObject $plan -Depth 8), (New-Object Text.UTF8Encoding $false))
    & $python -I (Join-Path $here 'bakecache.py') plan $planJson $planOut
    if ($LASTEXITCODE) { throw 'bakecache.py plan failed' }
    $cache = Get-Content $planOut -Raw | ConvertFrom-Json
    if ($PlanOnly) { return }

    function Test-Unit([string]$u) {
        $ud = Join-Path $unitsDir $u
        # 3. the bones must be the original's
        $pairs = @()
        foreach ($n in $allUnits[$u].Models) {
            $o = Join-Path $origW3d "$n.w3d"
            if (-not (Test-Path $o)) { $o = (Get-ChildItem $orig -Recurse -Filter "$n.w3d" | Select-Object -First 1).FullName }
            $pairs += $o, (Join-Path $ud "Art\W3D\$n.w3d")
        }
        & $python -I (Join-Path $here 'bonecheck.py') @pairs
        if ($LASTEXITCODE) { throw "${u}: bone check failed" }
        # 3b. clean stencil shadow volumes (shadowcheck.py, where the branch has it). Infantry: --ini skips models that
        # every object drawing them shadows without SHADOW_VOLUME (EA: SHADOW_DECAL on all infantry)
        if (Test-Path (Join-Path $here 'shadowcheck.py')) {
            $ini = $(if ($allUnits[$u].Infantry) { @('--ini', (Join-Path $SteamDir 'INIZH.big')) } else { @() })
            $sc = @(& $python -I (Join-Path $here 'shadowcheck.py') --quiet @ini @($allUnits[$u].Models | ForEach-Object { Join-Path $ud "Art\W3D\$_.w3d" }))
            if ($LASTEXITCODE) {
                # ShadowAsEA: EA's own sub-objects kept as they are (the Technical's guns: open meshes in EA's model
                # too) may fail as EA's fail; only a mesh failing that EA's original does not is ours
                $bad = @($sc | Where-Object { $_ -match '^\s+FAIL\s+(\S+)' } | ForEach-Object { $Matches[1].ToUpper() })
                if ($allUnits[$u].ShadowAsEA) {
                    $ea = @($pairs | Where-Object { $_ -and $_.StartsWith($orig) })
                    $eabad = @(& $python -I (Join-Path $here 'shadowcheck.py') --quiet @ini @ea | Where-Object { $_ -match '^\s+FAIL\s+(\S+)' } | ForEach-Object { $Matches[1].ToUpper() })
                    $bad = @($bad | Where-Object { $eabad -notcontains $_ })
                }
                if ($bad.Count -or -not $allUnits[$u].ShadowAsEA) { $sc; throw "${u}: shadow check failed" }
                Write-Host "${u}: shadow check: only EA's own meshes fail, as in EA's model ($(@($sc | Where-Object { $_ -match '^\s+FAIL' }).Count))"
            }
        }
    }

    $toBake = @($Units | Where-Object { -not $cache.$_.cached })
    # the build farm (tools\buildfarm): when Peter's gaming pc is on, it bakes along, taking units from the front of
    # the list while this machine takes them from the back, so both finish together. Off, or -Local: all here.
    $farm = $null
    $remote = @{}
    $queue = New-Object Collections.Queue
    try {
    $farmLib = Join-Path $repo 'tools\buildfarm\farmlib.ps1'
    # LocalOnly: units whose inputs only this machine has (infantry: mod\hdtex's upscales of EA's textures)
    $farmUnits = @($toBake | Where-Object { -not $allUnits[$_].LocalOnly })
    if ($farmUnits.Count -ge 2 -and -not $Local -and -not $env:ZHO_FARM_JOB -and (Test-Path $farmLib)) {
        . $farmLib
        $farm = New-FarmBatch $repo $farmUnits $Size $Samples
        if ($farm -is [string]) { $farm; $farm = $null } else { [array]::Reverse($toBake) }
    }
    foreach ($u in $toBake) { $queue.Enqueue($u) }
    $running = @{}
    $failed = $null
    $t0 = Get-Date
    $farmCheck = Get-Date
    while ($queue.Count -or $running.Count -or $remote.Count) {
        if ($farm) { Update-FarmBatch $farm }   # this machine is still there: the host keeps the batch
        while (-not $failed -and $queue.Count -and $running.Count -lt [Math]::Max(1, $Jobs)) {
            $u = $queue.Dequeue()
            if ($farm -and -not (Request-FarmUnit $farm $u)) { $remote[$u] = Get-Date; "$u bakes on $($farm.Host)"; continue }
            $ud = Join-Path $unitsDir $u
            if (Test-Path $ud) { Remove-Item -Recurse -Force $ud }
            New-Item -ItemType Directory -Force $ud | Out-Null
            $a = @('-b', '--factory-startup', '--python',
                "`"$(Join-Path $here $allUnits[$u].Script)`"", '--', '--orig', "`"$origW3d`"", '--out', "`"$ud`"", '--size', $Size, '--samples', $Samples) + @($allUnits[$u].Args | Where-Object { $_ })
            "baking $u ($($running.Count + 1) running, $($queue.Count) waiting)"
            $running[$u] = @{ P = (Start-Blender $a (Join-Path $Out "$u.log")); T = Get-Date }
        }
        if ($failed -and -not $running.Count) { break }
        if ($failed -and -not $running.Count) { break }
        # the units the farm host bakes: every 5 s
        if ($remote.Count -and ((Get-Date) - $farmCheck).TotalSeconds -ge 5) {
            $farmCheck = Get-Date
            foreach ($u in @($remote.Keys)) {
                $ud = Join-Path $unitsDir $u
                try {
                    $r = Receive-FarmUnit $farm $u $ud (Join-Path $Out "$u.log")
                    if ($r.state -eq 'wait') { continue }
                    $remote.Remove($u)
                    if ($r.state -eq 'lost') { Write-Warning "${u}: $($farm.Host) went away, baking it here"; $queue.Enqueue($u); continue }
                    Get-ChildItem $ud -Filter 'build-report*.txt' | Get-Content
                    Test-Unit $u
                    # recorded again with this machine's key (the same unless the tool versions differ)
                    $k = Join-Path $ud 'bake-key.json'
                    [IO.File]::WriteAllText($k, (ConvertTo-Json -InputObject ([ordered]@{ key = $cache.$u.key; parts = $cache.$u.parts; seconds = $r.seconds }) -Depth 8),
                        (New-Object Text.UTF8Encoding $false))
                    & $python -I (Join-Path $here 'bakecache.py') record $ud $k
                    if ($LASTEXITCODE) { throw "${u}: recording the bake failed" }
                    Remove-Item $k
                    "baked $u on $($r.host) in $($r.seconds) s"
                } catch { $remote.Remove($u); if (-not $failed) { $failed = $_ }; Write-Warning "${u}: $_ (waiting for the other bakes to end)" }
            }
        }
        $done = @($running.Keys | Where-Object { $running[$_].P.HasExited })
        if (-not $done) { Start-Sleep -Milliseconds 500; continue }
        foreach ($u in $done) {
            $r = $running[$u]; $running.Remove($u)
            $ud = Join-Path $unitsDir $u
            try {
                Complete-Blender $r.P (Join-Path $Out "$u.log")
                Get-ChildItem $ud -Filter 'build-report*.txt' | Get-Content
                Test-Unit $u
                $sec = [int]((Get-Date) - $r.T).TotalSeconds
                $k = Join-Path $ud 'bake-key.json'
                [IO.File]::WriteAllText($k, (ConvertTo-Json -InputObject ([ordered]@{ key = $cache.$u.key; parts = $cache.$u.parts; seconds = $sec }) -Depth 8),
                    (New-Object Text.UTF8Encoding $false))
                & $python -I (Join-Path $here 'bakecache.py') record $ud $k
                if ($LASTEXITCODE) { throw "${u}: recording the bake failed" }
                Remove-Item $k
                "baked $u in $sec s"
            } catch { if (-not $failed) { $failed = $_ }; Write-Warning "${u}: $_ (waiting for the other bakes to end)" }
        }
    }
    } finally { if ($farm) { Stop-FarmBatch $farm } }
    if ($failed) { throw $failed }
    "bakes: $(@($Units | Where-Object { -not $cache.$_.cached }).Count) baked, $(@($Units | Where-Object { $cache.$_.cached }).Count) cached, $([int]((Get-Date) - $t0).TotalSeconds) s"
    foreach ($u in $Units) { if ($cache.$u.cached) { Test-Unit $u } }
    if ($BakeOnly) { return }

    # the units' files together in <Out>\out (cameos and packs read them there), in table order. -Keep: also every
    # other unit's last bake (units\<unit>, whatever its key; or what an older build left in out\)
    New-Item -ItemType Directory -Force $gen | Out-Null
    $from = @{}
    foreach ($u in $(if ($Keep) { @($allUnits.Keys) } else { $Units })) {
        $art = Join-Path $unitsDir "$u\Art"
        if ($Units -notcontains $u -and -not (Test-Path (Join-Path $unitsDir "$u\bake-manifest.json"))) { continue }
        foreach ($f in Get-ChildItem $art -Recurse -File) {
            $r = $f.FullName.Substring($art.Length + 1)
            $to = Join-Path $gen "Art\$r"
            if ($from.ContainsKey($r) -and (Get-FileHash $to).Hash -ne (Get-FileHash $f.FullName).Hash) {
                Write-Warning "Art\$r is made by $($from[$r]) and $u (they differ): $u's is used"
            }
            New-Item -ItemType Directory -Force (Split-Path $to -Parent) | Out-Null
            Copy-Item $f.FullName $to -Force
            $from[$r] = $u
        }
    }
    if ($Keep) {
        $missing = @($allUnits.Values | ForEach-Object { $_.Models } | Where-Object { -not (Test-Path (Join-Path $gen "Art\W3D\$_.w3d")) })
        if ($missing) { throw "-Keep: not in ${gen}: $($missing -join ', ') (bake those units with -Keep -Units)" }
        $Units = @($allUnits.Keys)
    }
}

# 4. real names and cameos (Real-units only, like the models): realunits.py reads EA's INI (Object, CommandButton,
# Science in INIZH.big) for the labels and images of each unit and writes Data\ZHO\RealUnitNames.txt (engine:
# GameText.cpp), the MappedImage INI and the render jobs; cameo.py renders RM_Cameo_*.tga from the new models.
$ru = Join-Path $Out 'realunits'
$ruPrev = "$ru.prev"   # -Cameos: the textures not rendered again keep their last render
if (Test-Path $ruPrev) { Remove-Item -Recurse -Force $ruPrev }
if (Test-Path $ru) { if ($Cameos) { Move-Item $ru $ruPrev } else { Remove-Item -Recurse -Force $ru } }
New-Item -ItemType Directory -Force $ru | Out-Null
$unitJson = Join-Path $ru 'units.json'
$table = @($Units | Where-Object { $allUnits[$_].RealName -or ($allUnits[$_].Infantry -and $allUnits[$_].Cameo) } | ForEach-Object {
    $e = $allUnits[$_]
    $cam = [ordered]@{}
    if ($e.Cameo) { foreach ($k in $e.Cameo.Keys) { $cam[$k.Substring(0, 1).ToLowerInvariant() + $k.Substring(1)] = $e.Cameo[$k] } }
    [ordered]@{ key = $_; models = @($e.Models); realName = $e.RealName; templates = @($e.Templates | Where-Object { $_ })
        labels = $(if ($e.Labels) { $e.Labels } else { @{} }); images = @($e.Images | Where-Object { $_ }); keepImages = [bool]$e.KeepImages; templateNames = [bool]$e.TemplateNames; cameo = $cam }
})
[IO.File]::WriteAllText($unitJson, (ConvertTo-Json -InputObject $table -Depth 6), (New-Object Text.UTF8Encoding $false))
& $python -I (Join-Path $here 'realunits.py') $unitJson (Join-Path $SteamDir 'INIZH.big') $ru
if ($LASTEXITCODE) { throw 'realunits.py failed' }
if (Test-Path $ruPrev) {
    foreach ($d in 'Art\Textures', 'cameo-preview') {
        $src = Join-Path $ruPrev $d; $dst = Join-Path $ru $d
        if (-not (Test-Path $src)) { continue }
        New-Item -ItemType Directory -Force $dst | Out-Null
        Get-ChildItem $src -File | Where-Object { -not (Test-Path (Join-Path $dst $_.Name)) } | Copy-Item -Destination $dst
    }
    Remove-Item -Recurse -Force $ruPrev
}
Invoke-Blender (@('-b', '--factory-startup', '--python', "`"$(Join-Path $here 'cameo.py')`"", '--', "`"$addon`"",
    "`"$(Join-Path $ru 'cameo-jobs.json')`"", "`"$(Join-Path $gen 'Art\W3D')`"", "`"$(Join-Path $gen 'Art\Textures')`"", "`"$ru`"",
    '--samples', 32, '--orig', "`"$origW3d`"", '--ea', "`"$orig`"", '--fit', $(if ($CameoKeys) { 'keys' } elseif ($CameoFit) { 'only' } else { 0 }),
    '--bigs', "`"$(Join-Path $SteamDir 'TexturesZH.big');$(Join-Path $SteamDir 'ZH_Generals\Textures.big')`"") +
    $(if ($Cameos) { @('--only', $Cameos) } else { @() })) (Join-Path $Out 'cameo.log')
Select-String -Path (Join-Path $Out 'cameo.log') -Pattern '^cameo' | ForEach-Object { $_.Line }
if ($CameoFit -or $CameoKeys) { "fit pictures in $(Join-Path $ru 'cameo-preview') (*_keys.png: the keys, red; *_fit.png: the fit, green)"; return }

# 5. sounds (Real-units only, like the models): sounds.py synthesizes the entries' Sounds (numpy, with Blender's Python)
# and writes their AudioEvent INI and Data\ZHO\RealUnitSounds.txt, the weapon -> fire sound map (engine: Weapon.cpp)
$snd = Join-Path $Out 'sounds'
if (Test-Path $snd) { Remove-Item -Recurse -Force $snd }
$soundNames = @($Units | ForEach-Object { $allUnits[$_].Sounds } | Where-Object { $_ })
if ($soundNames) {
    $bpy = Join-Path (Split-Path $blender -Parent) '4.2\python\bin\python.exe'
    & $bpy -I (Join-Path $here 'sounds.py') $snd @soundNames
    if ($LASTEXITCODE) { throw 'sounds.py failed' }
}

# 6. packs: RealismMod.big (plain installs) and zh-content-realism.pak (one-file exe), with every unit built
$pakSrc = Join-Path $Out 'pak'
if (Test-Path $pakSrc) { Remove-Item -Recurse -Force $pakSrc }
New-Item -ItemType Directory -Force (Join-Path $pakSrc 'Art\W3D'), (Join-Path $pakSrc 'Art\Textures') | Out-Null
Copy-Item (Join-Path $gen 'Art\W3D\*.w3d') (Join-Path $pakSrc 'Art\W3D')
Copy-Item (Join-Path $gen 'Art\Textures\*.dds') (Join-Path $pakSrc 'Art\Textures')
# infantry: ZHCA_RM_*.tga (team colour in the alpha: the engine recolours these only when they stay uncompressed)
Copy-Item (Join-Path $gen 'Art\Textures\*.tga') (Join-Path $pakSrc 'Art\Textures') -ErrorAction SilentlyContinue
Copy-Item (Join-Path $ru 'Art\Textures\*.tga') (Join-Path $pakSrc 'Art\Textures')
Copy-Item (Join-Path $ru 'Data') $pakSrc -Recurse
# models EA localises (W3DEnglishZH.big): the game looks in Data\<language>\Art\W3D first
foreach ($n in @($allUnits.Values | ForEach-Object { $_.Localized } | Where-Object { $_ })) {
    $f = Join-Path $gen "Art\W3D\$n.w3d"
    if (-not (Test-Path $f)) { continue }
    $d = Join-Path $pakSrc 'Data\English\Art\W3D'
    New-Item -ItemType Directory -Force $d | Out-Null
    Copy-Item $f $d
}
if ($soundNames) {
    Get-ChildItem $snd -Recurse -File | ForEach-Object {
        $to = Join-Path $pakSrc $_.FullName.Substring($snd.Length + 1)
        New-Item -ItemType Directory -Force (Split-Path $to -Parent) | Out-Null
        Copy-Item $_.FullName $to
    }
}
& $python -I (Join-Path $here 'bigtool.py') pack (Join-Path $Out 'RealismMod.big') $pakSrc
if ($LASTEXITCODE) { throw 'packing RealismMod.big failed' }

$zhopack = Get-ChildItem (Join-Path $env:USERPROFILE 'GeneralsBuild') -Recurse -Depth 3 -Filter zhopack.exe -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $zhopack) {
    . (Join-Path $repo 'mod\tools.ps1')
    $version = (Get-Content (Join-Path $repo 'mod\VERSION') -Raw).Trim()
    Build-ZhoTools -Repo $repo -Version $version -OutDir (Join-Path $Out 'tools')
    $zhopack = Get-Item (Join-Path $Out 'tools\zhopack.exe')
}
$list = Join-Path $Out 'realism.list'
$lines = Get-ChildItem $pakSrc -Recurse -File | Sort-Object FullName | ForEach-Object {
    "0`t$($_.FullName)`t$($_.FullName.Substring($pakSrc.Length + 1))"
}
[IO.File]::WriteAllLines($list, [string[]]$lines)
& $zhopack.FullName pack (Join-Path $Out 'zh-content-realism.pak') $list --version content
if ($LASTEXITCODE) { throw 'zhopack failed' }
"built $(Join-Path $Out 'RealismMod.big') and $(Join-Path $Out 'zh-content-realism.pak') ($($Units -join ', '))"
# only a build of every unit counts as the release's (pack.ps1 / -IfChanged compare it)
if ($Units.Count -eq $allUnits.Count -and -not $CameosOnly) { Set-Content $stamp $srcHash } else { Remove-Item $stamp -ErrorAction SilentlyContinue }

# 7. renders of the exported files, read back with the W3D importer
if ($Render) {
    $rd = Join-Path $Out 'renders'
    New-Item -ItemType Directory -Force $rd | Out-Null
    foreach ($u in $Units) {
        foreach ($r in $allUnits[$u].Renders.GetEnumerator()) {
            $files = @($r.Value | ForEach-Object { "`"$(Join-Path $gen "Art\W3D\$_.w3d")`"" })
            Invoke-Blender (@('-b', '--factory-startup', '--python', "`"$(Join-Path $here 'render.py')`"", '--', "`"$addon`"",
                "`"$(Join-Path $rd $r.Key)`"") + $files + @('--views', 'front34,side,rear34,top', '--samples', '48') +
                $(if ($allUnits[$u].Kind -eq 'air') { @('--ground', 'auto') } else { @() })) (Join-Path $Out "render-$($r.Key).log")
        }
    }
    "renders in $rd"
}
