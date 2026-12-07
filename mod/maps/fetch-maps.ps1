# Downloads the custom map packs listed in mod/maps/manifest.json, checks their sha256 and lays the maps out in
# build/bundled-maps/<Map>/<Map>.map (+ .tga, map.ini, map.str, ...) for the pack step, which puts that folder
# into generals.exe under BundledMaps\. The engine (BundledMaps.cpp) copies them into <user data>\Maps\ on first start.
#
# Map files never go into the repository: build/ is gitignored. Run from anywhere:
#   powershell -ExecutionPolicy Bypass -File mod\maps\fetch-maps.ps1 [-OutDir <dir>] [-CacheDir <dir>] [-Offline]
param(
    [string]$OutDir,
    [string]$CacheDir,
    [switch]$Offline      # use only what is already in the cache, never download
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
if (-not $OutDir)   { $OutDir   = Join-Path $repo 'build\bundled-maps' }
if (-not $CacheDir) { $CacheDir = Join-Path $repo 'build\maps-cache' }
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

# Dot-sourced (by mod/maps/test/test-fetch-rename.ps1): only define the functions above.
if ($MyInvocation.InvocationName -eq '.') { return }

New-Item -ItemType Directory -Force $CacheDir | Out-Null
if (Test-Path $OutDir) { Remove-Item -Recurse -Force $OutDir }
New-Item -ItemType Directory -Force $OutDir | Out-Null

$total = 0; $totalBytes = 0; $renamed = 0
foreach ($pack in $manifest.packs) {
    if (-not $pack.enabled -or -not $pack.maps) { continue }
    $archive = Join-Path $CacheDir "$($pack.id).dat"

    if (-not (Test-Path $archive) -or (Get-Sha256 $archive) -ne $pack.sha256) {
        if ($Offline) { throw "$($pack.id): not in cache ($archive) and -Offline was given" }
        $ok = $false
        foreach ($url in @($pack.url) + @($pack.mirrors)) {
            Write-Host "$($pack.id): downloading $url"
            try {
                $ProgressPreference = 'SilentlyContinue'
                Invoke-WebRequest -Uri $url -OutFile "$archive.part" -UseBasicParsing
                if ((Get-Sha256 "$archive.part") -eq $pack.sha256) { Move-Item -Force "$archive.part" $archive; $ok = $true; break }
                Write-Warning "$($pack.id): sha256 mismatch from $url (the pack was updated upstream? update manifest.json)"
            } catch { Write-Warning "$($pack.id): $url failed: $($_.Exception.Message)" }
            Remove-Item -Force "$archive.part" -ErrorAction SilentlyContinue
        }
        if (-not $ok) { throw "$($pack.id): no source gave a file with sha256 $($pack.sha256)" }
    }

    $unpacked = Join-Path $CacheDir $pack.id
    if (Test-Path $unpacked) { Remove-Item -Recurse -Force $unpacked }
    New-Item -ItemType Directory -Force $unpacked | Out-Null
    Expand-Pack $archive $unpacked

    foreach ($map in $pack.maps) {
        $src = Join-Path $unpacked "ZH\Maps\$map"
        if (-not (Test-Path -LiteralPath (Join-Path $src "$map.map"))) { throw "$($pack.id): '$map' has no $map.map" }
        $dst = Copy-MapFolder $src $OutDir $map
        if ((Split-Path $dst -Leaf) -ne $map) { $renamed++ }
        $totalBytes += (Get-ChildItem -LiteralPath $dst -Recurse -File | Measure-Object Length -Sum).Sum
        $total++
    }
    Write-Host ("{0}: {1} maps ({2})" -f $pack.id, @($pack.maps).Count, $pack.name)
}

# The engine reinstalls only when this differs from <user data>\bundled-maps.version.
Set-Content -Path (Join-Path $OutDir 'bundled-maps.version') -Value $manifest.mapsetVersion -Encoding ascii -NoNewline
Write-Host ("{0} maps ({4} renamed because of a dot), {1:N1} MB, mapset {2} -> {3}" -f $total, ($totalBytes / 1MB), $manifest.mapsetVersion, $OutDir, $renamed)
