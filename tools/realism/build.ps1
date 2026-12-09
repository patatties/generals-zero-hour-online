# Builds the realism mod's models ("Real-units" in the pre-launcher) and packs them. Everything is generated from our
# scripts; EA's files are only READ, at build time, for the bone tables of the models we replace (so the game's
# turret, recoil, muzzle flash, smoke and damage bones stay identical).
#
#   powershell -ExecutionPolicy Bypass -File tools\realism\build.ps1 [-Out <dir>] [-Units abrams,...] [-Size 2048]
#           [-Samples 48] [-SteamDir <ZH install>] [-Render]
#
# Output (outside the repo, default %USERPROFILE%\GeneralsBuild\realism):
#   out\Art\W3D\*.w3d, out\Art\Textures\RM_*.dds    the loose files
#   RealismMod.big                                  for a normal Zero Hour install (game folder); only used when
#                                                   the game runs with -realUnits or ZHO_REALISM=1
#   zh-content-realism.pak                          for the one-file generals.exe: mod\pack.ps1 puts it next to the
#                                                   exe (the launcher brings zh-content-*.pak into the profile; the
#                                                   game mounts this one only with the pre-launcher's Real-units on)
#   renders\<name>_*.png                            renders from 4 views, and sheets (-Render)
param(
    [string]$Out = (Join-Path $env:USERPROFILE 'GeneralsBuild\realism'),
    [string[]]$Units = @(),
    [int]$Size = 2048,
    [int]$Samples = 48,
    [string]$SteamDir = '',
    [switch]$Render,
    [switch]$IfChanged,     # release-full.ps1: only build when the scripts changed since the last build in -Out
    [switch]$SourceHash     # print the hash of the scripts the build depends on and stop (pack.ps1)
)
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$repo = Split-Path (Split-Path $here -Parent) -Parent

# what the generated art depends on: the Python scripts and this one (not the test scripts; a different -Size or
# -Samples is not tracked)
$srcFiles = Get-ChildItem $here -Recurse -File -Include *.py, build.ps1 | Where-Object { $_.FullName -notmatch '__pycache__' } |
    Sort-Object { $_.FullName.Substring($here.Length).ToLowerInvariant() }
$srcHash = ($srcFiles | ForEach-Object { $_.FullName.Substring($here.Length).ToLowerInvariant() + ':' + (Get-FileHash $_.FullName -Algorithm SHA256).Hash }) -join "`n"
$srcHash = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($srcHash))).Replace('-', '').ToLowerInvariant()
if ($SourceHash) { return $srcHash }
$stamp = Join-Path $Out 'realism-source.txt'
if ($IfChanged -and (Test-Path (Join-Path $Out 'zh-content-realism.pak')) -and (Test-Path $stamp) -and (Get-Content $stamp -Raw).Trim() -eq $srcHash) {
    "Real-units: $(Join-Path $Out 'zh-content-realism.pak') is current"
    return
}
$tools = Join-Path $env:USERPROFILE 'GeneralsBuild\tools'
$blender = Join-Path $tools 'blender-4.2.9-windows-x64\blender.exe'
$addon = Join-Path $tools 'OpenSAGE.BlenderPlugin'
$python = Join-Path $tools 'python\python.exe'
foreach ($t in $blender, $python) { if (-not (Test-Path $t)) { throw "$t not found (Blender 4.2 LTS and Python 3.12 under GeneralsBuild\tools)" } }

# The units. Script: blender -b --python <script> -- --orig <dir> --out <dir> --size N --samples N, writing
# <out>\Art\W3D\<models>.w3d and <out>\Art\Textures\RM_*.dds. Extract: name parts of EA's models in W3D.big / W3DZH.big (bones
# only). Models: every file that must keep the original's bones. Renders: <name> = models, one render.py run each.
$allUnits = [ordered]@{
    abrams = @{     # M1A2 SEPv3 with Trophy, on the Paladin
        Script  = 'models\abrams.py'
        Extract = @('art\w3d\avpaladin')
        Models  = @('avpaladin', 'avpaladin_d', 'avpaladin_d1', 'avpaladin_d2', 'avpaladin_d3')
        Renders = [ordered]@{ abrams = @('avpaladin'); abrams_damaged = @('avpaladin_d', 'avpaladin_d1') }
    }
    leopard2 = @{   # Leopard 2A6, on the Crusader
        Script  = 'models\leopard2.py'
        Extract = @('art\w3d\avleopard')
        Models  = @('avleopard', 'avleopard_d', 'avleopard_d1', 'avleopard_d2', 'avleopard_d3')
        Renders = [ordered]@{ leopard2 = @('avleopard'); leopard2_damaged = @('avleopard_d', 'avleopard_d1') }
    }
    f16 = @{
        Script  = 'models\f16.py'
        Extract = @('art\w3d\avaurora')
        Models  = @('avaurora', 'avaurora_d', 'avaurora_d1', 'avaurorasw', 'avaurorasw_d')
        Renders = [ordered]@{ f16 = @('avaurora', 'avaurora_d', 'avaurora_d1', 'avaurorasw') }
    }
    hmmwv = @{   # HMMWV M1151 (with the TOW upgrade parts), on the Humvee
        Script  = 'models\hmmwv.py'
        Extract = @('art\w3d\avhummer')
        Models  = @('avhummer', 'avhummer_d', 'avhummer_d1', 'avhummer_d2', 'avhummer_d3')
        Renders = [ordered]@{ hmmwv = @('avhummer'); hmmwv_damaged = @('avhummer_d', 'avhummer_d1') }
    }
    m997 = @{    # M997 HMMWV ambulance, on the Ambulance
        Script  = 'models\m997.py'
        Extract = @('art\w3d\avambulance')
        Models  = @('avambulance', 'avambulance_d', 'avambulance_d1', 'avambulance_d2', 'avambulance_d3')
        Renders = [ordered]@{ m997 = @('avambulance'); m997_damaged = @('avambulance_d', 'avambulance_d1') }
    }
    himars = @{  # M142 HIMARS, on the Tomahawk launcher
        Script  = 'models\himars.py'
        Extract = @('art\w3d\avtomahawk')
        Models  = @('avtomahawk', 'avtomahawk_d', 'avtomahawk_d1', 'avtomahawk_d2', 'avtomahawk_d3', 'avtomahawk_d4')
        Renders = [ordered]@{ himars = @('avtomahawk'); himars_damaged = @('avtomahawk_d', 'avtomahawk_d1') }
    }
    mshorad = @{ # M-SHORAD Stryker, on the Avenger
        Script  = 'models\mshorad.py'
        Extract = @('art\w3d\avavnger')
        Models  = @('avavnger', 'avavnger_d', 'avavnger_d1', 'avavnger_g', 'avavnger_gd')
        Renders = [ordered]@{ mshorad = @('avavnger', 'avavnger_g'); mshorad_damaged = @('avavnger_d', 'avavnger_d1') }
    }
    leonidas = @{ # Stryker with the Leonidas HPM, on the Microwave tank
        Script  = 'models\leonidas.py'
        Extract = @('art\w3d\avthundrblt')
        Models  = @('avthundrblt', 'avthundrblt_d', 'avthundrblt_d1', 'avthundrblt_d2', 'avthundrblt_d3', 'avthundrblt_d4')
        Renders = [ordered]@{ leonidas = @('avthundrblt'); leonidas_damaged = @('avthundrblt_d', 'avthundrblt_d1') }
    }
    ugv = @{     # small tracked UGV, on the Sentry drone
        Script  = 'models\ugv.py'
        Extract = @('art\w3d\avsentry')
        Models  = @('avsentry', 'avsentry_d', 'avsentry_d1', 'avsentry_d2', 'avsentry_d3', 'avsentry_d4')
        Renders = [ordered]@{ ugv = @('avsentry'); ugv_damaged = @('avsentry_d', 'avsentry_d1') }
    }
    dozer = @{   # armoured D9-style dozer, on the USA Dozer
        Script  = 'models\dozer.py'
        Extract = @('art\w3d\avconstdoz')
        Models  = @('avconstdoz_a', 'avconstdoz_ad', 'avconstdoz_d1', 'avconstdoz_d2', 'avconstdoz_d3', 'avconstdoz_d4', 'avconstdoz_d5')
        Renders = [ordered]@{ dozer = @('avconstdoz_a'); dozer_damaged = @('avconstdoz_ad', 'avconstdoz_d1') }
    }
}
if (-not $Units) { $Units = @($allUnits.Keys) }
$Units = @($Units | ForEach-Object { $_.Split(',') } | Where-Object { $_ })
foreach ($u in $Units) { if (-not $allUnits.Contains($u)) { throw "unknown unit $u (known: $($allUnits.Keys -join ', '))" } }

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

function Invoke-Blender([string[]]$a, [string]$log) {
    # Cycles bakes on the CPU, below normal priority: the GPU and the desktop stay free
    $p = Start-Process -FilePath $blender -ArgumentList $a -NoNewWindow -PassThru -RedirectStandardOutput $log -RedirectStandardError "$log.err"
    try { $p.PriorityClass = 'BelowNormal' } catch { }
    $p.WaitForExit()
    if ($p.ExitCode) { Get-Content $log -Tail 30; Get-Content "$log.err" -Tail 30; throw "blender failed ($log)" }
}

$origW3d = Join-Path $orig 'Art\W3D'
foreach ($u in $Units) {
    $unit = $allUnits[$u]
    # 1. the original models, only for their bones (never packed, never committed)
    # (Generals' W3D.big, then Zero Hour's W3DZH.big, which the game prefers: the SupW_ Aurora is only there)
    foreach ($big in (Join-Path $SteamDir 'ZH_Generals\W3D.big'), (Join-Path $SteamDir 'W3DZH.big')) {
        if (-not (Test-Path $big)) { continue }
        & $python -I (Join-Path $here 'bigtool.py') extract $big $orig @($unit.Extract)
        if ($LASTEXITCODE) { throw "${u}: extracting the original models failed" }
    }

    # 2. the models and textures
    Invoke-Blender @('-b', '--factory-startup', '--python', "`"$(Join-Path $here $unit.Script)`"", '--',
        '--orig', "`"$origW3d`"", '--out', "`"$gen`"", '--size', $Size, '--samples', $Samples) (Join-Path $Out "$u.log")
    Get-ChildItem $gen -Filter 'build-report*.txt' | Get-Content

    # 3. the bones must be the original's
    $pairs = @()
    foreach ($n in $unit.Models) { $pairs += (Join-Path $origW3d "$n.w3d"), (Join-Path $gen "Art\W3D\$n.w3d") }
    & $python -I (Join-Path $here 'bonecheck.py') @pairs
    if ($LASTEXITCODE) { throw "${u}: bone check failed" }
}

# 4. packs: RealismMod.big (plain installs) and zh-content-realism.pak (one-file exe), with every unit built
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
"built $(Join-Path $Out 'RealismMod.big') and $(Join-Path $Out 'zh-content-realism.pak') ($($Units -join ', '))"
# only a build of every unit counts as the release's (pack.ps1 / -IfChanged compare it)
if ($Units.Count -eq $allUnits.Count) { Set-Content $stamp $srcHash } else { Remove-Item $stamp -ErrorAction SilentlyContinue }

# 5. renders of the exported files, read back with the W3D importer
if ($Render) {
    $rd = Join-Path $Out 'renders'
    New-Item -ItemType Directory -Force $rd | Out-Null
    foreach ($u in $Units) {
        foreach ($r in $allUnits[$u].Renders.GetEnumerator()) {
            $files = @($r.Value | ForEach-Object { "`"$(Join-Path $gen "Art\W3D\$_.w3d")`"" })
            Invoke-Blender (@('-b', '--factory-startup', '--python', "`"$(Join-Path $here 'render.py')`"", '--', "`"$addon`"",
                "`"$(Join-Path $rd $r.Key)`"") + $files + @('--views', 'front34,side,rear34,top', '--samples', '48')) (Join-Path $Out "render-$($r.Key).log")
        }
    }
    "renders in $rd"
}
