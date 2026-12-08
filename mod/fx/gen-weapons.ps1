# Zero Hour Online - writes the rocket trail / tank shot INI (our own work, GPL; see mod/fx/README.md)
#   .\mod\fx\gen-weapons.ps1   -> Data\INI\ParticleSystem\ZHO_Weapons.ini and Data\INI\FXList\ZHO_Weapons.ini
$root = Join-Path $PSScriptRoot 'Data\INI'
$sb = New-Object Text.StringBuilder
function L($s) { [void]$sb.AppendLine($s) }
L '; Zero Hour Online - thicker rocket trails and tank shots (our own work, GPL; see mod/fx/README.md)'
L ';'
L '; ZHO_HIGH_<EA system> / ZHO_ULTRA_<EA system> replace EA''s system of that name at FX quality High / Ultra'
L '; (ParticleSystemManager::zhoQualityTemplate); Classic and a game under load keep EA''s own. EA''s systems are'
L '; not changed. Rocket trails: one continuous ribbon of light grey smoke per missile (Type = STREAK, a point every'
L '; frame where the missile is), thin at the nozzle, widening as it ages, hanging for 4-5 seconds and drifting with'
L '; the same wind as the explosion smoke. A missile flies 10-20 world units per frame, so puffs (even one per'
L '; frame) show as separate balls; the streak renderer draws one band through all points. Each keeps a flare.'
L '; Tank shots: ZHO_TankShot* are added to EA''s tank gun FXLists by Data\INI\FXList\ZHO_Weapons.ini.'


# name, flare slave, head colour (the flame)
# The flare is a slave system, and the engine sizes a slave's particles as master size x slave size (EA's flares on
# our trail would be far too big), so we use our own ZHO_Flare_* systems. The ribbon starts 1.0 wide at the nozzle,
# so a flare's Size is its on-screen size.
$trails = @(
    @('MissileExhaust',                          'ZHO_Flare_Missile', 'R:255 G:200 B:140'),
    @('InfantryStingerMissileExhaust',           'ZHO_Flare_Stinger', 'R:255 G:200 B:140'),
    @('MissileDefenderMissileExhaust',           'ZHO_Flare_Stinger', 'R:255 G:200 B:140'),
    @('TowMissileExhaust',                       'ZHO_Flare_Tow',     'R:255 G:200 B:140'),
    @('AirF_RaptorMissileExhaust',               'ZHO_Flare_Raptor',  'R:255 G:230 B:120'),
    @('Chem_InfantryStingerMissileExhaust',      'ZHO_Flare_Missile', 'R:160 G:150 B:255'),
    @('Chem_InfantryStingerMissileExhaustGamma', 'ZHO_Flare_Missile', 'R:255 G:110 B:255')
)
# flare name, texture, size (on screen; a bit smaller than EA's original flare)
$flares = @(
    @('ZHO_Flare_Missile', 'EXLnzFlar2.tga', '7.00 9.00'),
    @('ZHO_Flare_Stinger', 'EXLnzFlar2.tga', '9.00 11.50'),
    @('ZHO_Flare_Tow',     'EXLnzFlar2.tga', '8.40 8.40'),
    @('ZHO_Flare_Raptor',  'EXLnzFlar4.tga', '5.00 6.30')
)
foreach ($fl in $flares) {
    L ''
    L "ParticleSystem $($fl[0])"
    L '  Priority = WEAPON_TRAIL'
    L '  IsOneShot = No'
    L '  Shader = ADDITIVE'
    L '  Type = PARTICLE'
    L "  ParticleName = $($fl[1])"
    L '  AngleZ = 0.00 0.00'
    L '  VelocityDamping = 1.00 1.00'
    L '  Gravity = 0.00'
    # the trail makes a point (and so a flare) every frame: 2 frames keeps about two flares on screen, as before
    L '  Lifetime = 2.00 2.00'
    L '  SystemLifetime = 0'
    L "  Size = $($fl[2])"
    L '  SizeRate = 0.00 0.00'
    L '  SizeRateDamping = 1.00 1.00'
    L '  Alpha1 = 1.00 1.00 0'
    L '  Alpha2 = 0.00 0.00 2'
    L '  Color1 = R:255 G:255 B:255 0'
    L '  Color2 = R:0 G:0 B:0 2'
    L '  BurstDelay = 0.00 0.00'
    L '  BurstCount = 1.00 1.00'
    L '  VelocityType = OUTWARD'
    L '  VelOutward = 0.00 0.00'
    L '  VelOutwardOther = 0.00 0.00'
    L '  VolumeType = POINT'
    L '  IsGroundAligned = No'
    L 'End'
}
# quality, lifetime (frames; one value so the points die in order and the ribbon shortens from its tail), alpha
foreach ($q in @(@('HIGH', 120, 0.74), @('ULTRA', 160, 0.82))) {
    foreach ($t in $trails) {
        $life = [int]$q[1]
        $a = [double]$q[2]
        $inv = [Globalization.CultureInfo]::InvariantCulture
        L ''
        L "ParticleSystem ZHO_$($q[0])_$($t[0])"
        L '  Priority = WEAPON_TRAIL'
        L '  IsOneShot = No'
        L '  Shader = ALPHA'
        L '  Type = STREAK'
        L '  ParticleName = ZHOfx_Trail.tga'
        L '  AngleZ = 0.00 0.00'
        L '  VelocityDamping = 0.97 0.97'
        L '  Gravity = 0.00'
        L "  SlaveSystem = $($t[1])"
        L '  SlavePosOffset = X:0.00 Y:0.00 Z:0.00'
        L "  Lifetime = $life.00 $life.00"
        L '  SystemLifetime = 0'
        L '  Size = 1.00 1.00'
        # widens fast near the missile, then slowly
        L '  SizeRate = 0.20 0.22'
        L '  SizeRateDamping = 0.975 0.975'
        L ("  Alpha1 = {0} {0} 0" -f $a.ToString('0.00', $inv))
        L ("  Alpha2 = {0} {1} {2}" -f ($a * 0.78).ToString('0.00', $inv), ($a * 0.82).ToString('0.00', $inv), [int]($life * 0.5))
        L "  Alpha3 = 0.00 0.00 $life"
        # rocket smoke is light: a whitish grey that greys a little as it spreads
        L "  Color1 = $($t[2]) 0"
        L '  Color2 = R:222 G:220 B:215 4'
        L "  Color3 = R:196 G:194 B:190 $life"
        L '  BurstDelay = 0.00 0.00'
        L '  BurstCount = 1.00 1.00'
        L '  DriftVelocity = X:0.10 Y:0.06 Z:0.03'
        L '  VelocityType = ORTHO'
        L '  VelOrthoX = -0.015 0.015'
        L '  VelOrthoY = -0.015 0.015'
        L '  VelOrthoZ = 0.00 0.015'
        L '  VolumeType = POINT'
        L '  IsGroundAligned = No'
        L 'End'
    }
}

L ''
L '; ---- tank shots: a heavy smoke blast out of the barrel, a dust kick on the ground, a hot flash ----'
L '; Velocities follow EA''s TankMuzzleFlashSmoke (OrientToObject: the muzzle bone''s axes).'
$shots = @(
    @('ZHO_TankShotSmoke', '4.00 4.00', '2.00 3.00', '0.40 0.70', '0.0 -2.6', '-2.4 2.4', '-1.4 -3.2', '90.00 130.00'),
    @('ZHO_TankShotSmokeSmall', '3.00 3.00', '1.50 2.20', '0.30 0.50', '0.0 -1.8', '-1.6 1.6', '-1.0 -2.2', '70.00 100.00')
)
foreach ($s in $shots) {
    $life = [int](($s[7] -split ' ')[1])
    L ''
    L "ParticleSystem $($s[0])"
    L '  Priority = WEAPON_EXPLOSION'
    L '  IsOneShot = No'
    L '  Shader = ALPHA'
    L '  Type = PARTICLE'
    L '  ParticleName = ZHOfx_Smoke.tga'
    L '  AngleZ = 0.00 6.28'
    L '  AngularRateZ = -0.03 0.03'
    L '  VelocityDamping = 0.86 0.90'
    L '  Gravity = 0.00'
    L "  Lifetime = $($s[7])"
    L '  SystemLifetime = 1'
    L "  Size = $($s[2])"
    L "  SizeRate = $($s[3])"
    L '  SizeRateDamping = 0.95 0.96'
    L '  Alpha1 = 0.78 0.85 0'
    L "  Alpha2 = 0.40 0.45 $([int]($life * 0.35))"
    L "  Alpha3 = 0.00 0.00 $life"
    L '  Color1 = R:255 G:225 B:170 0'
    L '  Color2 = R:72 G:67 B:62 4'
    L "  Color3 = R:100 G:95 B:89 $life"
    L '  BurstDelay = 99999.00 99999.00'
    L "  BurstCount = $($s[1])"
    L '  DriftVelocity = X:0.10 Y:0.06 Z:0.03'
    L '  VelocityType = ORTHO'
    L "  VelOrthoX = $($s[4])"
    L "  VelOrthoY = $($s[5])"
    L "  VelOrthoZ = $($s[6])"
    L '  VolumeType = POINT'
    L '  IsGroundAligned = No'
    L 'End'
}
foreach ($d in @(@('ZHO_TankShotDust', '8.00 10.00', '5.00 7.00', '0.70 1.10', '80.00 110.00'), @('ZHO_TankShotDustSmall', '6.00 8.00', '3.50 5.00', '0.50 0.80', '60.00 85.00'))) {
    $life = [int](($d[4] -split ' ')[1])
    L ''
    L "ParticleSystem $($d[0])"
    L '  Priority = WEAPON_EXPLOSION'
    L '  IsOneShot = No'
    L '  Shader = ALPHA'
    L '  Type = PARTICLE'
    L '  ParticleName = ZHOfx_Dust.tga'
    L '  AngleZ = 0.00 6.28'
    L '  AngularRateZ = -0.02 0.02'
    L '  VelocityDamping = 0.92 0.94'
    L '  Gravity = 0.00'
    L "  Lifetime = $($d[4])"
    L '  SystemLifetime = 1'
    L "  Size = $($d[2])"
    L '  SizeRate = 0.18 0.26'
    L '  SizeRateDamping = 0.97 0.98'
    L '  Alpha1 = 0.00 0.00 0'
    L '  Alpha2 = 0.38 0.45 6'
    L "  Alpha3 = 0.00 0.00 $life"
    L '  Color1 = R:196 G:170 B:132 0'
    L "  Color2 = R:180 G:160 B:130 $life"
    L '  BurstDelay = 99999.00 99999.00'
    L "  BurstCount = $($d[1])"
    L '  DriftVelocity = X:0.10 Y:0.06 Z:0.02'
    L '  VelocityType = OUTWARD'
    L "  VelOutward = $($d[3])"
    L '  VelOutwardOther = 0.10 0.25'
    L '  VolumeType = CYLINDER'
    L '  VolCylinderRadius = 3.00'
    L '  VolCylinderLength = 1.00'
    L '  IsHollow = No'
    L '  IsGroundAligned = No'
    L 'End'
}
[IO.File]::WriteAllText("$root\ParticleSystem\ZHO_Weapons.ini", ($sb.ToString() -replace "`r?`n", "`r`n"))

# FXList: tank guns
$fx = New-Object Text.StringBuilder
function F($s) { [void]$fx.AppendLine($s) }
F '; Zero Hour Online - thicker tank shots (our own work, GPL; see mod/fx/README.md)'
F '; FXListExtend adds our nuggets to EA''s tank gun FXLists (High and up). Systems: ParticleSystem\ZHO_Weapons.ini.'
foreach ($g in @(@('WeaponFX_GenericTankGun', ''), @('WeaponFX_GenericTankGunNoTracer', ''), @('WeaponFX_HeroicGenericTankGunNoTracer', ''),
                 @('WeaponFX_GenericTankGunNoTracerSmall', 'Small'), @('WeaponFX_HeroicGenericTankGunNoTracerSmall', 'Small'))) {
    F ''
    F "FXListExtend $($g[0]) HIGH"
    F '  ParticleSystem'; F "    Name = ZHO_TankShotSmoke$($g[1])"; F '    OrientToObject = Yes'; F '  End'
    F '  ParticleSystem'; F "    Name = ZHO_TankShotDust$($g[1])"; F '    CreateAtGroundHeight = Yes'; F '  End'
    F '  Sound'; F "    Name = ZHO_SndTankShot$($g[1])"; F '  End'
    F 'End'
}
[IO.File]::WriteAllText("$root\FXList\ZHO_Weapons.ini", ($fx.ToString() -replace "`r?`n", "`r`n"))
'ok'
