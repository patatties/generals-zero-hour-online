# Builds the HD textures of Zero Hour Online: every texture of the local Zero Hour install (Art\Textures and the
# localized Data\<language>\Art\Textures, from TexturesZH.big, EnglishZH.big and the ZH_Generals archives) at twice
# the size, as DXT DDS with full mipmaps, zlib-packed for the exe.
#
# Output: <Out>\HDTextures\Art\Textures\<name>.dds.zl (default %USERPROFILE%\GeneralsBuild\hdtex\out). mod\pack.ps1
# puts that folder into generals.exe; the engine (ZhoPak.cpp) uses the textures in place of EA's unless the
# pre-launcher's "HD textures" switch is off (ZHO_HDTEX=0). They are EA's art, upscaled: never in the repository,
# and the default folders are outside the repo and outside OneDrive.
#
#   powershell -ExecutionPolicy Bypass -File mod\hdtex\build-hdtex.ps1 [-Upscaler <realesrgan-ncnn-vulkan.exe>]
#       [-Model realesrgan-x4plus] [-SteamDir <ZH install>] [-Out <dir>] [-Work <dir>] [-Scale 2] [-MaxSize 2048]
#       [-Only <wildcard>] [-Clean]
#
# Upscaling: with -Upscaler, the colour of each texture goes through that AI upscaler (Real-ESRGAN ncnn-vulkan, 4x,
# on the GPU) and is scaled down to the target size; without it, Lanczos-3 plus a light sharpen (much less gain).
# Alpha is always scaled with Lanczos (cut-out edges kept hard). The work folder caches every step: a second run
# only redoes what changed (-Clean starts over).
param(
    [string]$Upscaler = '',
    [string]$Model = 'realesrgan-x4plus',
    [string]$SteamDir = '',
    [string]$Out = '',
    [string]$Work = '',
    [int]$Scale = 2,
    [int]$MaxSize = 2048,
    [string]$Only = '',
    [string]$Redraw = '',
    [switch]$Clean
)
# -Redraw <dir>: the output of regen.py (textures redrawn by Stable Diffusion from the upscaler's output). Where it has
# a texture, that one is encoded instead of the upscaler's; the rest (UI atlases, very small textures) stays upscaled.
$ErrorActionPreference = 'Stop'
if (-not $Out)  { $Out  = Join-Path $env:USERPROFILE 'GeneralsBuild\hdtex\out' }
if (-not $Work) { $Work = Join-Path $env:USERPROFILE 'GeneralsBuild\hdtex\work' }
if ($Clean) { foreach ($d in $Out, $Work) { if (Test-Path $d) { Remove-Item -Recurse -Force $d } } }
New-Item -ItemType Directory -Force $Out, $Work | Out-Null

# ---- the Zero Hour install (read only)
if (-not $SteamDir) {
    $steam = (Get-ItemProperty 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SteamPath
    foreach ($r in @($steam, "${env:ProgramFiles(x86)}\Steam") | Where-Object { $_ }) {
        $d = Join-Path $r 'steamapps\common\Command & Conquer Generals - Zero Hour'
        if (Test-Path (Join-Path $d 'TexturesZH.big')) { $SteamDir = $d; break }
    }
    if (-not $SteamDir) { throw 'Zero Hour install not found: pass -SteamDir' }
}
"Zero Hour: $SteamDir"

# ---- the tool (C# 5, the .NET Framework's own compiler: nothing to install)
$csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$tool = Join-Path $Work 'HdTex.exe'
$src = Join-Path $PSScriptRoot 'HdTex.cs'
if (-not (Test-Path $tool) -or (Get-Item $src).LastWriteTimeUtc -gt (Get-Item $tool).LastWriteTimeUtc) {
    & $csc /nologo /optimize+ /platform:x64 /r:System.Drawing.dll "/out:$tool" $src
    if ($LASTEXITCODE) { throw 'HdTex.cs does not compile' }
}

# ---- 1. the textures out of the archives (the first archive that has a name wins: Zero Hour's over Generals')
$srcDir = Join-Path $Work 'src'
$list = Join-Path $Work 'list.txt'
$archives = 'TexturesZH.big', 'EnglishZH.big', 'ZH_Generals\Textures.big', 'ZH_Generals\English.big' |
    ForEach-Object { Join-Path $SteamDir $_ } | Where-Object { Test-Path $_ }
& $tool extract $srcDir $list @archives
if ($LASTEXITCODE) { throw 'extract failed' }
if ($Only) {
    $sub = Join-Path $Work 'list-only.txt'
    Get-Content $list | Where-Object { $_ -like $Only } | Set-Content $sub
    $list = $sub
}
"$((Get-Content $list).Count) textures"

# ---- 2. the upscaler (optional)
$upDir = '-'
# Real-ESRGAN (official ncnn-vulkan release zip from github.com/xinntao/Real-ESRGAN, unpacked outside the repo) is
# picked up from %USERPROFILE%\GeneralsBuild\tools\realesrgan when -Upscaler is not given
$defaultUp = Join-Path $env:USERPROFILE 'GeneralsBuild\tools\realesrgan\realesrgan-ncnn-vulkan.exe'
if (-not $Upscaler -and (Test-Path $defaultUp)) { $Upscaler = $defaultUp }
if (-not $Upscaler) { Write-Warning 'no Real-ESRGAN: Lanczos only (much less sharp); see the header of this script' }
if ($Upscaler) {
    if (-not (Test-Path $Upscaler)) { throw "$Upscaler not found" }
    $pngDir = Join-Path $Work 'png'
    $upDir = Join-Path $Work "up-$Model"
    New-Item -ItemType Directory -Force $upDir | Out-Null
    & $tool topng $list $srcDir $pngDir
    if ($LASTEXITCODE) { throw 'topng failed' }
    # only the ones not upscaled yet (the upscaler takes a folder)
    $todo = Join-Path $Work 'png-todo'
    if (Test-Path $todo) { Remove-Item -Recurse -Force $todo }
    New-Item -ItemType Directory -Force $todo | Out-Null
    $n = 0
    Get-ChildItem $pngDir -Filter *.rgb.png | ForEach-Object {
        if (-not (Test-Path (Join-Path $upDir $_.Name))) { Copy-Item $_.FullName $todo; ++$n }
    }
    "upscaling $n textures with $Model (GPU)"
    if ($n) {
        $t0 = Get-Date
        & $Upscaler -i $todo -o $upDir -n $Model -s 4 -f png -m (Join-Path (Split-Path $Upscaler) 'models')
        if ($LASTEXITCODE) { throw "upscaler failed ($LASTEXITCODE)" }
        "upscaled in $([int]((Get-Date) - $t0).TotalMinutes) min"
    }
    Remove-Item -Recurse -Force $todo
}

if ($Redraw -and $upDir -ne '-') {
    if (-not (Test-Path $Redraw)) { throw "$Redraw not found" }
    # one folder with, per texture, the redrawn version when there is one (hard links: no copies of 20 GB)
    $merged = Join-Path $Work 'up-merged'
    if (Test-Path $merged) { Remove-Item -Recurse -Force $merged }
    New-Item -ItemType Directory -Force $merged | Out-Null
    $r = 0
    Get-ChildItem $upDir -Filter *.rgb.png | ForEach-Object {
        $re = Join-Path $Redraw $_.Name
        $from = if (Test-Path $re) { ++$r; $re } else { $_.FullName }
        New-Item -ItemType HardLink -Path (Join-Path $merged $_.Name) -Target $from | Out-Null
    }
    "$r textures redrawn, the rest upscaled"
    $upDir = $merged
}

# ---- 3. the HD DDS files, zlib-packed
$hd = Join-Path $Out 'HDTextures'
& $tool encode $list $srcDir $upDir $hd $Scale $MaxSize
if ($LASTEXITCODE) { throw 'encode failed' }
$files = Get-ChildItem $hd -Recurse -File -Filter *.zl
"{0} HD textures, {1:N0} MB in {2}" -f $files.Count, (($files | Measure-Object Length -Sum).Sum / 1MB), $Out
