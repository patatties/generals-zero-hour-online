# One release of the one-file game:
#   1. bundled custom maps (mod\maps\fetch-maps.ps1, when there), engine build (mod\build.ps1)
#   2. mod\pack.ps1: generals.exe (launcher + the whole game, EA's files inside) and zh-online-<version>.pak
#      (our GPL files only) in %USERPROFILE%\GeneralsBuild\dist
#   3. generals.exe to W:\Command and Conquer Generals ZH (LOCAL ONLY: it contains EA's files, never GitHub)
#   4. with -Publish: zh-online-<version>.pak as pre-release v<version> of the public repo
#      patatties/generals-zero-hour-online. Every generals.exe out there updates itself from it at its next
#      start (mod/launcher/launcher.c). Raise mod\VERSION for every release that should reach players.
#
#   .\mod\release-full.ps1 [-NoBuild [-GameDir <build>\GeneralsMD\Release]] [-Publish] [-Dest <folder>]
# Only the coordinator (or the release thread it names) runs this with -Publish; other threads report
# "ready for release".
param(
    [switch]$NoBuild,
    [switch]$Publish,
    [string]$Dest = 'W:\Command and Conquer Generals ZH',
    [string]$GameDir = ''   # with -NoBuild: an engine build elsewhere (default %USERPROFILE%\GeneralsBuild\win32)
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$version = (Get-Content (Join-Path $PSScriptRoot 'VERSION') -Raw).Trim()
$dist = Join-Path $env:USERPROFILE 'GeneralsBuild\dist'
$pub = 'patatties/generals-zero-hour-online'

if ($Publish) {
    if (git -C $repo status --porcelain) { throw 'Commit your changes first: the public pre-release is tagged on the commit' }
    $ErrorActionPreference = 'Continue'
    gh release view "v$version" --repo $pub 2>&1 | Out-Null
    $exists = $LASTEXITCODE -eq 0
    $ErrorActionPreference = 'Stop'
    if ($exists) { throw "v$version is published already: raise mod\VERSION" }
}

$fetch = Join-Path $PSScriptRoot 'maps\fetch-maps.ps1'
if (Test-Path $fetch) { & $fetch }
if (-not $NoBuild) { & (Join-Path $PSScriptRoot 'build.ps1') }
if ($GameDir) { & (Join-Path $PSScriptRoot 'pack.ps1') -Out $dist -GameDir $GameDir }
else { & (Join-Path $PSScriptRoot 'pack.ps1') -Out $dist }
$exe = Join-Path $dist 'generals.exe'
$upd = Join-Path $dist "zh-online-$version.pak"

# ---- the local copy (a running exe cannot be overwritten, but it can be renamed)
New-Item -ItemType Directory -Force $Dest | Out-Null
$target = Join-Path $Dest 'generals.exe'
Get-ChildItem $Dest -Filter 'generals.exe.*.zho-old' -Force -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue
$tmp = "$target.copying"
Copy-Item $exe $tmp -Force
if (Test-Path $target) {
    try { Remove-Item $target -Force -ErrorAction Stop }
    catch {
        $old = "$target.$(Get-Date -Format yyyyMMddHHmmss).zho-old"
        Move-Item $target $old
        (Get-Item $old -Force).Attributes = 'Hidden'
        "the old generals.exe was in use: renamed (removed at its next start or the next release)"
    }
}
Move-Item $tmp $target
"copied generals.exe $version to $Dest"

# ---- content paks (HD textures, ...) next to the exe: EA-derived, so LOCAL ONLY like the exe. Each generals.exe
# started from $Dest copies them into the player's profile at start, only what changed (launcher.c).
foreach ($c in Get-ChildItem $dist -Filter 'zh-content-*.pak' -File) {
    $ct = Join-Path $Dest $c.Name
    if ((Test-Path $ct) -and (Get-Item $ct).Length -eq $c.Length -and (Get-FileHash $ct).Hash -eq (Get-FileHash $c.FullName).Hash) {
        "$($c.Name) on $Dest is current"; continue
    }
    Copy-Item $c.FullName "$ct.copying" -Force
    Move-Item "$ct.copying" $ct -Force
    "copied $($c.Name) ({0:N0} MB) to $Dest" -f ($c.Length / 1MB)
}
if (-not (Get-ChildItem $dist -Filter 'zh-content-hdtex.pak' -File)) {
    Write-Warning "no zh-content-hdtex.pak built (mod\hdtex\build-hdtex.ps1): the one on $Dest, if any, stays as it is"
}

# ---- the public update (our files only)
if ($Publish) {
    $head = git -C $repo rev-parse HEAD
    git -C $repo fetch -q origin main
    git -C $repo merge-base --is-ancestor $head origin/main
    if ($LASTEXITCODE -ne 0) { throw 'Push this commit to GitHub (main) first: the pre-release is tagged on it' }
    $commit = git -C $repo rev-parse --short HEAD
    $notes = "Zero Hour Online $version ($commit), built $(Get-Date -Format 'yyyy-MM-dd HH:mm'). generals.exe (the one-file game) updates itself to it at its next start. The .pak holds only this mod's own files (no EA game data)."
    gh release create "v$version" $upd --repo $pub --prerelease --target $head --title "Zero Hour Online $version (pre-release)" --notes $notes
    if ($LASTEXITCODE -ne 0) { throw 'publishing the pre-release failed' }
    "published pre-release v$version on $pub"
}
