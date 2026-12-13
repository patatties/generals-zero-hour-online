# One release of the one-file game:
#   1. bundled custom maps (mod\maps\fetch-maps.ps1, when there), engine build (mod\build.ps1)
#   1b. the Real-units models (tools\realism\build.ps1 -IfChanged): zh-content-realism.pak, a content pak
#   2. mod\pack.ps1: generals.exe (launcher + the whole game, EA's files inside) and zh-online-<version>.pak
#      (our GPL files only) in %USERPROFILE%\GeneralsBuild\dist
#   3. generals.exe to W:\Command and Conquer Generals ZH (LOCAL ONLY: it contains EA's files, never GitHub)
#   4. with -Publish: zh-online-<version>.pak as pre-release v<version> of the public repo
#      patatties/generals-zero-hour-online. Every generals.exe out there updates itself from it at its next
#      start (mod/launcher/launcher.c). Raise mod\VERSION for every release that should reach players.
#
#   .\mod\release-full.ps1 [-NoBuild [-GameDir <build>\GeneralsMD\Release]] [-Publish -NotesFile <file>] [-Dest <folder>]
# -NotesFile: the release notes for players, in English (New / Changed / Fixed, one short line per change; see
# "Release notes" in CLAUDE.md). TwoFly shows them as plain text under "What's new". The build line goes under it.
# Only the coordinator (or the release thread it names) runs this with -Publish; other threads report
# "ready for release".
param(
    [switch]$NoBuild,
    [switch]$Publish,
    [string]$Dest = 'W:\Command and Conquer Generals ZH',
    [string]$NotesFile = '',   # with -Publish: the player-facing release notes (required)
    [string]$GameDir = ''   # with -NoBuild: an engine build elsewhere (default %USERPROFILE%\GeneralsBuild\win32)
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$version = (Get-Content (Join-Path $PSScriptRoot 'VERSION') -Raw).Trim()
$dist = Join-Path $env:USERPROFILE 'GeneralsBuild\dist'
$pub = 'patatties/generals-zero-hour-online'

if ($Publish) {
    if (-not $NotesFile -or -not (Test-Path $NotesFile)) { throw '-Publish needs -NotesFile <file>: what changed for the player, in English (CLAUDE.md, "Release notes")' }
    $playerNotes = (Get-Content $NotesFile -Raw -Encoding UTF8).Trim()
    if (-not $playerNotes) { throw "$NotesFile is empty: write what changed for the player" }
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
# Real-units models (zh-content-realism.pak): built again only when tools\realism changed (Blender bakes on the
# CPU, about 10 minutes per unit). Needs Blender 4.2 + Python under GeneralsBuild\tools (tools\realism\README.md).
try { & (Join-Path $repo 'tools\realism\build.ps1') -IfChanged }
catch { Write-Warning "Real-units models not built ($_): the last zh-content-realism.pak, if any, is used" }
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

# ---- content paks (HD textures, ...) next to the exe as well: a generals.exe started from $Dest takes them from
# there (quicker than GitHub), only what changed (launcher.c).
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
    $build = "Build: Zero Hour Online $version ($commit), built $(Get-Date -Format 'yyyy-MM-dd HH:mm'). generals.exe (the one-file game) updates itself to it at its next start. The .pak holds only this mod's own files (no EA game data)."
    $notesOut = Join-Path $dist "release-notes-$version.md"
    [IO.File]::WriteAllText($notesOut, "$playerNotes`n`n$build`n", (New-Object Text.UTF8Encoding $false))   # no BOM
    gh release create "v$version" $upd --repo $pub --prerelease --target $head --title "Zero Hour Online $version (pre-release)" --notes-file $notesOut
    if ($LASTEXITCODE -ne 0) { throw 'publishing the pre-release failed' }
    "published pre-release v$version on $pub"

    # ---- content paks on GitHub (Peter's choice, 2026-12-08: available everywhere): the assets of ONE release,
    # tag "content", replaced only when they changed. Every generals.exe downloads what changed at its next start.
    $contentPaks = @(Get-ChildItem $dist -Filter 'zh-content-*.pak' -File)
    if ($contentPaks.Count) {
        $ErrorActionPreference = 'Continue'
        $rel = gh api "repos/$pub/releases/tags/content" 2>$null | ConvertFrom-Json
        $ErrorActionPreference = 'Stop'
        if (-not $rel -or $rel.tag_name -ne 'content') {   # a 404 also prints JSON ({"message":"Not Found"})
            gh release create content --repo $pub --target $head --prerelease --latest=false --title 'Zero Hour Online content' --notes 'Big extras for generals.exe (HD textures, ...), downloaded by the game itself at start: only what changed. Nothing to download by hand.'
            if ($LASTEXITCODE -ne 0) { throw 'creating the content release failed' }
            $rel = gh api "repos/$pub/releases/tags/content" | ConvertFrom-Json
        }
        foreach ($c in $contentPaks) {
            if ($c.Length -ge 2GB) { throw "$($c.Name) is $([int]($c.Length / 1MB)) MB: GitHub takes assets under 2 GB, split it" }
            $sha = 'sha256:' + (Get-FileHash $c.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
            $have = $rel.assets | Where-Object { $_.name -eq $c.Name }
            if ($have -and $have.digest -eq $sha) { "$($c.Name) on GitHub is current"; continue }
            gh release upload content $c.FullName --repo $pub --clobber
            if ($LASTEXITCODE -ne 0) { throw "uploading $($c.Name) failed" }
            "uploaded $($c.Name) ({0:N0} MB) to the content release" -f ($c.Length / 1MB)
        }
    }
}
