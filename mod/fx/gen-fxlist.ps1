# Writes Data\INI\FXList\ZHO_Explosions.ini: our extra layers for EVERY explosion of the game, each in its own
# way (size and kind). It reads EA's FXList.ini only to learn the names and the camera shake of EA's explosions;
# nothing of EA's text is copied, the output holds only "FXListExtend <name>" blocks with our own nuggets.
#
#   .\mod\fx\gen-fxlist.ps1 [-EaFxList <EA Data\INI\FXList.ini>] [-List]
#
# Without -EaFxList it extracts FXList.ini from INIZH.big of the Steam install into %TEMP% (read only).
# -List prints the classification (name, size, kind) instead of writing the INI.
#
# Sizes:  S = shell / missile impact, M = vehicle or aircraft, L = building, XL = huge bombs (MOAB, daisy cutter)
# Kinds:  normal, fire (napalm, inferno, molotov, black napalm), toxic (toxin, bio, chem), anthrax (blue-violet)
param([string]$EaFxList = '', [switch]$List)
$ErrorActionPreference = 'Stop'

function Get-EaFxList {
    $steam = (Get-ItemProperty 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SteamPath
    $dirs = @()
    if ($steam) { $dirs += (Join-Path $steam 'steamapps\common\Command & Conquer Generals - Zero Hour') }
    $dirs += "${env:ProgramFiles(x86)}\Steam\steamapps\common\Command & Conquer Generals - Zero Hour"
    $big = $dirs | ForEach-Object { Join-Path $_ 'INIZH.big' } | Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $big) { throw 'INIZH.big not found: pass -EaFxList' }
    $fs = [IO.File]::OpenRead($big); $br = New-Object IO.BinaryReader($fs)
    function BE { $x = $br.ReadBytes(4); [Array]::Reverse($x); [BitConverter]::ToUInt32($x, 0) }
    try {
        $null = $br.ReadBytes(8); $n = BE; $null = BE
        for ($i = 0; $i -lt $n; $i++) {
            $o = BE; $s = BE; $sb = New-Object Text.StringBuilder
            while (($c = $br.ReadByte()) -ne 0) { [void]$sb.Append([char]$c) }
            if ($sb.ToString() -ieq 'Data\INI\FXList.ini') {
                $fs.Position = $o
                $out = Join-Path $env:TEMP 'zho-ea-FXList.ini'
                [IO.File]::WriteAllBytes($out, $br.ReadBytes($s))
                return $out
            }
        }
    } finally { $fs.Close() }
    throw 'FXList.ini not in INIZH.big'
}
if (-not $EaFxList) { $EaFxList = Get-EaFxList }

# ---- EA's FXLists: name -> strongest camera shake (only to judge the size)
$shakeRank = @{ SUBTLE = 1; NORMAL = 2; STRONG = 3; SEVERE = 4; CINE_EXTREME = 5; CINE_INSANE = 5 }
$lists = [ordered]@{}
$cur = $null; $inShake = $false
foreach ($line in Get-Content $EaFxList) {
    $l = ($line -replace ';.*$', '').Trim()
    if ($l -match '^FXList\s+(\S+)') { $cur = $Matches[1]; $lists[$cur] = 0; continue }
    if (-not $cur) { continue }
    if ($l -match '^ViewShake\b') { $inShake = $true; continue }
    if ($inShake -and $l -match '^Type\s*=\s*(\S+)') { $r = $shakeRank[$Matches[1].ToUpper()]; if ($r -gt $lists[$cur]) { $lists[$cur] = $r }; $inShake = $false }
}

# ---- what is an explosion
$isExplosion = '(?i)explo|detonat|blow ?up|blowup|death|destroy|crash|impact|bomb|blast|barrage|wreck|howitzer|carpet|_boom'
# not an explosion, or one that has its own look already (nukes, EMP, gas, launches, infantry deaths)
$skip = '(?i)ignit|muzzle|launch|dooropen|disguise|reveal|pool|flashbang|emp|jammer|pulse|nuke|neutron|' +
    'die(byfire|bytoxin|crushed)?(noscream)?$|disintegrat|startdeath|startundeath|bombtruckdisguise|makecarbomb|' +
    'aurorabomblaunch|aurorabombignite|ecm|spectregunshipexplosionlight|gattlingimpacts|clustermineimpact|' +
    # second FXList of one death (the unit plays it next to its ...DeathExplosion: layers would come twice),
    # water, and the scripted train wreck of a campaign map
    'deatheffect$|_deatheffect$|moab_blast|trainwrecksplash|spectaculartrainwreck'

# by hand: where the name does not say it (first / damage stages are small, the last stage carries the blast)
$sizeOverride = @{
    'FX_MOABExplode' = 'S'; 'FX_DaisyCutterExplode' = 'S'; 'WeaponFX_BunkerBusterIntialImpact' = 'S'
    'FX_AmericaWarFactoryDeathStart' = 'S'; 'FX_GLAPowerPlantDeathStart' = 'S'; 'FX_ParticleUplinkDeathInitial' = 'S'
    'FX_GLAPowerPlantDamagedExplosion1' = 'S'; 'FX_GLAPowerPlantDamagedExplosion2' = 'S'; 'FX_GLAPowerPlantDamagedExplosion3' = 'S'
    'FX_CarpetBomb' = 'M'; 'FX_CINE_CarpetBomb' = 'M'; 'FX_VehicleCrashesIntoBuilding' = 'M'
    'FX_AnthraxBomb' = 'L'; 'FX_AnthraxGammaBomb' = 'L'
}

function Get-Kind([string]$n) {
    if ($n -match '(?i)anthrax') { return 'anthrax' }
    if ($n -match '(?i)toxin|toxic|anthrax|bio|chem') { return 'toxic' }
    if ($n -match '(?i)napalm|inferno|molotov|fire(?!base|hydrant)|flame|incendiar') { return 'fire' }
    return 'normal'
}
function Get-Size([string]$n, [int]$shake) {
    if ($sizeOverride.ContainsKey($n)) { return $sizeOverride[$n] }
    $s = Get-SizeByName $n $shake
    # an impact that shakes the camera hard is bigger than its name says (SCUD warheads)
    if ($s -eq 'S' -and $shake -ge 4) { return 'L' }
    if ($s -eq 'S' -and $shake -ge 3) { return 'M' }
    return $s
}
function Get-SizeByName([string]$n, [int]$shake) {
    if ($n -match '(?i)moab|daisycutter|bunkerbuster|craterbomb|chemicalfactory|tsingma|trainwreck') { return 'XL' }
    if ($n -match '(?i)structure(small|medium|large)|largestructure|smallstructure|building|commandcenter|warfactory|powerplant|stingersite|tunnelnetwork|tvstation|abpowerplant|carpetbomb|aurorabomb|auroraexplode|scudstorm|bombtruck|suicidedynamite|tntsticky|demotrap|boobytrap|particleuplink') { return 'L' }
    if ($n -match '(?i)detonat|impact|shell|barrage|howitzer|mine|targetexplode|missiledeath|missiledebris|deathinitial|deathsecondary|damagedexplosion|explosiononeinitial|prop|hydrant|barrel|wallsegment|structuretiny') { return 'S' }
    if ($n -match '(?i)death|die|explode|blow|crash|explosion|wreck') { return 'M' }
    if ($shake -ge 4) { return 'L' } elseif ($shake -ge 3) { return 'M' }
    return 'S'
}

# Spikes (the WiC fragments with their smoke ribbon) only where a building or vehicle (aircraft included) blows up,
# never on a weapon hit: shells, missiles, bombs, artillery, mines, demo charges and suicide bombers keep their
# flash, fireball, dust and smoke, but get no spikes. Infantry deaths are skipped above already.
$weaponHit = '(?i)^(WeaponFX_|Demo_WeaponFX_|CINE_WeaponFX_|GC_Chem_WeaponFX_|AirF_FX_AuroraBomb|ScudStorm|Demo_ScudStorm)|' +
    '^FX_(BombExplosion|CarpetBomb|CINE_CarpetBomb|AuroraBomb|AnthraxBomb|AnthraxGammaBomb|MOAB|DaisyCutter|BunkerBuster|' +
    'CraterBomb|A10Thunderbolt|BoobyTrap|ArtilleryBarrage|StrategyCenterBarrage|SpectreHowitzer|FireBaseHowitzer|' +
    'GenericMissileDeath|TerroristExplode)'
# ... except the biggest single bombs and the superweapons: they do throw spikes, the Huge ones (more, longer,
# thicker than a building's). Carpet bombs, artillery, nuke cannon shells, plain aircraft bombs and missiles do not.
$hugeBomb = '(?i)^(ScudStormMissileDetonation|Demo_ScudStormMissileDetonation|FX_MOABFinalExplosion|FX_DaisyCutterFinalExplosion|' +
    'FX_AnthraxBomb|FX_AnthraxGammaBomb)$'
# the nuclear missiles keep their own look (skipped above) and only get the Huge spikes
$nukeSpikesOnly = '(?i)^(FX_Nuke|SupW_FX_Nuke|FX_NukeGLA|FX_BaikonurNuke)$'
$rows = foreach ($n in $lists.Keys) {
    if ($n -match $nukeSpikesOnly) {
        [pscustomobject]@{ Name = $n; Size = 'N'; Kind = 'normal'; Shake = $lists[$n]; Spikes = $true; Huge = $true }; continue
    }
    if ($n -notmatch $isExplosion -or $n -match $skip) { continue }
    $size = Get-Size $n $lists[$n]
    if ($n -match $hugeBomb) { $size = 'XL' }
    [pscustomobject]@{ Name = $n; Size = $size; Kind = (Get-Kind $n); Shake = $lists[$n]
        Spikes = ($n -notmatch $weaponHit -or $n -match $hugeBomb); Huge = ($size -eq 'XL') }
}
if ($List) { $rows | Format-Table -AutoSize | Out-String -Width 200; "$(@($rows).Count) explosions"; return }

# ---- our layers per size and kind: "<particle system> <z offset> [ground]" per line, HIGH and ULTRA
$layers = @{
    'S:normal:HIGH'  = 'ZHO_SmallFlash 3', 'ZHO_SmallSparks 2', 'ZHO_SmallDustKick 0 ground'
    'S:fire:HIGH'    = 'ZHO_SmallFlash 3', 'ZHO_SmallSparks 2', 'ZHO_FireSplashSmall 2'
    'S:fire:ULTRA'   = 'ZHO_SmallDustKick 0 ground', 'ZHO_SmokeOilySmall 4'
    'S:toxic:HIGH'   = 'ZHO_ToxFlashSmall 3', 'ZHO_SmallDustKick 0 ground', 'ZHO_ToxHazeSmall 3'

    'M:normal:HIGH'  = 'ZHO_VehFlash 6', 'ZHO_VehFireball 5', 'ZHO_VehShockRing 0 ground', 'ZHO_VehDustRing 0 ground', 'ZHO_VehEmbers 4', 'ZHO_VehDebris 4', 'light 90 600', 'ZHO_SpikeVeh 4', 'ZHO_SmokeCloudVeh 8'
    'M:normal:ULTRA' = 'ZHO_VehSmokeColumn 6'
    'M:fire:HIGH'    = 'ZHO_VehFlash 6', 'ZHO_VehFireball 5', 'ZHO_VehShockRing 0 ground', 'ZHO_VehDustRing 0 ground', 'ZHO_VehEmbers 4', 'light 110 900', 'ZHO_SpikeFireVeh 4', 'ZHO_SmokeCloudOilyVeh 8'
    'M:fire:ULTRA'   = 'ZHO_VehEmbers 6', 'ZHO_VehSmokeColumn 6'
    'M:toxic:HIGH'   = 'ZHO_ToxFlash 6', 'ZHO_VehShockRing 0 ground', 'ZHO_VehDustRing 0 ground', 'ZHO_VehDebris 4', 'ZHO_SpikeTox 4', 'ZHO_ToxHaze 6'
    'M:toxic:ULTRA'  = 'ZHO_VehSmokeColumn 6'

    'L:normal:HIGH'  = 'ZHO_StructFlash 15', 'ZHO_StructShockRing 0 ground', 'ZHO_StructDustRing 0 ground', 'ZHO_StructDebris 10', 'light 180 900', 'ZHO_SpikeStruct 10', 'ZHO_SmokeCloudStruct 18'
    'L:normal:ULTRA' = 'ZHO_StructEmbers 10', 'ZHO_StructSmokeColumn 20'
    'L:fire:HIGH'    = 'ZHO_StructFlash 15', 'ZHO_StructShockRing 0 ground', 'ZHO_StructDustRing 0 ground', 'ZHO_StructEmbers 10', 'light 200 1200', 'ZHO_SpikeFireStruct 10', 'ZHO_SmokeCloudOilyStruct 18'
    'L:fire:ULTRA'   = 'ZHO_StructDebris 10', 'ZHO_StructSmokeColumn 20'
    'L:toxic:HIGH'   = 'ZHO_ToxFlash 12', 'ZHO_StructShockRing 0 ground', 'ZHO_StructDustRing 0 ground', 'ZHO_StructDebris 10', 'ZHO_SpikeTox 10', 'ZHO_ToxHazeBig 10'
    'L:toxic:ULTRA'  = 'ZHO_StructSmokeColumn 20'
}
# anthrax: the toxic layers in its own blue-violet
foreach ($k in @($layers.Keys)) { if ($k -match ':toxic:') { $layers[$k -replace ':toxic:', ':anthrax:'] = @($layers[$k] | ForEach-Object { $_ -replace 'Tox', 'Anthrax' }) } }
# XL: the building set, twice the fragments and smoke
foreach ($k in 'normal', 'fire', 'toxic', 'anthrax') {
    $layers["XL:${k}:HIGH"] = $layers["L:${k}:HIGH"] + ($layers["L:${k}:HIGH"] | Where-Object { $_ -match '^ZHO_(Spike|SmokeCloud|ToxHaze)' } | ForEach-Object { $q = $_ -split " "; $q[1] = [string]([int]$q[1] + 20); $q -join " " })
    $layers["XL:${k}:ULTRA"] = $layers["L:${k}:ULTRA"]
}
# N: a nuclear missile, two sets of Huge spikes high up in the mushroom's base
$layers['N:normal:HIGH'] = 'ZHO_SpikeStruct 20', 'ZHO_SpikeStruct 45'

# ---- extra sound layers on top of EA's own bang (events in Data\INI\SoundEffects\ZHO_Explosions.ini):
# a low boom that rolls on for seconds, falling debris, and on big blasts an echo off the landscape.
# The engine delays and muffles ZHO_* sounds with distance to the listener.
$sounds = @{
    'S:normal:ULTRA'  = 'ZHO_SndDirtSmall'
    'M:normal:HIGH'   = 'ZHO_SndBoomMedium', 'ZHO_SndDebrisMetal'
    'M:normal:ULTRA'  = 'ZHO_SndDirtSmall'
    'M:fire:HIGH'     = 'ZHO_SndBoomMedium', 'ZHO_SndFireWhoosh'
    'M:toxic:HIGH'    = 'ZHO_SndBoomMedium', 'ZHO_SndGasHiss'
    'L:normal:HIGH'   = 'ZHO_SndBoomLarge', 'ZHO_SndDebrisRubble'
    'L:normal:ULTRA'  = 'ZHO_SndEcho', 'ZHO_SndDebrisMetal'
    'L:fire:HIGH'     = 'ZHO_SndBoomLarge', 'ZHO_SndFireWhoosh'
    'L:fire:ULTRA'    = 'ZHO_SndEcho', 'ZHO_SndDebrisRubble'
    'L:toxic:HIGH'    = 'ZHO_SndBoomLarge', 'ZHO_SndGasHiss'
    'L:toxic:ULTRA'   = 'ZHO_SndEcho'
    'XL:normal:HIGH'  = 'ZHO_SndBoomHuge', 'ZHO_SndDebrisRubble', 'ZHO_SndEcho'
    'XL:normal:ULTRA' = 'ZHO_SndDebrisMetal'
    'XL:fire:HIGH'    = 'ZHO_SndBoomHuge', 'ZHO_SndFireWhoosh', 'ZHO_SndEcho'
    'XL:fire:ULTRA'   = 'ZHO_SndDebrisRubble'
    'XL:toxic:HIGH'   = 'ZHO_SndBoomHuge', 'ZHO_SndGasHiss', 'ZHO_SndEcho'
}
foreach ($k in @($sounds.Keys)) { if ($k -match ':toxic:') { $sounds[$k -replace ':toxic:', ':anthrax:'] = $sounds[$k] } }
foreach ($k in @($sounds.Keys)) { $layers[$k] = @($layers[$k]) + @($sounds[$k] | ForEach-Object { "sound $_" }) | Where-Object { $_ } }

$sb = New-Object Text.StringBuilder
[void]$sb.AppendLine('; Zero Hour Online - extra explosion layers (our own work, GPL; see mod/fx/README.md)')
[void]$sb.AppendLine('; GENERATED by mod/fx/gen-fxlist.ps1 - change that script, not this file.')
[void]$sb.AppendLine(';')
[void]$sb.AppendLine('; "FXListExtend <EA FXList> HIGH|ULTRA" adds nuggets to one of EA''s FXLists without touching EA''s own nuggets.')
[void]$sb.AppendLine('; They play when the player''s FX quality (Options.ini FXQuality = Classic|High|Ultra) is at least that level,')
[void]$sb.AppendLine('; and are dropped first when the game is under load (near the particle cap, or dynamic LOD below High).')
[void]$sb.AppendLine('; FXLists only make client-side effects (sound, particles, light, camera shake): nothing here reaches the')
[void]$sb.AppendLine('; simulation, and every player loads this same file whatever quality they chose.')
[void]$sb.AppendLine('; Particle systems: Data\INI\ParticleSystem\ZHO_Explosions.ini.')
foreach ($r in $rows) {
    [void]$sb.AppendLine('')
    [void]$sb.AppendLine("; $($r.Name): size $($r.Size), $($r.Kind)")
    foreach ($q in 'HIGH', 'ULTRA') {
        $set = $layers["$($r.Size):$($r.Kind):$q"]
        if (-not $set) { continue }
        [void]$sb.AppendLine("FXListExtend $($r.Name) $q")
        foreach ($l in $set) {
            $p = $l -split ' '
            if ($p[0] -match '^ZHO_Spike') {
                if (-not $r.Spikes) { continue }
                # every spike layer is a mix of three kinds (gen-trails.ps1): fast, thin and long / the normal one /
                # slow, thick and short, each with its own random count, so no two explosions throw the same fan
                # XL (huge bombs, superweapons, the biggest buildings): the Huge spikes of the same colour
                $sys = if ($r.Huge) { ($p[0] -replace '(Veh|Struct)$', '') + 'Huge' } else { $p[0] }
                foreach ($v in 'Fast', '', 'Heavy') {
                    [void]$sb.AppendLine('  ParticleSystem'); [void]$sb.AppendLine("    Name = $sys$v")
                    [void]$sb.AppendLine("    Offset = X:0.0 Y:0.0 Z:$($p[1])"); [void]$sb.AppendLine('  End')
                }
                continue
            }
            if ($p[0] -eq 'light') {
                [void]$sb.AppendLine('  LightPulse'); [void]$sb.AppendLine('    Color = R:255 G:170 B:90')
                [void]$sb.AppendLine("    Radius = $($p[1])"); [void]$sb.AppendLine('    IncreaseTime = 0'); [void]$sb.AppendLine("    DecreaseTime = $($p[2])"); [void]$sb.AppendLine('  End')
                continue
            }
            if ($p[0] -eq 'sound') {
                [void]$sb.AppendLine('  Sound'); [void]$sb.AppendLine("    Name = $($p[1])"); [void]$sb.AppendLine('  End')
                continue
            }
            [void]$sb.AppendLine('  ParticleSystem'); [void]$sb.AppendLine("    Name = $($p[0])")
            if ($p.Count -gt 2 -and $p[2] -eq 'ground') { [void]$sb.AppendLine('    CreateAtGroundHeight = Yes') }
            elseif ([int]$p[1] -ne 0) { [void]$sb.AppendLine("    Offset = X:0.0 Y:0.0 Z:$($p[1])") }
            [void]$sb.AppendLine('  End')
        }
        [void]$sb.AppendLine('End')
    }
}
$out = Join-Path $PSScriptRoot 'Data\INI\FXList\ZHO_Explosions.ini'
[IO.File]::WriteAllText($out, ($sb.ToString() -replace "`r?`n", "`r`n"))
"wrote $out ($(@($rows).Count) explosions)"
