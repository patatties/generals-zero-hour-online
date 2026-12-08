# Tests fetch-maps.ps1's dot renaming (Copy-MapFolder) on a fake map in a temporary folder.
$ErrorActionPreference = 'Stop'
. (Join-Path (Split-Path $PSScriptRoot -Parent) 'fetch-maps.ps1')

$root = Join-Path $env:TEMP ("zho-rename-test-" + [guid]::NewGuid().ToString('N'))
$failures = 0
function Check([bool]$cond, [string]$what) {
    if ($cond) { Write-Host "ok: $what" } else { Write-Host "FAIL: $what"; $script:failures++ }
}
try {
    $map = 'Casino v1.06'
    $src = Join-Path $root "src\$map"
    New-Item -ItemType Directory -Force (Join-Path $src 'extra.v2') | Out-Null
    foreach ($f in "$map.map", "$map.tga", "$map.txt", 'map.ini', 'map.str', 'readme v1.2.txt', 'extra.v2\x.tga') {
        Set-Content -LiteralPath (Join-Path $src $f) -Value $f
    }
    $out = Join-Path $root 'out'
    New-Item -ItemType Directory -Force $out | Out-Null

    $dst = Copy-MapFolder $src $out $map
    $name = 'Casino v1_06'
    Check ((Split-Path $dst -Leaf) -eq $name) "folder renamed to '$name'"
    foreach ($f in "$name.map", "$name.tga", "$name.txt", 'map.ini', 'map.str', 'readme v1.2.txt', 'extra_v2\x.tga') {
        Check (Test-Path -LiteralPath (Join-Path $dst $f)) "has $f"
    }
    Check ((Get-Content -LiteralPath (Join-Path $dst "$name.map")) -eq "$map.map") 'map content unchanged'

    # A name without a dot is copied as is.
    $plain = Join-Path $root 'src\Sylt v5'
    New-Item -ItemType Directory -Force $plain | Out-Null
    Set-Content -LiteralPath (Join-Path $plain 'Sylt v5.map') -Value 'x'
    Check ((Split-Path (Copy-MapFolder $plain $out 'Sylt v5') -Leaf) -eq 'Sylt v5') 'name without a dot unchanged'

    # Two maps that end up with the same name are an error, not a silent overwrite.
    $clash = Join-Path $root 'src\Casino v1_06'
    New-Item -ItemType Directory -Force $clash | Out-Null
    $threw = $false; try { Copy-MapFolder $clash $out 'Casino v1_06' | Out-Null } catch { $threw = $true }
    Check $threw 'name clash after renaming is an error'
} finally { Remove-Item -Recurse -Force $root -ErrorAction SilentlyContinue }

if ($failures) { Write-Host "`n$failures FAILED"; exit 1 } else { Write-Host "`nALL PASSED" }
