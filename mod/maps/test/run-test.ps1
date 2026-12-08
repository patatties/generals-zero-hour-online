# Builds and runs the InstallBundledMaps test with zig c++ (no MSVC needed), against build/bundled-maps
# (run fetch-maps.ps1 first) and a fresh temporary user data folder. Never touches the real My Games.
$ErrorActionPreference = 'Stop'
$repo = Split-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) -Parent
$src  = Join-Path $repo 'build\bundled-maps'
if (-not (Test-Path "$src\bundled-maps.version")) { throw "run mod\maps\fetch-maps.ps1 first" }
$out  = Join-Path $repo 'build\bundled-maps-test'
New-Item -ItemType Directory -Force $out | Out-Null
$exe  = Join-Path $out 'test_install.exe'
$engine = Join-Path $repo 'engine\GeneralsMD\Code\GameEngine'
zig c++ -target x86_64-windows-gnu -std=c++17 -O1 -w "-I$PSScriptRoot\stubs" "-I$engine\Include" `
    "$PSScriptRoot\test_install.cpp" "$engine\Source\Common\System\BundledMaps.cpp" -o $exe
if ($LASTEXITCODE) { throw "compile failed" }
$user = Join-Path $env:TEMP ("zho-userdata-test-" + [guid]::NewGuid().ToString('N'))
try {
    & $exe $src $user
    $code = $LASTEXITCODE
    Get-Content (Join-Path $user 'bundled-maps.log') | Write-Host
} finally { Remove-Item -Recurse -Force $user -ErrorAction SilentlyContinue }
exit $code
