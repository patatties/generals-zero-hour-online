# Downloads the custom map packs listed in mod/maps/manifest.json, checks their sha256 and lays the maps out in
# build/bundled-maps/<Map>/<Map>.map (+ .tga, map.ini, map.str, ...) for the pack step, which puts that folder
# into generals.exe under BundledMaps\. The engine (BundledMaps.cpp) copies them into <user data>\Maps\ on first start.
#
# Other sources (manifest "mapSources": tournament map packs and single maps that are not in a GenPatcher pack) are
# downloaded one by one too; only the maps listed for them are taken, and laid out the same way.
#
# The extra art some pack maps need (ZH/BIG/Art in the pack: .webp/.avif images and .W3D models) is converted to
# .tga by convert-art.ps1 and written to build/bundled-art/Art/..., which the pack step puts into generals.exe as
# Art\... . The game reads it from there; it is not copied to the user's profile.
#
# It also writes build/map-sources/maps.sources (URLs, sha256 and map lists, no map files), which the pack step puts
# into the update pak as BundledMaps\maps.sources: an exe that updated itself downloads the maps of a newer mapset
# from there (MapDownloads.cpp). -SourcesOnly writes just that file.
#
# Map files never go into the repository: build/ is gitignored. Run from anywhere:
#   powershell -ExecutionPolicy Bypass -File mod\maps\fetch-maps.ps1 [-OutDir <dir>] [-ArtDir <dir>] [-SourcesDir <dir>] [-CacheDir <dir>] [-Offline] [-SourcesOnly]
param(
    [string]$OutDir,
    [string]$ArtDir,
    [string]$SourcesDir,
    [string]$CacheDir,
    [switch]$Offline,     # use only what is already in the cache, never download
    [switch]$SourcesOnly  # only write maps.sources
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
if (-not $OutDir)     { $OutDir     = Join-Path $repo 'build\bundled-maps' }
if (-not $ArtDir)     { $ArtDir     = Join-Path $repo 'build\bundled-art' }
if (-not $SourcesDir) { $SourcesDir = Join-Path $repo 'build\map-sources' }
if (-not $CacheDir)   { $CacheDir   = Join-Path $repo 'build\maps-cache' }
$manifest = Get-Content (Join-Path $PSScriptRoot 'manifest.json') -Raw | ConvertFrom-Json

# The packs are 7z archives. Windows 11's own tar.exe (libarchive) reads 7z; 7-Zip is used when it is installed.
function Expand-Pack([string]$archive, [string]$dest) {
    $sevenZip = @("$env:ProgramFiles\7-Zip\7z.exe", "${env:ProgramFiles(x86)}\7-Zip\7z.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
    if ($sevenZip) {
        & $sevenZip x -y "-o$dest" $archive | Out-Null
    } else {
        & "$env:SystemRoot\System32\tar.exe" -xf $archive -C $dest
    }
    if ($LASTEXITCODE) { throw "extracting $archive failed ($LASTEXITCODE)" }
}

function Get-Sha256([string]$path) { (Get-FileHash $path -Algorithm SHA256).Hash.ToLower() }

# The engine lists map folders with FindFirstFile("*."), which skips folder names that contain a dot, and the game
# expects Maps\<Name>\<Name>.map. So a dot in a map name becomes "_", in the folder and in the files named after it.
function Get-InstallName([string]$map) { $map.Replace('.', '_') }

function Copy-MapFolder([string]$src, [string]$outDir, [string]$map) {
    $name = Get-InstallName $map
    $dst = Join-Path $outDir $name
    if (Test-Path -LiteralPath $dst) { throw "two maps would install as '$name'" }
    Copy-Item -LiteralPath $src -Destination $dst -Recurse
    # Subfolders are searched the same way, so they lose their dots too (deepest first).
    Get-ChildItem -LiteralPath $dst -Recurse -Directory | Sort-Object { $_.FullName.Length } -Descending |
        Where-Object { $_.Name.Contains('.') } |
        ForEach-Object { Rename-Item -LiteralPath $_.FullName -NewName (Get-InstallName $_.Name) }
    if ($name -ne $map) {
        Get-ChildItem -LiteralPath $dst -File | Where-Object { [IO.Path]::GetFileNameWithoutExtension($_.Name) -eq $map } |
            ForEach-Object { Rename-Item -LiteralPath $_.FullName -NewName ($name + $_.Extension) }
        Write-Host "  renamed '$map' -> '$name'"
    }
    return $dst
}

# The allowed files of a map from mapSources: map data and text only (.wak = the map's water waves). Anything else in
# the archive (exe, dll, scripts, replays, screenshots in other formats) is left behind. The game's own map download
# (MapDownloadsCore.cpp) uses the same list.
$MapFileTypes = '.map', '.tga', '.ini', '.str', '.txt', '.wak'

function Get-Download([string]$id, [string[]]$urls, [string]$sha256, [string]$file) {
    if ((Test-Path -LiteralPath $file) -and (Get-Sha256 $file) -eq $sha256) { return }
    if ($Offline) { throw "${id}: not in cache ($file) and -Offline was given" }
    foreach ($url in $urls) {
        if (-not $url) { continue }
        Write-Host "${id}: downloading $url"
        try {
            $ProgressPreference = 'SilentlyContinue'
            Invoke-WebRequest -Uri $url -OutFile "$file.part" -UseBasicParsing -UserAgent 'zh-online-fetch-maps'
            if ((Get-Sha256 "$file.part") -eq $sha256) { Move-Item -Force "$file.part" $file; return }
            Write-Warning "${id}: sha256 mismatch from $url (the file was changed upstream? update manifest.json)"
        } catch { Write-Warning "${id}: $url failed: $($_.Exception.Message)" }
        Remove-Item -Force "$file.part" -ErrorAction SilentlyContinue
    }
    throw "${id}: no source gave a file with sha256 $sha256"
}

# Unpacks one download (a map pack or a single .map) into its own new, empty folder. Nothing in it is run.
function Expand-Source($src, [string]$archive, [string]$raw) {
    if (Test-Path -LiteralPath $raw) { Remove-Item -LiteralPath $raw -Recurse -Force }
    New-Item -ItemType Directory -Force $raw | Out-Null
    if ($src.archive -eq 'map') { Copy-Item -LiteralPath $archive -Destination (Join-Path $raw "$(@($src.maps)[0].map).map") }
    else { Expand-Pack $archive $raw }
}

# Copies only the map's own files ($MapFileTypes, from the .map's folder only) out of an unpacked download into
# <stageRoot>\<map>, ready for Copy-MapFolder. Files named after the .map (.map, preview .tga, .txt) take the install
# name $map. $mapFile (relative to the download) picks the .map when there is more than one. Returns the staging folder.
function Get-SourceMap([string]$id, [string]$raw, [string]$map, [string]$mapFile, [string]$stageRoot) {
    $maps = @(Get-ChildItem -LiteralPath $raw -Recurse -File -Filter *.map | Where-Object Extension -eq '.map')
    if ($mapFile) {
        $want = $mapFile.Replace('/', '\')
        $maps = @($maps | Where-Object { $_.FullName.Substring($raw.TrimEnd('\').Length + 1) -eq $want })
    }
    if ($maps.Count -ne 1) { throw "${id}: expected one .map for '$map', found $($maps.Count) (check mapFile in manifest.json)" }
    $mapBase = $maps[0].BaseName
    $stage = Join-Path $stageRoot $map
    if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Recurse -Force }
    New-Item -ItemType Directory -Force $stage | Out-Null
    foreach ($f in Get-ChildItem -LiteralPath $maps[0].DirectoryName -File) {
        if ($MapFileTypes -notcontains $f.Extension.ToLowerInvariant()) { Write-Host "  ${id}: left out $($f.Name)"; continue }
        $name = if ($f.BaseName -eq $mapBase) { $map + $f.Extension.ToLowerInvariant() } else { $f.Name }
        Copy-Item -LiteralPath $f.FullName -Destination (Join-Path $stage $name)
    }
    return $stage
}

# maps.sources: the manifest for the game's own map download (MapDownloadsCore.h has the format). It goes into the
# update pak, so an exe that updated itself fetches the maps of a newer mapset from these sources. No map files in it.
function ConvertTo-MapSources($manifest) {
    $lines = New-Object System.Collections.Generic.List[string]
    $lines.Add('zho-map-sources 1')
    $lines.Add('# made by mod/maps/fetch-maps.ps1 from mod/maps/manifest.json')
    $lines.Add("mapset $($manifest.mapsetVersion)")
    $sources = @()
    foreach ($pack in $manifest.packs) {
        if (-not $pack.enabled -or -not $pack.maps) { continue }
        $sources += [pscustomobject]@{ id = $pack.id; format = '7z'; size = $pack.size; sha256 = $pack.sha256
            urls = @($pack.url) + @($pack.mirrors)
            maps = @($pack.maps | ForEach-Object { [pscustomobject]@{ name = (Get-InstallName $_); folder = "ZH\Maps\$_"; base = $_ } }) }
    }
    foreach ($src in $manifest.mapSources) {
        if (-not $src.enabled) { continue }
        $maps = foreach ($m in $src.maps) {
            if (-not $m.mapFile) { throw "$($src.id): '$($m.map)' needs mapFile for maps.sources" }
            $file = $m.mapFile.Replace('/', '\')
            $folder = if ($file.Contains('\')) { $file.Substring(0, $file.LastIndexOf('\')) } else { '' }
            [pscustomobject]@{ name = (Get-InstallName $m.map); folder = $folder; base = [IO.Path]::GetFileNameWithoutExtension($file) }
        }
        $sources += [pscustomobject]@{ id = $src.id; format = $src.archive; size = $src.size; sha256 = $src.sha256
            urls = @($src.url) + @($src.mirrors); maps = @($maps) }
    }
    foreach ($s in $sources) {
        if ($s.format -notin '7z', 'zip', 'rar', 'map') { throw "$($s.id): format '$($s.format)' cannot be downloaded by the game" }
        $lines.Add('')
        $lines.Add("source $($s.id) $($s.format) $($s.size) $($s.sha256)")
        foreach ($u in $s.urls) { if ($u) { $lines.Add("url $u") } }
        foreach ($m in $s.maps) {
            foreach ($v in $m.name, $m.folder, $m.base) { if ($v.Contains('|')) { throw "'$v' contains '|'" } }
            $lines.Add("map $($m.name)|$($m.folder)|$($m.base)")
        }
        $lines.Add('end')
    }
    return ($lines -join "`n") + "`n"
}

. (Join-Path $PSScriptRoot 'convert-art.ps1')

# Dot-sourced (by the tests in mod/maps/test/): only define the functions above.
if ($MyInvocation.InvocationName -eq '.') { return }

New-Item -ItemType Directory -Force $SourcesDir | Out-Null
$sourcesFile = Join-Path $SourcesDir 'maps.sources'
[IO.File]::WriteAllText($sourcesFile, (ConvertTo-MapSources $manifest), (New-Object Text.UTF8Encoding $false))
Write-Host "map sources for the game's own download -> $sourcesFile"
if ($SourcesOnly) { return }

New-Item -ItemType Directory -Force $CacheDir | Out-Null
foreach ($d in $OutDir, $ArtDir) {
    if (Test-Path $d) { Remove-Item -Recurse -Force $d }
    New-Item -ItemType Directory -Force $d | Out-Null
}

$total = 0; $totalBytes = 0; $renamed = 0; $art = 0
function Add-Map([string]$src, [string]$map) {
    $dst = Copy-MapFolder $src $OutDir $map
    if ((Split-Path $dst -Leaf) -ne $map) { $script:renamed++ }
    $script:totalBytes += (Get-ChildItem -LiteralPath $dst -Recurse -File | Measure-Object Length -Sum).Sum
    $script:total++
}

foreach ($pack in $manifest.packs) {
    if (-not $pack.enabled -or -not $pack.maps) { continue }
    $archive = Join-Path $CacheDir "$($pack.id).dat"
    Get-Download $pack.id (@($pack.url) + @($pack.mirrors)) $pack.sha256 $archive

    $unpacked = Join-Path $CacheDir $pack.id
    if (Test-Path $unpacked) { Remove-Item -Recurse -Force $unpacked }
    New-Item -ItemType Directory -Force $unpacked | Out-Null
    Expand-Pack $archive $unpacked

    foreach ($map in $pack.maps) {
        $src = Join-Path $unpacked "ZH\Maps\$map"
        if (-not (Test-Path -LiteralPath (Join-Path $src "$map.map"))) { throw "$($pack.id): '$map' has no $map.map" }
        Add-Map $src $map
    }
    Write-Host ("{0}: {1} maps ({2})" -f $pack.id, @($pack.maps).Count, $pack.name)

    # textures and models the pack's maps use (GenPatcher turns these into a .big; we put them in the pak)
    $packArt = Join-Path $unpacked 'ZH\BIG\Art'
    if (Test-Path $packArt) {
        Write-Host "$($pack.id): converting map art"
        $art += Convert-MapArt -Source $packArt -Dest (Join-Path $ArtDir 'Art')
    }
}

# Other sources (manifest "mapSources": tournament map packs and single maps that are not in a GenPatcher pack).
# Every download is unpacked into its own new, empty folder; only the listed maps, and only map files, are taken.
foreach ($src in $manifest.mapSources) {
    if (-not $src.enabled) { continue }
    $file = Join-Path $CacheDir "src-$($src.id).$($src.archive)"
    Get-Download $src.id (@($src.url) + @($src.mirrors)) $src.sha256 $file
    $raw = Join-Path $CacheDir "src-$($src.id)"
    Expand-Source $src $file $raw
    foreach ($m in $src.maps) {
        $stage = Get-SourceMap $src.id $raw $m.map $m.mapFile (Join-Path $CacheDir "stage-$($src.id)")
        Add-Map $stage $m.map
    }
    Write-Host ("{0}: {1} maps ({2})" -f $src.id, @($src.maps).Count, $src.name)
}

# The engine reinstalls only when this differs from <user data>\bundled-maps.version.
Set-Content -Path (Join-Path $OutDir 'bundled-maps.version') -Value $manifest.mapsetVersion -Encoding ascii -NoNewline
Write-Host ("{0} maps ({4} renamed because of a dot), {1:N1} MB, mapset {2} -> {3}; {5} art files -> {6}" -f $total, ($totalBytes / 1MB), $manifest.mapsetVersion, $OutDir, $renamed, $art, $ArtDir)
