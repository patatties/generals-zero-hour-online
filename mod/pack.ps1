# Packs Zero Hour into ONE exe: the launcher (mod/launcher) with the whole game appended as a zho pak
# (mod/pak/zhopak.h). Also writes the update pak zh-online-<version>.pak: only our own GPL files (game exe,
# launcher), which mod/release-full.ps1 publishes on GitHub so every generals.exe updates itself.
#
# The full exe contains EA's game files: it is built OUTSIDE the repo (default %USERPROFILE%\GeneralsBuild\dist)
# and never goes to GitHub.
#
#   .\mod\pack.ps1                                   (game exe from %USERPROFILE%\GeneralsBuild\win32)
#   .\mod\pack.ps1 -GameDir <folder with generalszh.exe> -Out <dir> [-ExtractAll] [-SteamDir <ZH install>]
#
# -ExtractAll: for a game exe that cannot read the pak (no ZhoPak.cpp): the launcher writes the whole game to
# Documents\My Games\Command and Conquer Generals Zero Hour\game once and runs it from there.
param(
    [string]$GameDir = '',
    [string]$SteamDir = '',
    [string]$Out = '',
    [string]$HdTexDir = '',
    [switch]$NoHdTextures,
    [string]$RealismDir = '',
    [string]$TerrainDir = '',
    [switch]$NoRealism,
    [switch]$ExtractAll,
    [switch]$NoSteam
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent
$version = (Get-Content (Join-Path $PSScriptRoot 'VERSION') -Raw).Trim()
if (-not $GameDir) { $GameDir = Join-Path $env:USERPROFILE 'GeneralsBuild\win32\GeneralsMD\Release' }
if (-not $Out) { $Out = Join-Path $env:USERPROFILE 'GeneralsBuild\dist' }
New-Item -ItemType Directory -Force $Out | Out-Null
$gameExe = Join-Path $GameDir 'generalszh.exe'
if (-not (Test-Path $gameExe)) { throw "$gameExe not found: build first (mod\build.ps1)" }

# ---- the Zero Hour install (Steam): EA's files come from there, read only
function Find-ZeroHour {
    $roots = @()
    $steam = (Get-ItemProperty 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SteamPath
    if ($steam) {
        $roots += $steam
        $vdf = Join-Path $steam 'steamapps\libraryfolders.vdf'
        if (Test-Path $vdf) { $roots += (Select-String -Path $vdf -Pattern '"path"\s+"([^"]+)"' | ForEach-Object { $_.Matches[0].Groups[1].Value -replace '\\\\', '\' }) }
    }
    $roots += "${env:ProgramFiles(x86)}\Steam"
    foreach ($r in $roots | Select-Object -Unique) {
        $d = Join-Path $r 'steamapps\common\Command & Conquer Generals - Zero Hour'
        if (Test-Path (Join-Path $d 'INIZH.big')) { return $d }
    }
    $reg = (Get-ItemProperty 'HKLM:\SOFTWARE\WOW6432Node\Electronic Arts\EA Games\Command and Conquer Generals Zero Hour' -ErrorAction SilentlyContinue).installpath
    if ($reg -and (Test-Path (Join-Path $reg 'INIZH.big'))) { return $reg.TrimEnd('\') }
    throw 'Zero Hour install not found: pass -SteamDir'
}
if (-not $SteamDir) { $SteamDir = Find-ZeroHour }
$SteamDir = $SteamDir.TrimEnd('\')
foreach ($need in 'INIZH.big', 'ZH_Generals\INI.big', 'mss32.dll', 'binkw32.dll') {
    if (-not (Test-Path (Join-Path $SteamDir $need))) { throw "$SteamDir is not a complete Zero Hour install ($need missing)" }
}
"Zero Hour: $SteamDir"

# ---- the tools (launcher, zhopack): llvm-mingw when there, else MSVC
. (Join-Path $PSScriptRoot 'tools.ps1')
$tools = Join-Path $Out 'tools'
Build-ZhoTools -Repo $repo -Version $version -OutDir $tools
$launcher = Join-Path $tools 'launcher.exe'
$zhopack = Join-Path $tools 'zhopack.exe'

# ---- the file list: "<flags>\t<source>\t<name in the pak>"
$F_EXTRACT = 1; $F_MOD = 2; $F_LAUNCHER = 4   # zhopak.h entry flags
$lines = New-Object System.Collections.Generic.List[string]
$names = @{}
function Add-File([int]$flags, [string]$src, [string]$name) {
    $key = $name.ToLowerInvariant()
    if ($names.ContainsKey($key)) { return }
    $names[$key] = 1
    $lines.Add("$flags`t$src`t$name")
}
function Add-Tree([int]$flags, [string]$dir, [string]$prefix, [string[]]$exclude = @()) {
    if (-not (Test-Path $dir)) { return }
    $base = (Resolve-Path $dir).Path.TrimEnd('\')
    Get-ChildItem $base -Recurse -File | Sort-Object FullName | ForEach-Object {
        $rel = $_.FullName.Substring($base.Length + 1)
        foreach ($x in $exclude) { if ($rel -like $x) { return } }
        Add-File $flags $_.FullName ($prefix + $rel)
    }
}

# our files first (a name is taken once: ours win over EA's)
Add-File ($F_EXTRACT -bor $F_MOD) $gameExe 'generalszh.exe'
Get-ChildItem $GameDir -Filter *.dll -File -ErrorAction SilentlyContinue | ForEach-Object { Add-File ($F_EXTRACT -bor $F_MOD) $_.FullName $_.Name }

# our explosion effects (mod/fx): extra INI (Data\INI\FXList\, Data\INI\ParticleSystem\) and the particle
# textures make-textures.ps1 generates. All our own, so they go into the update pak too.
$fxArt = Join-Path $repo 'build\fx-art'
& (Join-Path $PSScriptRoot 'fx\make-textures.ps1') -Out $fxArt | Out-Null
Add-Tree $F_MOD (Join-Path $PSScriptRoot 'fx\Data') 'Data\'
Add-Tree $F_MOD $fxArt ''
# and the explosion sound layers make-sounds.ps1 synthesizes (Data\Audio\Sounds\zho_*.wav)
$fxSounds = Join-Path $repo 'build\fx-sounds'
& (Join-Path $PSScriptRoot 'fx\make-sounds.ps1') -Out $fxSounds | Out-Null
Add-Tree $F_MOD $fxSounds ''

# EA's programs and the files the game opens with Windows calls (not through its file system): as files
foreach ($f in 'mss32.dll', 'binkw32.dll', 'Install_Final.bmp') { Add-File $F_EXTRACT (Join-Path $SteamDir $f) $f }
Add-Tree $F_EXTRACT (Join-Path $SteamDir 'MSS') 'MSS\'
# Valve's steam_api.dll from the Steam install: Online play (engine GameNetwork/Steam) loads it from next to
# the game exe, i.e. the run folder (falls back to a Steam install of Zero Hour). Required: a pack without it
# shows "steam_api.dll is missing" under Online; -NoSteam packs anyway. The game is x86, so the DLL must be too.
# steam_appid.txt (2732960 = Zero Hour, as Steam.ini's default; 480 = Spacewar only as an override) goes along: Steam reads it from the working directory.
$steamApi = Join-Path $SteamDir 'steam_api.dll'
if (Test-Path $steamApi) {
    $b = [System.IO.File]::ReadAllBytes($steamApi)
    $pe = [BitConverter]::ToInt32($b, 60)
    if ([BitConverter]::ToUInt16($b, $pe + 4) -ne 0x14c) { throw "$steamApi is not a 32-bit DLL" }
    Add-File $F_EXTRACT $steamApi 'steam_api.dll'
    $appIdFile = Join-Path $Out 'steam_appid.txt'
    [System.IO.File]::WriteAllText($appIdFile, '2732960')
    Add-File $F_EXTRACT $appIdFile 'steam_appid.txt'
} elseif ($NoSteam) { Write-Warning "steam_api.dll not found in ${SteamDir}: Online (Steam) will not work" }
else { throw "steam_api.dll not found in ${SteamDir}: Online (Steam) needs it (pass -NoSteam to pack without)" }

# EA's data: read from the exe by the game (engine ZhoPak.cpp)
$dataFlags = if ($ExtractAll) { $F_EXTRACT } else { 0 }
# Only the archives Steam ships: tools such as GenPatcher leave extra ones (310_ExpandedLANLobbyMenu.big,
# 990_DecalsZH.big, CustomContentMaps.big) that Steam keeps after a reinstall; they change the game.
$vanillaBig = 'AudioEnglishZH', 'AudioZH', 'EnglishZH', 'gensecZH', 'INIZH', 'MapsZH', 'Music', 'MusicZH', 'PatchData',
    'PatchINI', 'PatchWindow', 'PatchZH', 'ShadersZH', 'SpeechEnglishZH', 'SpeechZH', 'TerrainZH', 'TexturesZH',
    'W3DEnglishZH', 'W3DZH', 'WindowZH' | ForEach-Object { "$_.big" }
Get-ChildItem $SteamDir -Filter *.big -File | Sort-Object Name | ForEach-Object {
    $lang = $_.Name -match '^(Audio|Speech|W3D)?(English|German|French|Spanish|Italian|Korean|Chinese|Brazilian|Polish)ZH\.big$'
    if ($vanillaBig -contains $_.Name -or $lang) { Add-File $dataFlags $_.FullName $_.Name }
    else { Write-Warning "not Zero Hour's own, left out: $($_.Name)" }
}
foreach ($f in 'langdata.dat') { if (Test-Path (Join-Path $SteamDir $f)) { Add-File $dataFlags (Join-Path $SteamDir $f) $f } }
# Windows loads the mouse cursors itself (LoadCursorFromFile on data\cursors\*.ani, relative to the run folder)
# and cannot read them from the pak: they go to disk, or the game has no mouse cursor at all.
Add-Tree $F_EXTRACT (Join-Path $SteamDir 'Data\Cursors') 'Data\Cursors\'
Add-Tree $dataFlags (Join-Path $SteamDir 'Data') 'Data\'
# the original Generals' archives, which Zero Hour needs too, where Steam has them (the engine's recursive *.big search)
Get-ChildItem (Join-Path $SteamDir 'ZH_Generals') -Filter *.big -File | Sort-Object Name | ForEach-Object { Add-File $dataFlags $_.FullName ('ZH_Generals\' + $_.Name) }
Add-Tree $dataFlags (Join-Path $SteamDir 'ZH_Generals\Data') 'ZH_Generals\Data\'

# custom maps bundled with the mod (mod/maps/fetch-maps.ps1 puts them in build\bundled-maps; the game
# copies missing ones to the profile's Maps folder at start)
Add-Tree $dataFlags (Join-Path $repo 'build\bundled-maps') 'BundledMaps\'
# textures and models some bundled maps need (fetch-maps.ps1 converts them into build\bundled-art\Art\...);
# the game reads them from the pak as Art\Terrain\..., Art\Textures\..., Art\W3D\...
Add-Tree $dataFlags (Join-Path $repo 'build\bundled-art') ''
# where the maps of the mapset come from (URLs + sha256, no map files): ours, so it also goes into the update pak.
# An exe that updated itself downloads the maps of a newer mapset from there (engine MapDownloads.cpp).
$mapSources = Join-Path $repo 'build\map-sources\maps.sources'
if (Test-Path $mapSources) { Add-File $F_MOD $mapSources 'BundledMaps\maps.sources' }
else { Write-Warning "no $mapSources (run mod\maps\fetch-maps.ps1): exes that update themselves will not download new maps" }

# HD textures (mod/hdtex/build-hdtex.ps1, outside the repo): EA's textures upscaled, as HDTextures\Art\Textures\x.dds.zl.
# They are NOT in the exe (Windows does not start an exe of 4 GB or more) but in their own content pak,
# zh-content-hdtex.pak, published as an asset of the GitHub release "content" and delivered next to generals.exe
# (release-full.ps1). The launcher brings it into the profile, only what changed (launcher.c "content paks"),
# from next to the exe or else from GitHub; the game reads it from there and uses
# the textures unless the pre-launcher's switch is off (ZHO_HDTEX=0, engine ZhoPak.cpp).
if (-not $HdTexDir) { $HdTexDir = Join-Path $env:USERPROFILE 'GeneralsBuild\hdtex\out' }
$hdPak = Join-Path $Out 'zh-content-hdtex.pak'
$hdLines = New-Object System.Collections.Generic.List[string]
if (-not $NoHdTextures -and -not $ExtractAll -and (Test-Path (Join-Path $HdTexDir 'HDTextures'))) {
    $hdFirst = $lines.Count
    Add-Tree 0 (Join-Path $HdTexDir 'HDTextures') 'HDTextures\'
    $hdLines.AddRange($lines.GetRange($hdFirst, $lines.Count - $hdFirst))
    $lines.RemoveRange($hdFirst, $lines.Count - $hdFirst)
    "HD textures: $($hdLines.Count) from $HdTexDir -> $hdPak"
} else {
    if (-not $NoHdTextures) { Write-Warning "no HD textures in $HdTexDir (mod\hdtex\build-hdtex.ps1): no zh-content-hdtex.pak" }
    if (Test-Path $hdPak) { Remove-Item -LiteralPath $hdPak }   # not an old one next to a new exe
}

# Real-units (tools/realism/build.ps1, outside the repo): generated models of real vehicles (same bones, visual
# only) in zh-content-realism.pak, a content pak like the HD textures (next to generals.exe, GitHub release
# "content"). The game mounts it only while the pre-launcher's Real-units is on (ZHO_REALISM=1, engine
# Common/ZhoRealUnits.h); off, it reads exactly what it did without it.
if (-not $RealismDir) { $RealismDir = Join-Path $env:USERPROFILE 'GeneralsBuild\realism' }
$rmPak = Join-Path $Out 'zh-content-realism.pak'
$rmSrc = Join-Path $RealismDir 'zh-content-realism.pak'
if (-not $NoRealism -and -not $ExtractAll -and (Test-Path $rmSrc)) {
    $stamp = Join-Path $RealismDir 'realism-source.txt'
    $now = & (Join-Path $repo 'tools\realism\build.ps1') -SourceHash
    if (-not (Test-Path $stamp) -or (Get-Content $stamp -Raw).Trim() -ne $now) {
        Write-Warning "$rmSrc was built from other tools\realism sources: run tools\realism\build.ps1 (release-full.ps1 does)"
    }
    if ((Resolve-Path $RealismDir).Path -ne (Resolve-Path $Out).Path) { Copy-Item $rmSrc $rmPak -Force }
    "Real-units: $rmSrc -> $rmPak"
} else {
    if (-not $NoRealism) { Write-Warning "no $rmSrc (tools\realism\build.ps1): no zh-content-realism.pak, Real-units shows the original models" }
    if (Test-Path $rmPak) { Remove-Item -LiteralPath $rmPak }   # not an old one next to a new exe
}

# HD terrain (mod/hdtex/terrain-hd.py + terrain-pack.py, outside the repo): EA's terrain tiles recreated at 4x, as
# HDTerrain4\Art\Terrain\x.tga.zl (at 2x: HDTerrain\...), in zh-content-realism-terrain.pak. Peter wants it under
# Real-units: the name starts with zh-content-realism, so the game mounts it only while Real-units is on
# (ZhoRealUnits.h); the engine then draws the terrain at 128 (64) texels a cell (TileData.cpp; also off with the HD
# switch, ZHO_HDTEX=0). Default: terrain\out4wang (4x with the ground as Wang tiles: terrain-pack.py --wang) when it
# is there, else terrain\out4 (4x), else terrain\out (2x).
if (-not $TerrainDir) {
    $TerrainDir = Join-Path $env:USERPROFILE 'GeneralsBuild\hdtex\terrain\out4wang'
    if (-not (Test-Path $TerrainDir)) { $TerrainDir = Join-Path $env:USERPROFILE 'GeneralsBuild\hdtex\terrain\out4' }
    if (-not (Test-Path $TerrainDir)) { $TerrainDir = Join-Path $env:USERPROFILE 'GeneralsBuild\hdtex\terrain\out' }
}
$trPak = Join-Path $Out 'zh-content-realism-terrain.pak'
$trLines = New-Object System.Collections.Generic.List[string]
$trSet = if (Test-Path (Join-Path $TerrainDir 'HDTerrain4')) { 'HDTerrain4' } else { 'HDTerrain' }
if (-not $NoRealism -and -not $ExtractAll -and (Test-Path (Join-Path $TerrainDir $trSet))) {
    $trFirst = $lines.Count
    Add-Tree 0 (Join-Path $TerrainDir $trSet) "$trSet\"
    $trLines.AddRange($lines.GetRange($trFirst, $lines.Count - $trFirst))
    $lines.RemoveRange($trFirst, $lines.Count - $trFirst)
    "HD terrain: $($trLines.Count) from $TerrainDir -> $trPak"
} elseif (Test-Path $trPak) { Remove-Item -LiteralPath $trPak }

# Windows does not start an exe file of 4 GB or more ("not a valid application for this OS platform")
$limit = 4294967295 - 64MB   # room for the launcher stub and the pak's tables
$total = (Get-Item $launcher).Length
foreach ($l in $lines) { $total += (Get-Item -LiteralPath $l.Split("`t")[1]).Length }
if ($total -gt $limit) { throw ("the exe would be {0:N0} MB: Windows does not run an exe of 4 GB or more (big extras go in a content pak)" -f ($total / 1MB)) }
"exe about {0:N0} MB" -f ($total / 1MB)

$list = Join-Path $Out 'generals.list'
[IO.File]::WriteAllLines($list, $lines)
"$($lines.Count) files"

# ---- the one-file game
$full = Join-Path $Out 'generals.exe'
$packArgs = @('pack', $full, $list, '--stub', $launcher, '--version', $version)
if ($ExtractAll) { $packArgs += '--extract-all' }
& $zhopack @packArgs
if ($LASTEXITCODE) { throw 'zhopack failed (full exe)' }

# ---- the update pak: our files only (+ the launcher), never EA's
$ulines = New-Object System.Collections.Generic.List[string]
foreach ($l in $lines) { $p = $l.Split("`t"); if ([int]$p[0] -band $F_MOD) { $ulines.Add($l) } }
$ulines.Add("$($F_MOD -bor $F_LAUNCHER)`t$launcher`tzho-launcher.exe")
$ulist = Join-Path $Out 'update.list'
[IO.File]::WriteAllLines($ulist, $ulines)
$upd = Join-Path $Out "zh-online-$version.pak"
& $zhopack pack $upd $ulist --version $version
if ($LASTEXITCODE) { throw 'zhopack failed (update pak)' }

# ---- content paks: big extras next to the exe (no stub, any size)
if ($hdLines.Count) {
    $hlist = Join-Path $Out 'hdtex.list'
    [IO.File]::WriteAllLines($hlist, $hdLines)
    # a fixed footer version, not the mod's: the same textures give the same bytes (SHA-256), so release-full.ps1
    # uploads the pak and players download it only when the textures changed (the launcher ignores this version)
    & $zhopack pack $hdPak $hlist --version content
    if ($LASTEXITCODE) { throw 'zhopack failed (HD textures content pak)' }
}
if ($trLines.Count) {
    $tlist = Join-Path $Out 'hdterrain.list'
    [IO.File]::WriteAllLines($tlist, $trLines)
    & $zhopack pack $trPak $tlist --version content
    if ($LASTEXITCODE) { throw 'zhopack failed (HD terrain content pak)' }
}
"built $full and $upd (version $version)$(if ($hdLines.Count) { " and $hdPak" })"
