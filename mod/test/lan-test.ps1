# Unattended LAN match on one PC: a host and 1..7 joiners, each a -background test run (no focus, mouse,
# keyboard or sound) with its own profile and loopback address (127.0.0.1 host, 127.0.0.2.. joiners).
# The game walks itself through the LAN lobby (engine: GameNetwork/NetTest.h), plays an idle match and
# writes NetTest\result.txt in each profile. This script waits for the results, prints them and stops the runs.
#   lan-test.ps1 [-Exe <generals.exe>] [-Players 2] [-Seconds 60] [-Loss 0] [-DesyncPlayer 0] [-DesyncFrame 600] [-Stress 0]
#   -Loss <percent>      every instance drops that share of incoming game packets
#   -DesyncPlayer <n>    joiner n (1-based) reports a wrong CRC from -DesyncFrame on (mismatch handling test)
#   -Stress <units>      at 1 s every player gets that many units that attack-move across the map (pathfinding load)
#   -StressFormation     the stress groups move in formation (AoE2-style formation move) instead
param(
    [string]$Exe = (Join-Path $env:USERPROFILE 'GeneralsBuild\dist\generals.exe'),
    [int]$Players = 2,
    [int]$Seconds = 60,
    [int]$Loss = 0,
    [int]$DesyncPlayer = 0,
    [int]$DesyncFrame = 600,
    [int]$Stress = 0,
    [switch]$StressFormation,
    [string]$Root = (Join-Path $env:USERPROFILE 'GeneralsBuild\lan-test'),
    [int]$TimeoutSeconds = 0
)
$ErrorActionPreference = 'Stop'
$zh = Join-Path $PSScriptRoot 'zh.ps1'
if ($Players -lt 2 -or $Players -gt 8) { throw '-Players 2..8' }
if (-not $TimeoutSeconds) { $TimeoutSeconds = $Seconds * 4 + 180 }

$runs = @()
for ($i = 0; $i -lt $Players; $i++) {
    $saves = Join-Path $Root "p$i"
    Remove-Item -Recurse -Force (Join-Path $saves 'NetTest'), (Join-Path $saves 'Desync') -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force $saves | Out-Null
    $ip = "127.0.0.$($i + 1)"
    $role = if ($i -eq 0) { 'host' } else { 'join' }
    $args = "-xres 800 -yres 600 -netTest $role -netTestIP $ip -netTestName Test$i -netTestSeconds $Seconds -netTestPlayers $Players"
    if ($i -gt 0) { $args += ' -netTestJoin 127.0.0.1' }
    if ($Loss) { $args += " -netTestLoss $Loss" }
    if ($Stress) { $args += " -netTestStress $Stress" }
    if ($StressFormation) { $args += " -stressFormation" }
    if ($DesyncPlayer -and $i -eq $DesyncPlayer) { $args += " -netTestDesyncFrame $DesyncFrame" }
    $out = & $zh start -Exe $Exe -Saves $saves -GameArgs $args
    $out
    $runPid = [int]([regex]::Match(($out -join ' '), 'pid (\d+)').Groups[1].Value)
    $runs += [pscustomobject]@{ Index = $i; Saves = $saves; Pid = $runPid; Role = $role }
    if ($i -eq 0) { Start-Sleep -Seconds 8 }   # host first, so the joiners find its game
}

$deadline = (Get-Date).AddSeconds($TimeoutSeconds)
while ((Get-Date) -lt $deadline) {
    $done = @($runs | Where-Object { Test-Path (Join-Path $_.Saves 'NetTest\result.txt') })
    if ($done.Count -eq $runs.Count) { break }
    Start-Sleep -Seconds 5
}

$failed = $false
foreach ($r in $runs) {
    $file = Join-Path $r.Saves 'NetTest\result.txt'
    "--- player $($r.Index) ($($r.Role)) ---"
    if (Test-Path $file) { Get-Content $file } else { 'no result (timed out)'; $failed = $true }
    $report = Get-ChildItem (Join-Path $r.Saves 'Desync') -Filter 'Desync-*.txt' -ErrorAction SilentlyContinue | Sort-Object LastWriteTime | Select-Object -Last 1
    if ($report) { "desyncReport=$($report.FullName)" }
}
foreach ($r in $runs) { try { & $zh stop -Saves $r.Saves -Exe $Exe -Run $r.Pid | Out-Null } catch {} }
if ($failed) { exit 1 }
