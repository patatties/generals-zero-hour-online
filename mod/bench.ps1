# Logic tick benchmark: plays replays headless (no window, no sound, no input) and reports ms per tick.
# Runs at below-normal priority so the PC stays usable. Results are appended to
# %USERPROFILE%\GeneralsBuild\bench\results.csv, one row per replay, so builds can be compared.
#
#   powershell -ExecutionPolicy Bypass -File mod\bench.ps1 -Replays C:\path\a.rep,C:\path\b.rep -Label baseline
#
# A replay only plays back without mismatches on the same exe build that recorded it (or one with
# identical simulation). Use -IgnoreSyncErrors to time a replay from another build (e.g. retail) anyway;
# the crc_trace column then shows whether two of our builds simulate that replay identically.
param(
    [Parameter(Mandatory)] [string[]]$Replays,
    [string]$Label = (Get-Date -Format 'yyyyMMdd-HHmm'),
    [string]$Exe = (Join-Path $env:USERPROFILE 'GeneralsBuild\win32\GeneralsMD\Release\generalszh.exe'),
    [string]$GameDir = "${env:ProgramFiles(x86)}\Steam\steamapps\common\Command & Conquer Generals - Zero Hour",
    [int]$Runs = 1,
    [switch]$IgnoreSyncErrors
)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path $Exe)) { throw "Exe not found: $Exe (run mod\build.ps1 first)" }
if (-not (Test-Path $GameDir)) { throw "Game folder not found: $GameDir" }

$outDir = Join-Path $env:USERPROFILE 'GeneralsBuild\bench'
New-Item -ItemType Directory -Force $outDir | Out-Null
$csv = Join-Path $outDir 'results.csv'
if (-not (Test-Path $csv)) {
    'date,label,replay,run,ticks,total_ms,mean_ms,p50_ms,p95_ms,p99_ms,max_ms,over33ms,mismatch,crc_trace,minutes' | Set-Content $csv
}

foreach ($rep in $Replays) {
    $repPath = (Resolve-Path $rep).Path
    for ($run = 1; $run -le $Runs; $run++) {
        $log = Join-Path $outDir ("{0}_{1}_{2}.log" -f $Label, [IO.Path]::GetFileNameWithoutExtension($repPath), $run)
        $argList = @('-headless', '-noaudio', '-replay', "`"$repPath`"", '-setCwd', "`"$GameDir`"")
        if ($IgnoreSyncErrors) { $argList += '-ignoreReplaySyncErrors' }
        Write-Host "[$Label] $repPath (run $run/$Runs)"
        # Hidden window on the normal desktop (SW_HIDE), never focused: -headless crashes on an invisible
        # desktop (see mod/test/zh.ps1), and -NoNewWindow could still show the game window.
        $p = Start-Process -FilePath $Exe -ArgumentList $argList -WindowStyle Hidden -PassThru `
                -RedirectStandardOutput $log -RedirectStandardError "$log.err"
        $null = $p.Handle   # keep the process handle, otherwise ExitCode stays empty after the exit (PowerShell quirk)
        try { $p.PriorityClass = 'BelowNormal' } catch { }
        $p.WaitForExit()

        $text = Get-Content $log -Raw
        $mismatch = [int]($text -match 'CRC Mismatch|Errors occurred: [1-9]')
        if ($p.ExitCode -and $p.ExitCode -ne 0 -and -not $IgnoreSyncErrors) { Write-Warning "Exit code $($p.ExitCode) for $repPath" }
        $m = [regex]::Match($text, 'TickStats replay="[^"]*" ticks=(\d+) total_ms=(\S+) mean_ms=(\S+) p50_ms=(\S+) p95_ms=(\S+) p99_ms=(\S+) max_ms=(\S+) over33ms=(\d+)')
        # With -IgnoreSyncErrors every CRC check of a replay from another build prints the CRC our build
        # computed. A hash of that list is a fingerprint of the simulation: two builds with the same
        # crc_trace on the same replay simulated it identically.
        $crcs = [regex]::Matches($text, 'InGame:([0-9A-F]{8})') | ForEach-Object { $_.Groups[1].Value }
        $crcTrace = if ($crcs) {
            $sha = [Security.Cryptography.SHA1]::Create()
            -join ($sha.ComputeHash([Text.Encoding]::ASCII.GetBytes($crcs -join ',')) | Select-Object -First 6 | ForEach-Object { $_.ToString('x2') })
        } else { '' }
        $minutes = ([regex]::Match($text, 'TickMinutes(.*)').Groups[1].Value.Trim()) -replace ' ', ';'
        if (-not $m.Success) { Write-Warning "No TickStats in $log (exit $($p.ExitCode))"; continue }
        $g = $m.Groups
        $row = @((Get-Date -Format s), $Label, [IO.Path]::GetFileName($repPath), $run) + (1..8 | ForEach-Object { $g[$_].Value }) + @($mismatch, $crcTrace, $minutes)
        ($row -join ',') | Add-Content $csv
        foreach ($line in ($text -split "`n" | Where-Object { $_ -match '^Tick(Cpu|Sections|Modules|Spike|Worst|Behavior|Collide)' })) { Write-Host "  $($line.Trim())" }
        Write-Host ("  ticks={0} mean={1} ms p99={2} ms max={3} ms >33ms={4} mismatch={5} crc_trace={6}" -f $g[1].Value, $g[3].Value, $g[6].Value, $g[7].Value, $g[8].Value, $mismatch, $crcTrace)
    }
}
Write-Host "Results: $csv"
