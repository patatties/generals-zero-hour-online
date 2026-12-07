# Tests fetch-maps.ps1's map-source unpacking (Expand-Source + Get-SourceMap: only map files are taken, files named after the map get
# its install name) and convert-art.ps1 (image -> .tga, models copied), in a temporary folder.
$ErrorActionPreference = 'Stop'
. (Join-Path (Split-Path $PSScriptRoot -Parent) 'fetch-maps.ps1')

$root = Join-Path $env:TEMP ("zho-single-test-" + [guid]::NewGuid().ToString('N'))
$failures = 0
function Check([bool]$cond, [string]$what) {
    if ($cond) { Write-Host "ok: $what" } else { Write-Host "FAIL: $what"; $script:failures++ }
}
try {
    # a download as map makers ship them: a folder with the map, its preview, map.ini/.str, a readme, plus junk
    $src = Join-Path $root 'zipsrc'
    $mapDir = Join-Path $src 'Maps\Tiny Tactics v2'
    New-Item -ItemType Directory -Force $mapDir | Out-Null
    foreach ($f in 'Tiny Tactics v2.map', 'Tiny Tactics v2.tga', 'map.ini', 'map.str', 'readme.txt', 'setup.exe', 'run.bat', 'preview.jpg') {
        Set-Content -LiteralPath (Join-Path $mapDir $f) -Value $f
    }
    Set-Content -LiteralPath (Join-Path $src 'Install.cmd') -Value 'x'
    $zip = Join-Path $root 'dl.zip'
    Compress-Archive -Path (Join-Path $src '*') -DestinationPath $zip

    $src1 = [pscustomobject]@{ id = 'tiny'; archive = 'zip'; maps = @([pscustomobject]@{ map = 'Tiny Tactics' }) }
    $raw = Join-Path $root 'raw'
    Expand-Source $src1 $zip $raw
    $stage = Get-SourceMap 'tiny' $raw 'Tiny Tactics' $null (Join-Path $root 'stage')
    $names = @(Get-ChildItem -LiteralPath $stage -File | ForEach-Object Name | Sort-Object)
    Check ((Split-Path $stage -Leaf) -eq 'Tiny Tactics') 'staging folder has the install name'
    Check (($names -join '|') -eq 'map.ini|map.str|readme.txt|Tiny Tactics.map|Tiny Tactics.tga') "only map files, renamed: $($names -join ', ')"

    $out = Join-Path $root 'out'
    New-Item -ItemType Directory -Force $out | Out-Null
    $dst = Copy-MapFolder $stage $out 'Tiny Tactics'
    Check (Test-Path -LiteralPath (Join-Path $dst 'Tiny Tactics.map')) 'Maps\Tiny Tactics\Tiny Tactics.map'
    $dup = $false; try { Copy-MapFolder $stage $out 'Tiny Tactics' | Out-Null } catch { $dup = $true }
    Check $dup 'a second map with the same name is refused'

    # two .map files and no mapFile: refused
    Set-Content -LiteralPath (Join-Path $mapDir 'other.map') -Value 'x'
    $zip2 = Join-Path $root 'dl2.zip'
    Compress-Archive -Path (Join-Path $src '*') -DestinationPath $zip2
    $raw2 = Join-Path $root 'raw2'
    Expand-Source $src1 $zip2 $raw2
    $two = $false; try { Get-SourceMap 'tiny' $raw2 'Tiny Tactics' $null (Join-Path $root 'stage2') | Out-Null } catch { $two = $true }
    Check $two 'two .map files without mapFile are refused'
    $stage = Get-SourceMap 'tiny' $raw2 'Tiny Tactics' 'Maps/Tiny Tactics v2/Tiny Tactics v2.map' (Join-Path $root 'stage3')
    Check (Test-Path -LiteralPath (Join-Path $stage 'Tiny Tactics.map')) 'mapFile picks the map'

    # art: a 4x2 PNG with alpha and an opaque one -> .tga, a .W3D copied, other files skipped
    $art = Join-Path $root 'art\Terrain'
    New-Item -ItemType Directory -Force $art, (Join-Path $root 'art\W3D') | Out-Null
    foreach ($case in @(@{ n = 'Alpha'; a = 128 }, @{ n = 'Solid'; a = 255 })) {
        $px = New-Object byte[] 32
        for ($i = 0; $i -lt 8; $i++) { $px[$i * 4] = 10; $px[$i * 4 + 1] = 20; $px[$i * 4 + 2] = [byte]($i * 30); $px[$i * 4 + 3] = $case.a }
        $bs = [System.Windows.Media.Imaging.BitmapSource]::Create(4, 2, 96, 96, [System.Windows.Media.PixelFormats]::Bgra32, $null, $px, 16)
        $enc = New-Object System.Windows.Media.Imaging.PngBitmapEncoder
        $enc.Frames.Add([System.Windows.Media.Imaging.BitmapFrame]::Create($bs))
        $fs = [IO.File]::Create((Join-Path $art "$($case.n).png")); $enc.Save($fs); $fs.Close()
    }
    Set-Content (Join-Path $root 'art\W3D\Pipe.W3D') 'w3d'
    Set-Content (Join-Path $root 'art\notes.doc') 'x'
    $n = Convert-MapArt -Source (Join-Path $root 'art') -Dest (Join-Path $root 'artout\Art') 3>$null
    Check ($n -eq 3) "3 art files written ($n)"
    $a = [IO.File]::ReadAllBytes((Join-Path $root 'artout\Art\Terrain\Alpha.tga'))
    $s = [IO.File]::ReadAllBytes((Join-Path $root 'artout\Art\Terrain\Solid.tga'))
    Check ($a[2] -eq 2 -and $a[12] -eq 4 -and $a[14] -eq 2 -and $a[16] -eq 32 -and $a.Length -eq 18 + 32) 'alpha image -> 32 bit tga 4x2'
    Check ($s[16] -eq 24 -and $s.Length -eq 18 + 24) 'opaque image -> 24 bit tga'
    # bottom-up: the first stored row is the image's bottom row (pixels 4..7), red = 4*30
    Check ($s[18 + 2] -eq 120) 'rows stored bottom-up'
    Check (Test-Path (Join-Path $root 'artout\Art\W3D\Pipe.W3D')) '.W3D copied'
} finally {
    Remove-Item -Recurse -Force $root -ErrorAction SilentlyContinue
}
if ($failures) { Write-Host "$failures failed"; exit 1 }
Write-Host 'all passed'
