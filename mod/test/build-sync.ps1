# Cross-build sync check: two builds that must simulate the same (a render-only change, like the HD terrain or the
# camera) record an all-AI skirmish each, drawn in the background with Real-units on, and each replay is played
# back headless by both builds. A playback exits 1 on any CRC mismatch (ReplaySimulation.cpp), so all four must
# exit 0. Every run is a -background test run (mod\test\zh.ps1: no focus, mouse, keyboard or sound) and waits
# while any other generals process runs.
#
#   mod\test\build-sync.ps1 -ExeA <generals.exe> -ExeB <generals.exe> -Out <dir> [-Minutes 2] [-Stress 20]
#       [-Map 'twilight flame'] [-AI 3] [-Seed 7]
# Content (zh-content-*.pak) comes from next to each exe.
param(
    [Parameter(Mandatory)][string]$ExeA,
    [Parameter(Mandatory)][string]$ExeB,
    [Parameter(Mandatory)][string]$Out,
    [int]$Minutes = 2,
    [int]$Stress = 20,
    [string]$Map = 'twilight flame',
    [int]$AI = 3,
    [int]$Seed = 7,
    [int]$TimeoutSeconds = 900
)
$ErrorActionPreference = 'Stop'
$zh = Join-Path $PSScriptRoot 'zh.ps1'
foreach ($e in $ExeA, $ExeB) { if ($e -like 'W:*') { throw 'never test from W:\ (copy the exe to a local folder)' } }
New-Item -ItemType Directory -Force $Out | Out-Null
$Out = (Resolve-Path $Out).Path

function Wait-NoGame {
    $t0 = Get-Date
    while (@(Get-Process | Where-Object { $_.ProcessName -match 'generals' }).Count) {
        if (((Get-Date) - $t0).TotalSeconds -gt 3600) { throw 'another game has been running for an hour' }
        Start-Sleep -Seconds 5
    }
}

function Invoke-Game([string]$label, [string]$exe, [string]$gameArgs) {
    $saves = Join-Path $Out "saves-$label"
    New-Item -ItemType Directory -Force $saves | Out-Null
    $env:ZHO_CONTENT_DIR = Split-Path $exe -Parent
    $env:ZHO_REALISM = '1'
    Wait-NoGame
    $o = & $zh start -Exe $exe -Saves $saves -GameArgs $gameArgs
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
        try { & $zh stop -Exe $exe -Saves $saves -Run $launcher 2>$null | Out-Null } catch { }
        Remove-Item Env:ZHO_CONTENT_DIR, Env:ZHO_REALISM -ErrorAction SilentlyContinue
    }
}

$exes = @{ A = $ExeA; B = $ExeB }
$reps = @{}
foreach ($k in 'A', 'B') {
    $label = "rec-$k"
    $code = Invoke-Game $label $exes[$k] ("-xres 1280 -yres 720 -autoSkirmish `"$Map`" -autoSkirmishAI $AI -autoSkirmishMinutes $Minutes " +
        "-autoSkirmishSeed $Seed -autoSkirmishStress $Stress")
    $rep = Get-ChildItem (Join-Path $Out "saves-$label") -Recurse -Filter '*.rep' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $rep) { throw "${label}: no replay recorded (exit $code)" }
    $dst = Join-Path $Out "build-$k.rep"
    Copy-Item $rep.FullName $dst -Force
    $reps[$k] = $dst
    "recorded $dst with $($exes[$k]) (exit $code, $([math]::Round($rep.Length / 1KB)) KB)"
}
$bad = 0
foreach ($r in 'A', 'B') {
    foreach ($p in 'A', 'B') {
        $code = Invoke-Game "play-$r-by-$p" $exes[$p] "-headless -replay `"$($reps[$r])`""
        $ok = $code -eq 0
        if (-not $ok) { $bad++ }
        '{0} replay of build {1} played by build {2}: exit {3}' -f $(if ($ok) { 'OK  ' } else { 'FAIL' }), $r, $p, $code
    }
}
'build sync check: ' + $(if ($bad) { "$bad of 4 playbacks FAILED" } else { 'all 4 playbacks in sync' })
if ($bad) { exit 1 }
