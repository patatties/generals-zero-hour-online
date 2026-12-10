# Real-units on/off sync check: the realism pak may change only what is drawn, never the simulation. Records an
# all-AI skirmish with Real-units on and one with it off (the stress test spawns -Units for every side one second
# in), then plays each replay back with Real-units on and with it off. A playback ends with exit code 1 on any CRC
# mismatch (ReplaySimulation.cpp; -headless, so it quits at the end), so all four must exit 0. Every run is a -background test run (mod\test\zh.ps1: no
# focus, mouse, keyboard or sound), one game at a time on this PC: it waits while any other generals process runs.
#
#   tools\realism\synccheck.ps1 -Pak <zh-content-realism.pak> -Out <dir> [-Exe <generals.exe>]
#       [-Units 'AmericaInfantryRanger,ChinaInfantryRedguard'] [-Minutes 1] [-Stress 20] [-Map 'dust devil'] [-Seed 7]
param(
    [Parameter(Mandatory)][string]$Pak,
    [Parameter(Mandatory)][string]$Out,
    [string]$Exe = (Join-Path $env:USERPROFILE 'GeneralsBuild\dist\generals.exe'),
    [string]$Units = '',            # templates the stress test spawns (engine: ZHO_STRESS_UNITS); empty: its own lists
    [int]$Minutes = 1,
    [int]$Stress = 20,
    [string]$Map = 'dust devil',
    [int]$Seed = 7,
    [int]$TimeoutSeconds = 900
)
$ErrorActionPreference = 'Stop'
$zh = Join-Path $PSScriptRoot '..\..\mod\test\zh.ps1'
if ($Exe -like 'W:*') { throw 'never test from W:\ (copy the exe to a local folder)' }
New-Item -ItemType Directory -Force $Out | Out-Null
$Out = (Resolve-Path $Out).Path
$modDir = Join-Path $Out 'content-mod'
$noneDir = Join-Path $Out 'content-none'
New-Item -ItemType Directory -Force $modDir, $noneDir | Out-Null
Copy-Item $Pak (Join-Path $modDir 'zh-content-realism.pak') -Force

function Wait-NoGame {
    # one game instance at a time on this PC (all threads): wait until no generals process runs
    $t0 = Get-Date
    while (@(Get-Process | Where-Object { $_.ProcessName -match 'generals' }).Count) {
        if (((Get-Date) - $t0).TotalSeconds -gt 1800) { throw 'another game has been running for 30 minutes' }
        Start-Sleep -Seconds 5
    }
}

function Invoke-Game([string]$label, [bool]$real, [string]$gameArgs) {
    $saves = Join-Path $Out "saves-$label"
    New-Item -ItemType Directory -Force $saves | Out-Null
    Remove-Item (Join-Path $saves 'content\*') -ErrorAction SilentlyContinue
    $env:ZHO_CONTENT_DIR = $(if ($real) { $modDir } else { $noneDir })
    $env:ZHO_REALISM = $(if ($real) { '1' } else { '0' })
    $env:ZHO_STRESS_UNITS = $Units
    Wait-NoGame
    $o = & $zh start -Exe $Exe -Saves $saves -GameArgs $gameArgs
    $launcher = [int]([regex]::Match(($o -join ' '), 'pid (\d+)').Groups[1].Value)
    $runPrefix = [IO.Path]::GetFullPath((Join-Path $saves 'run-test'))
    $game = $null
    $t0 = Get-Date
    try {
        while (-not $game -and ((Get-Date) - $t0).TotalSeconds -lt 120) {
            $c = Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith($runPrefix, 'OrdinalIgnoreCase') } |
                Select-Object -First 1
            if ($c) { $game = Get-Process -Id $c.ProcessId -ErrorAction SilentlyContinue; if ($game) { $null = $game.Handle } }
            else { Start-Sleep -Milliseconds 300 }
        }
        if (-not $game) { throw "${label}: the game did not start" }
        if (-not $game.WaitForExit($TimeoutSeconds * 1000)) { throw "${label}: still running after $TimeoutSeconds s" }
        return $game.ExitCode
    } finally {
        try { & $zh stop -Exe $Exe -Saves $saves -Run $launcher 2>$null | Out-Null } catch { }   # gone already after a normal exit
        Remove-Item Env:ZHO_CONTENT_DIR, Env:ZHO_REALISM, Env:ZHO_STRESS_UNITS -ErrorAction SilentlyContinue
    }
}

$reps = @{}
foreach ($rec in @(@{ n = 'on'; r = $true }, @{ n = 'off'; r = $false })) {
    $label = "rec-$($rec.n)"
    $code = Invoke-Game $label $rec.r ("-xres 800 -yres 600 -autoSkirmish `"$Map`" -autoSkirmishAI 2 -autoSkirmishMinutes $Minutes " +
        "-autoSkirmishSeed $Seed -autoSkirmishStress $Stress")
    $rep = Get-ChildItem (Join-Path $Out "saves-$label") -Recurse -Filter '*.rep' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $rep) { throw "${label}: no replay recorded (exit $code)" }
    $dst = Join-Path $Out "realunits-$($rec.n).rep"
    Copy-Item $rep.FullName $dst -Force
    $reps[$rec.n] = $dst
    "recorded $dst (Real-units $($rec.n), exit $code, $([math]::Round($rep.Length / 1KB)) KB)"
}

$bad = 0
foreach ($r in 'on', 'off') {
    foreach ($p in @(@{ n = 'on'; r = $true }, @{ n = 'off'; r = $false })) {
        $code = Invoke-Game "play-$r-$($p.n)" $p.r "-headless -replay `"$($reps[$r])`""
        $ok = $code -eq 0
        if (-not $ok) { $bad++ }
        "{0} replay recorded with Real-units {1}, played with Real-units {2}: exit {3}" -f $(if ($ok) { 'OK  ' } else { 'FAIL' }), $r, $p.n, $code
    }
}
"sync check: " + $(if ($bad) { "$bad of 4 playbacks FAILED" } else { 'all 4 playbacks in sync' })
if ($bad) { exit 1 }
