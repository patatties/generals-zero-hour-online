# Turns the extra map art from the GenPatcher packs (ZH/BIG/Art/**, .webp/.avif images plus .W3D models) into files
# the game can read: every image becomes an uncompressed .tga with the same base name, .W3D files are copied as they
# are. The maps ask for them by that name (map.ini "Texture = InshA1.tga", "StandingWaterTexture = NewWater.tga",
# texture names inside the .W3D models), and the engine looks them up under Art\Terrain\, Art\Textures\ and Art\W3D\.
#
# Decoding goes through Windows' own imaging stack (WIC, via WPF's BitmapDecoder): Windows 11 decodes WebP with the
# "WebP Image Extensions" and AVIF with the "AV1 Video Extension" (both Microsoft Store packages, preinstalled on
# most systems). Nothing else is installed or run.
#
#   . mod\maps\convert-art.ps1;  Convert-MapArt -Source <pack>\ZH\BIG\Art -Dest build\bundled-art\Art

Add-Type -AssemblyName PresentationCore

# Writes a Bgra32 pixel buffer as an uncompressed Targa (type 2), bottom-up rows like the game's own art.
# 24 bit when the image is fully opaque, else 32 bit with 8 alpha bits.
function Write-Tga([string]$path, [int]$w, [int]$h, [byte[]]$bgra) {
    $opaque = $true
    for ($i = 3; $i -lt $bgra.Length; $i += 4) { if ($bgra[$i] -ne 255) { $opaque = $false; break } }
    $bpp = if ($opaque) { 3 } else { 4 }
    $hdr = New-Object byte[] 18
    $hdr[2] = 2
    $hdr[12] = $w -band 0xFF; $hdr[13] = $w -shr 8
    $hdr[14] = $h -band 0xFF; $hdr[15] = $h -shr 8
    $hdr[16] = 8 * $bpp
    $hdr[17] = if ($opaque) { 0 } else { 8 }
    $out = New-Object byte[] (18 + $w * $h * $bpp)
    [Array]::Copy($hdr, $out, 18)
    $o = 18
    for ($y = $h - 1; $y -ge 0; $y--) {
        $row = $y * $w * 4
        if ($bpp -eq 4) { [Array]::Copy($bgra, $row, $out, $o, $w * 4); $o += $w * 4 }
        else {
            for ($x = 0; $x -lt $w; $x++) {
                $s = $row + $x * 4
                $out[$o] = $bgra[$s]; $out[$o + 1] = $bgra[$s + 1]; $out[$o + 2] = $bgra[$s + 2]; $o += 3
            }
        }
    }
    [IO.File]::WriteAllBytes($path, $out)
}

function ConvertTo-Tga([string]$src, [string]$dst) {
    $fs = [IO.File]::OpenRead($src)
    try {
        $dec = [System.Windows.Media.Imaging.BitmapDecoder]::Create($fs,
            [System.Windows.Media.Imaging.BitmapCreateOptions]::PreservePixelFormat,
            [System.Windows.Media.Imaging.BitmapCacheOption]::OnLoad)
        $frame = $dec.Frames[0]
    } catch {
        throw "cannot decode $src ($($_.Exception.Message)). WebP needs the 'WebP Image Extensions' and AVIF the 'AV1 Video Extension' from the Microsoft Store."
    } finally { $fs.Dispose() }
    $bmp = New-Object System.Windows.Media.Imaging.FormatConvertedBitmap($frame, [System.Windows.Media.PixelFormats]::Bgra32, $null, 0)
    $w = $bmp.PixelWidth; $h = $bmp.PixelHeight
    $buf = New-Object byte[] ($w * $h * 4)
    $bmp.CopyPixels($buf, $w * 4, 0)
    Write-Tga $dst $w $h $buf
    return "{0}x{1}" -f $w, $h
}

# Returns the number of files written.
function Convert-MapArt([string]$Source, [string]$Dest) {
    $n = 0
    foreach ($f in Get-ChildItem -LiteralPath $Source -Recurse -File) {
        $rel = $f.FullName.Substring($Source.TrimEnd('\', '/').Length + 1)
        $dir = Join-Path $Dest (Split-Path $rel -Parent)
        New-Item -ItemType Directory -Force $dir | Out-Null
        switch -regex ($f.Extension) {
            '^\.(webp|avif|png|jpe?g)$' {
                $dst = Join-Path $dir ($f.BaseName + '.tga')
                if (Test-Path -LiteralPath $dst) { throw "two images would become $dst" }
                $size = ConvertTo-Tga $f.FullName $dst
                Write-Host "  $rel -> $($f.BaseName).tga ($size)"
                $n++
            }
            '^\.(w3d|tga|dds)$' { Copy-Item -LiteralPath $f.FullName -Destination $dir; Write-Host "  $rel"; $n++ }
            default { Write-Warning "skipping $rel (not an image or model)" }
        }
    }
    return $n
}
