# Tests the game's own map download (engine MapDownloadsCore.cpp) end to end, with MSVC x86 like the game:
# a local HTTP server (serve.ps1) on 127.0.0.1 serves zip, 7z, rar and single-map sources; a test driver
# (test_mapdownloads.cpp) runs fetchMissingMaps against temporary user data folders. Covers: install of every format,
# only map files taken, renaming, nothing overwritten, a second run does nothing, sha256 mismatch, a source that is
# offline, mirror fallback, a file larger than the manifest says. Never touches the real My Games.
#
#   powershell -ExecutionPolicy Bypass -File mod\maps\test\run-download-test.ps1 [-ZlibDir <zlib-1.1.4 ZLib folder>]
#
# The zlib sources come from an engine build folder (_deps\zlib-1.1.4-src\ZLib), found automatically below
# %USERPROFILE%\GeneralsWork\build-* and %USERPROFILE%\GeneralsBuild\* if not given. The rar case uses
# build\maps-cache\src-gr-ws2025.rar (from fetch-maps.ps1) and is skipped when that is missing.
param([string]$ZlibDir = '')
$ErrorActionPreference = 'Stop'
$repo = Split-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) -Parent
$engine = Join-Path $repo 'engine\GeneralsMD\Code\GameEngine'
$lzma = Join-Path $repo 'engine\Dependencies\lzma-sdk\C'
if (-not $ZlibDir) {
    $ZlibDir = Get-ChildItem "$env:USERPROFILE\GeneralsWork\build-*", "$env:USERPROFILE\GeneralsBuild\*" -Directory -ErrorAction SilentlyContinue |
        ForEach-Object { Join-Path $_.FullName 'Core\Libraries\Source\Compression\_deps\zlib-1.1.4-src\ZLib' } |
        Where-Object { Test-Path (Join-Path $_ 'inflate.c') } | Select-Object -First 1
}
if (-not $ZlibDir) { throw 'zlib 1.1.4 sources not found: build the engine once (mod\build.ps1) or pass -ZlibDir' }

$out = Join-Path $repo 'build\map-download-test'
if (Test-Path $out) { Remove-Item -Recurse -Force $out }
New-Item -ItemType Directory -Force $out | Out-Null

# ---- build (MSVC x86)
$vs = & "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe" -products * -latest -property installationPath
cmd /c "`"$vs\VC\Auxiliary\Build\vcvarsall.bat`" x86 >nul 2>&1 && set" | ForEach-Object {
    if ($_ -match '^([^=]+)=(.*)$') { Set-Item "env:$($Matches[1])" $Matches[2] }
}
$zlibSrc = 'adler32', 'crc32', 'zutil', 'inflate', 'infblock', 'inftrees', 'infcodes', 'infutil', 'inffast' | ForEach-Object { Join-Path $ZlibDir "$_.c" }
$lzmaSrc = '7zAlloc', '7zArcIn', '7zBuf', '7zCrc', '7zCrcOpt', '7zDec', '7zStream', 'Bcj2', 'Bra', 'Bra86', 'BraIA64', 'CpuArch',
    'Delta', 'Lzma2Dec', 'LzmaDec', 'Ppmd7', 'Ppmd7Dec' | ForEach-Object { Join-Path $lzma "$_.c" }
$exe = Join-Path $out 'test_mapdownloads.exe'
Push-Location $out
try {
    $ErrorActionPreference = 'Continue'
    & cl /nologo /O1 /W3 /EHsc /MT /DZ_PREFIX /DZ7_PPMD_SUPPORT /DZ7_EXTRACT_ONLY /D_CRT_SECURE_NO_WARNINGS `
        "/I$PSScriptRoot\stubs" "/I$engine\Include" "/I$ZlibDir" "/I$lzma" `
        (Join-Path $PSScriptRoot 'test_mapdownloads.cpp') (Join-Path $engine 'Source\Common\System\MapDownloadsCore.cpp') `
        @zlibSrc @lzmaSrc wininet.lib bcrypt.lib "/Fe$exe" > build.log 2>&1
    $ErrorActionPreference = 'Stop'
    if ($LASTEXITCODE -or -not (Test-Path $exe)) { Get-Content build.log | Select-Object -Last 30; throw 'compile failed' }
} finally { Pop-Location }

# ---- fixtures
$www = Join-Path $out 'www'
New-Item -ItemType Directory -Force $www | Out-Null
function New-MapFolder([string]$dir, [string]$base, [string[]]$extra) {
    New-Item -ItemType Directory -Force $dir | Out-Null
    foreach ($f in @("$base.map", "$base.tga", 'map.ini', 'map.str') + $extra) { Set-Content -LiteralPath (Join-Path $dir $f) -Value "$base/$f" -Encoding ascii }
}
# zip: a tournament pack with two maps, junk and a readme
$z = Join-Path $out 'zipsrc'
New-MapFolder (Join-Path $z 'Pack\Alpha v2') 'Alpha v2' @('setup.exe', 'notes.txt', 'Alpha v2.wak')
New-MapFolder (Join-Path $z 'Pack\Beta') 'beta' @()
Set-Content (Join-Path $z 'Pack\run.bat') 'x'
Compress-Archive -Path (Join-Path $z 'Pack') -DestinationPath (Join-Path $www 'pack.zip')
# 7z: GenPatcher layout ZH\Maps\<map>
$s = Join-Path $out '7zsrc'
New-MapFolder (Join-Path $s 'ZH\Maps\Gamma Map') 'Gamma Map' @()
New-MapFolder (Join-Path $s 'ZH\Maps\Other Map') 'Other Map' @()
Push-Location $s; & "$env:SystemRoot\System32\tar.exe" --format 7zip -cf (Join-Path $www 'pack.7z') ZH; Pop-Location
# single .map
Set-Content (Join-Path $www 'single.map') 'single map' -Encoding ascii
$rar = Join-Path $repo 'build\maps-cache\src-gr-ws2025.rar'
$haveRar = Test-Path $rar
if ($haveRar) { Copy-Item $rar (Join-Path $www 'ws2025.rar') }

function Sha([string]$f) { (Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash.ToLower() }
function Size([string]$f) { (Get-Item -LiteralPath $f).Length }

$port = Get-Random -Minimum 20000 -Maximum 40000
$base = "http://127.0.0.1:$port"
$deadPort = $port + 1   # nothing listens there
function Source([string]$id, [string]$fmt, [string]$file, [string[]]$urls, [string[]]$maps, [string]$sha = '', [long]$size = 0) {
    $p = Join-Path $www $file
    if (-not $sha) { $sha = Sha $p }
    if (-not $size) { $size = Size $p }
    $l = @("source $id $fmt $size $sha") + ($urls | ForEach-Object { "url $_" }) + ($maps | ForEach-Object { "map $_" }) + 'end'
    $l -join "`n"
}
function Manifest([string]$name, [string[]]$sources) {
    $p = Join-Path $out $name
    [IO.File]::WriteAllText($p, ("zho-map-sources 1`nmapset 9.9.9`n" + ($sources -join "`n") + "`n"))
    $p
}
$srcZip = Source 'zip' 'zip' 'pack.zip' @("$base/pack.zip") @('Alpha v2|Pack\Alpha v2|Alpha v2', 'Beta Renamed|Pack\Beta|beta')
$src7z = Source 'sz' '7z' 'pack.7z' @("$base/pack.7z") @('Gamma Map|ZH\Maps\Gamma Map|Gamma Map')
$srcMap = Source 'one' 'map' 'single.map' @("http://127.0.0.1:$deadPort/single.map", "$base/single.map") @('Single|.|whatever')
$sources = @($srcZip, $src7z, $srcMap)
if ($haveRar) { $sources += Source 'rar' 'rar' 'ws2025.rar' @("$base/ws2025.rar") @('Thermopylae v5|Thermopylae v5|Thermopylae v5') }
$maod = Join-Path $repo 'build\maps-cache\maod.dat'   # a real GenPatcher pack (7z with LZMA2/BCJ), when fetched
$haveMaod = Test-Path $maod
if ($haveMaod) {
    Copy-Item $maod (Join-Path $www 'maod.dat')
    $sources += Source 'maod' '7z' 'maod.dat' @("$base/maod.dat") @('[AOD] Versus AOD v077|ZH\Maps\[AOD] Versus AOD v077|[AOD] Versus AOD v077')
}
$good = Manifest 'good.sources' $sources
$badSha = Manifest 'badsha.sources' @(Source 'zip' 'zip' 'pack.zip' @("$base/pack.zip") @('Alpha v2|Pack\Alpha v2|Alpha v2') ('0' * 64))
$offline = Manifest 'offline.sources' @(Source 'zip' 'zip' 'pack.zip' @("http://127.0.0.1:$deadPort/pack.zip") @('Alpha v2|Pack\Alpha v2|Alpha v2'))
$tooBig = Manifest 'toobig.sources' @(Source 'zip' 'zip' 'pack.zip' @("$base/pack.zip") @('Alpha v2|Pack\Alpha v2|Alpha v2') '' 100)

# ---- server
$serverLog = Join-Path $out 'server.log'
$stop = Join-Path $out 'stop'
$server = Start-Process powershell -WindowStyle Hidden -PassThru -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
    (Join-Path $PSScriptRoot 'serve.ps1'), '-Root', $www, '-Port', $port, '-Log', $serverLog, '-StopFile', $stop
Start-Sleep -Seconds 2

$failures = 0
function Check([bool]$cond, [string]$what) { if ($cond) { Write-Host "ok: $what" } else { Write-Host "FAIL: $what"; $script:failures++ } }
function Run([string]$manifest, [string]$user) {
    $o = & $exe $manifest "$user\" 2>&1
    $o | ForEach-Object { Write-Host "    | $_" }
    return $LASTEXITCODE
}
function Requests { if (Test-Path $serverLog) { @(Get-Content $serverLog).Count } else { 0 } }

try {
    # 1. fresh install of every format
    $u1 = Join-Path $out 'user1'
    $code = Run $good $u1
    Check ($code -eq 0) "all sources installed (exit $code)"
    $m = Join-Path $u1 'Maps'
    Check (Test-Path -LiteralPath "$m\Alpha v2\Alpha v2.map") 'zip: Alpha v2.map'
    Check (Test-Path -LiteralPath "$m\Alpha v2\Alpha v2.wak") 'zip: .wak kept'
    Check (-not (Test-Path -LiteralPath "$m\Alpha v2\setup.exe")) 'zip: setup.exe left out'
    Check (Test-Path -LiteralPath "$m\Alpha v2\notes.txt") 'zip: notes.txt kept'
    Check (-not (Test-Path -LiteralPath "$m\Pack")) 'zip: nothing outside the map folders'
    Check (Test-Path -LiteralPath "$m\Beta Renamed\Beta Renamed.map") 'zip: renamed to the install name'
    Check ((Get-Content -LiteralPath "$m\Beta Renamed\Beta Renamed.map") -eq 'beta/beta.map') 'zip: renamed file has the right content'
    Check (Test-Path -LiteralPath "$m\Gamma Map\Gamma Map.map") '7z: Gamma Map.map'
    Check (-not (Test-Path -LiteralPath "$m\Other Map")) '7z: unlisted map left out'
    Check ((Get-Content -LiteralPath "$m\Single\Single.map") -eq 'single map') 'single .map via the mirror after a dead url'
    if ($haveRar) { Check (Test-Path -LiteralPath "$m\Thermopylae v5\Thermopylae v5.map") 'rar (Windows tar): Thermopylae v5.map' }
    if ($haveMaod) {
        $want = Get-ChildItem -LiteralPath (Join-Path $repo 'build\maps-cache\maod\ZH\Maps\[AOD] Versus AOD v077') -File
        $same = @($want | Where-Object { (Test-Path -LiteralPath "$m\[AOD] Versus AOD v077\$($_.Name)") -and
            (Sha $_.FullName) -eq (Sha "$m\[AOD] Versus AOD v077\$($_.Name)") }).Count
        Check ($want.Count -gt 0 -and $same -eq $want.Count) "GenPatcher 7z pack: $same of $($want.Count) files identical to 7-Zip's/tar's unpack"
    }
    Check (-not (Test-Path (Join-Path $u1 'cache'))) 'cache folder removed'
    Check (@(Get-ChildItem $u1 -Name) -join ',' -eq 'Maps') "nothing written outside Maps ($(@(Get-ChildItem $u1 -Name) -join ','))"

    # 2. second run: nothing missing, no request
    $before = Requests
    $code = Run $good $u1
    Check ($code -eq 0 -and (Requests) -eq $before) "second run downloads nothing (exit $code, $((Requests) - $before) requests)"

    # 3. existing files are never overwritten; the missing ones are added
    $u2 = Join-Path $out 'user2'
    New-Item -ItemType Directory -Force "$u2\Maps\Alpha v2" | Out-Null
    Set-Content "$u2\Maps\Alpha v2\map.ini" 'mine' -Encoding ascii
    $code = Run $good $u2
    Check ($code -eq 0) "existing map folder: completed (exit $code)"
    Check ((Get-Content "$u2\Maps\Alpha v2\map.ini") -eq 'mine') 'existing map.ini not overwritten'
    Check (Test-Path -LiteralPath "$u2\Maps\Alpha v2\Alpha v2.map") 'missing Alpha v2.map added'

    # 4. sha256 mismatch: nothing installed
    $u3 = Join-Path $out 'user3'
    $code = Run $badSha $u3
    Check ($code -eq 2) "sha256 mismatch fails (exit $code)"
    Check (-not (Test-Path -LiteralPath "$u3\Maps\Alpha v2")) 'sha256 mismatch: map not installed'
    Check (-not (Test-Path (Join-Path $u3 'cache'))) 'sha256 mismatch: cache removed'

    # 5. source offline
    $u4 = Join-Path $out 'user4'
    $t = Measure-Command { $code = Run $offline $u4 }
    Check ($code -eq 2) "offline source fails (exit $code, $([int]$t.TotalSeconds) s)"
    Check (-not (Test-Path -LiteralPath "$u4\Maps\Alpha v2")) 'offline: map not installed'

    # 6. server sends more than the manifest's size
    $u5 = Join-Path $out 'user5'
    $code = Run $tooBig $u5
    Check ($code -eq 2) "file larger than the manifest fails (exit $code)"

    # 7. a bad manifest is refused
    $bad = Join-Path $out 'bad.sources'
    Set-Content $bad "zho-map-sources 1`nmapset 1`nsource x exe 10 abc`nend" -Encoding ascii
    $code = Run $bad (Join-Path $out 'user6')
    Check ($code -eq 3) "bad manifest refused (exit $code)"
} finally {
    Set-Content $stop 'stop'
    Start-Sleep -Milliseconds 500
    if (-not $server.HasExited) { Stop-Process -Id $server.Id -Force }
}
if (-not $haveRar) { Write-Host 'note: rar case skipped (run fetch-maps.ps1 first)' }
if ($failures) { Write-Host "$failures failed"; exit 1 }
Write-Host 'all passed'
