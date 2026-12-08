# Builds the realism mod's models (for now: the M1A2 SEPv3 Abrams that replaces the Crusader's look) and packs
# them. Everything is generated from our scripts; EA's files are only READ, at build time, for the bone tables of
# the models we replace (so the game's turret, recoil, muzzle flash, smoke and damage bones stay identical).
#
#   powershell -ExecutionPolicy Bypass -File tools\realism\build.ps1 [-Out <dir>] [-Size 2048] [-Samples 48]
#           [-SteamDir <ZH install>] [-Render]
#
# Output (outside the repo, default %USERPROFILE%\GeneralsBuild\realism):
#   out\Art\W3D\avleopard*.w3d, out\Art\Textures\RM_*.dds    the loose files
#   RealismMod.big                                          for a normal Zero Hour install (game folder)
#   zh-content-realism.pak                                  for the one-file generals.exe: put it next to the exe
#                                                           (the launcher brings zh-content-*.pak into the profile)
#   renders\abrams_*.png                                    renders from 4 views, and sheets (-Render)
# Not part of mod\pack.ps1 / the release yet: load it locally only.
param(
    [string]$Out = (Join-Path $env:USERPROFILE 'GeneralsBuild\realism'),
    [int]$Size = 2048,
    [int]$Samples = 48,
    [string]$SteamDir = '',
    [switch]$Render
)
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$repo = Split-Path (Split-Path $here -Parent) -Parent
$tools = Join-Path $env:USERPROFILE 'GeneralsBuild\tools'
$blender = Join-Path $tools 'blender-4.2.9-windows-x64\blender.exe'
$addon = Join-Path $tools 'OpenSAGE.BlenderPlugin'
$python = Join-Path $tools 'python\python.exe'
foreach ($t in $blender, $python) { if (-not (Test-Path $t)) { throw "$t not found (Blender 4.2 LTS and Python 3.12 under GeneralsBuild\tools)" } }

if (-not $SteamDir) {
    $steam = (Get-ItemProperty 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SteamPath
    foreach ($r in @($steam, "${env:ProgramFiles(x86)}\Steam") | Where-Object { $_ }) {
        $d = Join-Path $r 'steamapps\common\Command & Conquer Generals - Zero Hour'
        if (Test-Path (Join-Path $d 'ZH_Generals\W3D.big')) { $SteamDir = $d; break }
    }
    if (-not $SteamDir) { throw 'Zero Hour install not found: pass -SteamDir' }
}

New-Item -ItemType Directory -Force $Out | Out-Null
$orig = Join-Path $Out 'orig'
$gen = Join-Path $Out 'out'
if (Test-Path $gen) { Remove-Item -Recurse -Force $gen }

# 1. the original models, only for their bones (never packed, never committed)
& $python -I (Join-Path $here 'bigtool.py') extract (Join-Path $SteamDir 'ZH_Generals\W3D.big') $orig 'art\w3d\avleopard'
if ($LASTEXITCODE) { throw 'extracting the original models failed' }
$origW3d = Join-Path $orig 'Art\W3D'

# 2. the models and textures (Cycles bakes on the CPU, below normal priority: the GPU and the desktop stay free)
function Invoke-Blender([string[]]$a, [string]$log) {
    $p = Start-Process -FilePath $blender -ArgumentList $a -NoNewWindow -PassThru -RedirectStandardOutput $log -RedirectStandardError "$log.err"
    try { $p.PriorityClass = 'BelowNormal' } catch { }
    $p.WaitForExit()
    if ($p.ExitCode) { Get-Content $log -Tail 30; Get-Content "$log.err" -Tail 30; throw "blender failed ($log)" }
}
Invoke-Blender @('-b', '--factory-startup', '--python', "`"$(Join-Path $here 'models\abrams.py')`"", '--',
    '--orig', "`"$origW3d`"", '--out', "`"$gen`"", '--size', $Size, '--samples', $Samples) (Join-Path $Out 'abrams.log')
Get-Content (Join-Path $gen 'build-report.txt')

# 3. the bones must be the original's
$pairs = @()
foreach ($n in 'avleopard', 'avleopard_d', 'avleopard_d1', 'avleopard_d2', 'avleopard_d3') {
    $pairs += (Join-Path $origW3d "$n.w3d"), (Join-Path $gen "Art\W3D\$n.w3d")
}
& $python -I (Join-Path $here 'bonecheck.py') @pairs
if ($LASTEXITCODE) { throw 'bone check failed' }

# 4. packs: RealismMod.big (plain installs) and zh-content-realism.pak (one-file exe)
$pakSrc = Join-Path $Out 'pak'
if (Test-Path $pakSrc) { Remove-Item -Recurse -Force $pakSrc }
New-Item -ItemType Directory -Force (Join-Path $pakSrc 'Art\W3D'), (Join-Path $pakSrc 'Art\Textures') | Out-Null
Copy-Item (Join-Path $gen 'Art\W3D\*.w3d') (Join-Path $pakSrc 'Art\W3D')
Copy-Item (Join-Path $gen 'Art\Textures\*.dds') (Join-Path $pakSrc 'Art\Textures')
& $python -I (Join-Path $here 'bigtool.py') pack (Join-Path $Out 'RealismMod.big') $pakSrc
if ($LASTEXITCODE) { throw 'packing RealismMod.big failed' }

$zhopack = Get-ChildItem (Join-Path $env:USERPROFILE 'GeneralsBuild') -Recurse -Depth 3 -Filter zhopack.exe -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $zhopack) {
    . (Join-Path $repo 'mod\tools.ps1')
    $version = (Get-Content (Join-Path $repo 'mod\VERSION') -Raw).Trim()
    Build-ZhoTools -Repo $repo -Version $version -OutDir (Join-Path $Out 'tools')
    $zhopack = Get-Item (Join-Path $Out 'tools\zhopack.exe')
}
$list = Join-Path $Out 'realism.list'
$lines = Get-ChildItem $pakSrc -Recurse -File | Sort-Object FullName | ForEach-Object {
    "0`t$($_.FullName)`t$($_.FullName.Substring($pakSrc.Length + 1))"
}
[IO.File]::WriteAllLines($list, [string[]]$lines)
& $zhopack.FullName pack (Join-Path $Out 'zh-content-realism.pak') $list --version content
if ($LASTEXITCODE) { throw 'zhopack failed' }
"built $(Join-Path $Out 'RealismMod.big') and $(Join-Path $Out 'zh-content-realism.pak')"

# 5. renders of the exported files, read back with the W3D importer
if ($Render) {
    $rd = Join-Path $Out 'renders'
    New-Item -ItemType Directory -Force $rd | Out-Null
    Invoke-Blender @('-b', '--factory-startup', '--python', "`"$(Join-Path $here 'render.py')`"", '--', "`"$addon`"",
        "`"$(Join-Path $rd 'abrams')`"", "`"$(Join-Path $gen 'Art\W3D\avleopard.w3d')`"", '--views', 'front34,side,rear34,top',
        '--samples', '48') (Join-Path $Out 'render.log')
    Invoke-Blender @('-b', '--factory-startup', '--python', "`"$(Join-Path $here 'render.py')`"", '--', "`"$addon`"",
        "`"$(Join-Path $rd 'abrams_damaged')`"", "`"$(Join-Path $gen 'Art\W3D\avleopard_d.w3d')`"",
        "`"$(Join-Path $gen 'Art\W3D\avleopard_d1.w3d')`"", '--views', 'front34,side,rear34,top', '--samples', '48') (Join-Path $Out 'render-d.log')
    "renders in $rd"
}
