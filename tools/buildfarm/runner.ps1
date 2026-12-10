# Build-farm runner: takes jobs from the shared queue (see README.md) and runs them on this machine, strictly in
# the background. Started hidden by the Task Scheduler task that install.ps1 registers (at logon, restarted on
# failure); never needs a window, sound, mouse or keyboard.
#
#   - the runner and everything it starts run at Idle priority on every core: whatever Peter runs (a game, the
#     desktop) always goes first, the build gets what is left. Bakes use the CPU only, the GPU stays free
#   - every 30 s it writes hosts\<COMPUTERNAME>.json (its heartbeat) to the share; submit.ps1 only sends work while
#     that is fresh, and takes a job back (deletes running\<id>.json) when it goes stale: the runner then stops it
#   - one job at a time; the realism output dir stays the same between jobs, so a bake cache in it is kept
param(
    [string]$Farm = '\\172.16.1.198\public\ZHO-buildfarm',   # W:\ZHO-buildfarm
    [string]$Root = (Join-Path $env:USERPROFILE 'GeneralsBuild\farm'),
    [string]$RepoUrl = 'https://github.com/patatties/generals-zero-hour-online.git',
    [switch]$Once    # handle at most one job, then stop (testing)
)
$ErrorActionPreference = 'Stop'
$RunnerVersion = 5

# one runner per machine
$mutex = New-Object Threading.Mutex($false, 'Global\ZHO-buildfarm-runner')
if (-not $mutex.WaitOne(0)) { return }

New-Item -ItemType Directory -Force $Root | Out-Null
$logFile = Join-Path $Root 'runner.log'
function Log([string]$m) {
    $line = '{0:yyyy-MM-dd HH:mm:ss} {1}' -f (Get-Date), $m
    Add-Content -Path $logFile -Value $line -Encoding utf8
}
if ((Test-Path $logFile) -and (Get-Item $logFile).Length -gt 5MB) { Move-Item -Force $logFile "$logFile.old" }

# --- background only: idle priority --------------------------------------------------------------
$me = Get-Process -Id $PID
$me.PriorityClass = 'Idle'
Log ("runner v{0} started on {1}, farm {2}" -f $RunnerVersion, $env:COMPUTERNAME, $Farm)

# keep a job's whole process tree at idle priority (build.ps1 raises Blender to BelowNormal; a game build's
# compilers start at normal): every few seconds while it runs
function Get-Descendants([int]$id) {
    $all = @(Get-CimInstance Win32_Process -Property ProcessId, ParentProcessId)
    $ids = @($id); $found = @()
    while ($ids.Count) {
        $kids = @($all | Where-Object { $ids -contains $_.ParentProcessId } | ForEach-Object { [int]$_.ProcessId })
        $kids = @($kids | Where-Object { $found -notcontains $_ -and $_ -ne $id })
        $found += $kids; $ids = $kids
    }
    $found
}
function Set-TreeIdle([int]$id) {
    foreach ($c in Get-Descendants $id) {
        try { $p = Get-Process -Id $c -ErrorAction Stop; if ($p.PriorityClass -ne 'Idle') { $p.PriorityClass = 'Idle' } } catch { }
    }
}
function Stop-Tree([int]$id) { & taskkill.exe /T /F /PID $id 2>&1 | Out-Null }

# --- the share --------------------------------------------------------------------------------------------------------
$dirs = @{}
foreach ($d in 'queue', 'running', 'results', 'hosts', 'batches') { $dirs[$d] = Join-Path $Farm $d }
# a whole file: tmp, then rename over the old one (retried: SMB refuses while a reader has the old one open)
function Write-Json([string]$path, $obj) {
    $tmp = "$path.$PID.tmp"
    [IO.File]::WriteAllText($tmp, (ConvertTo-Json -InputObject $obj -Depth 6), (New-Object Text.UTF8Encoding $false))
    for ($i = 0; ; $i++) {
        try { Move-Item -Force $tmp $path -ErrorAction Stop; return }
        catch { if ($i -ge 9) { Remove-Item -Force $tmp -ErrorAction SilentlyContinue; throw }; Start-Sleep -Milliseconds 300 }
    }
}
function Read-Json([string]$path) {
    for ($i = 0; $i -lt 5; $i++) { try { return (Get-Content $path -Raw -ErrorAction Stop | ConvertFrom-Json) } catch { Start-Sleep -Milliseconds 400 } }
    $null
}
# a shared bake's requester touches batches\<batch>.alive while it waits; gone 3 minutes: its jobs are dropped
function Test-BatchAlive($job) {
    if ($job.type -ne 'bake' -or -not $job.batch) { return $true }   # (bakes queued before runner v5 have no mark)
    $a = Join-Path $dirs.batches "$($job.batch).alive"
    $t = if (Test-Path $a) { (Get-Item $a).LastWriteTimeUtc } else { try { ([datetime]$job.utc).ToUniversalTime() } catch { [datetime]::MinValue } }
    ((Get-Date).ToUniversalTime() - $t).TotalMinutes -lt 3
}
$script:state = 'idle'; $script:jobId = $null; $script:swept = [datetime]::MinValue; $script:dropped = $null
function Send-Heartbeat {
    try {
        foreach ($d in $dirs.Values) { if (-not (Test-Path $d)) { New-Item -ItemType Directory -Force $d | Out-Null } }
        Write-Json (Join-Path $dirs.hosts "$env:COMPUTERNAME.json") ([ordered]@{
            host = $env:COMPUTERNAME; utc = (Get-Date).ToUniversalTime().ToString('o'); state = $script:state
            job = $script:jobId; runner = $RunnerVersion
        })
        return $true
    } catch { Log "heartbeat failed: $($_.Exception.Message)"; return $false }
}

# --- one job ----------------------------------------------------------------------------------------------------------
$src = Join-Path $Root 'src'
$realismOut = Join-Path $env:USERPROFILE 'GeneralsBuild\realism-farm'   # stays between jobs (bake cache)
$tools = Join-Path $env:USERPROFILE 'GeneralsBuild\tools'

function Invoke-Git([string[]]$a) {
    # PowerShell 5.1 under Stop would turn git's harmless stderr into an error: the exit code decides
    $eap = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    try { $out = & git -C $src @a 2>&1 } finally { $ErrorActionPreference = $eap }
    if ($LASTEXITCODE) { throw "git $($a -join ' '): $($out | Out-String)" }
    @($out | Where-Object { $_ -is [string] })
}

function Invoke-Job($job, [string]$runningFile, [string]$resDir) {
    $jobLog = Join-Path $resDir 'job.log'
    # 1. the code: exactly the requested commit (it must be pushed to GitHub)
    if (-not (Test-Path (Join-Path $src '.git'))) {
        & git clone --quiet $RepoUrl $src 2>&1 | Out-Null
        if ($LASTEXITCODE) { throw "git clone failed" }
    }
    Invoke-Git @('fetch', '--quiet', 'origin', $job.ref) | Out-Null
    Invoke-Git @('checkout', '--quiet', '--force', '--detach', 'FETCH_HEAD') | Out-Null
    Invoke-Git @('clean', '-fdq') | Out-Null
    $sha = (Invoke-Git @('rev-parse', 'HEAD') | Select-Object -First 1).Trim()
    Log "job $($job.id): $($job.type) at $($job.ref) ($sha)"

    # 2. the command
    switch ($job.type) {
        'realism' {
            $a = @('-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', "`"$(Join-Path $src 'tools\realism\build.ps1')`"", '-Out', "`"$realismOut`"")
            if ($job.units) { $a += @('-Units', ((@($job.units)) -join ',')) }
            if ($job.size) { $a += @('-Size', [int]$job.size) }
            if ($job.samples) { $a += @('-Samples', [int]$job.samples) }
            if ($job.render) { $a += '-Render' }
            if ($job.cameosOnly) { $a += '-CameosOnly' }
        }
        'bake' {
            # one unit of a bake a requester shares with this host (farmlib.ps1): only the bake and its checks
            $a = @('-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', "`"$(Join-Path $src 'tools\realism\build.ps1')`"", '-Out', "`"$realismOut`"",
                    '-Units', [string]$job.unit, '-BakeOnly', '-Local')
            if ($job.size) { $a += @('-Size', [int]$job.size) }
            if ($job.samples) { $a += @('-Samples', [int]$job.samples) }
        }
        'script' {
            # any script in the repo (code only ever comes from the GitHub commit above), arguments passed as-is
            $rel = [string]$job.script
            if ($rel -match '\.\.' -or [IO.Path]::IsPathRooted($rel) -or $rel -notmatch '\.ps1$') { throw "script must be a .ps1 path inside the repo: $rel" }
            $a = @('-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', "`"$(Join-Path $src $rel)`"")
            foreach ($x in @($job.args)) { if ($null -ne $x) { $a += "`"$x`"" } }
        }
        default { throw "unknown job type '$($job.type)'" }
    }
    $env:ZHO_FARM_JOB = $job.id   # build.ps1: never share this job's bakes again
    $p = Start-Process -FilePath 'powershell.exe' -ArgumentList $a -WorkingDirectory $src -NoNewWindow -PassThru `
        -RedirectStandardOutput $jobLog -RedirectStandardError "$jobLog.err"
    $handle = $p.Handle   # keeps ExitCode readable
    $last = Get-Date
    while (-not $p.WaitForExit(5000)) {
        Set-TreeIdle $p.Id
        if (-not (Test-Path $runningFile) -or -not (Test-BatchAlive $job)) {
            Log "job $($job.id): taken back by the requester (or it is gone), stopping"
            Stop-Tree $p.Id
            return @{ status = 'cancelled'; sha = $sha }
        }
        if (((Get-Date) - $last).TotalSeconds -ge 30) { Send-Heartbeat | Out-Null; $last = Get-Date }
    }
    $code = $p.ExitCode

    # 3. the results next to the log (the realism dir minus EA's extracted models and the preview scenes)
    if ($job.type -eq 'bake') {
        $ud = Join-Path $realismOut "units\$($job.unit)"
        if (-not $code -and (Test-Path $ud)) { & robocopy.exe $ud (Join-Path $resDir "units\$($job.unit)") /E /NFL /NDL /NJH /NJS /NP /R:2 /W:5 /XF '*.blend' | Out-Null }
    }
    if ($job.type -eq 'realism' -and (Test-Path $realismOut)) {
        & robocopy.exe $realismOut $resDir /E /NFL /NDL /NJH /NJS /NP /R:2 /W:5 /XD orig preview 'preview-*' /XF '*.blend' '*.npz' | Out-Null
    }
    if ($job.collect) {   # 'script' jobs: files or folders (relative to the repo or absolute) to bring back
        foreach ($c in @($job.collect)) {
            $path = if ([IO.Path]::IsPathRooted($c)) { $c } else { Join-Path $src $c }
            if (Test-Path $path) { Copy-Item -Recurse -Force $path $resDir }
        }
    }
    @{ status = $(if ($code) { 'failed' } else { 'ok' }); exitCode = $code; sha = $sha }
}

# --- the loop ---------------------------------------------------------------------------------------------------------
# a job this host was on when it stopped (restart, reboot, crash) goes back to the queue: its requester still waits
if (Send-Heartbeat) {
    foreach ($f in Get-ChildItem $dirs.running -Filter '*.json' -ErrorAction SilentlyContinue) {
        $j = Read-Json $f.FullName
        if ($j -and $j.host -and $j.host -ne $env:COMPUTERNAME) { continue }
        Remove-Item -Recurse -Force (Join-Path $dirs.results ([IO.Path]::GetFileNameWithoutExtension($f.Name))) -ErrorAction SilentlyContinue
        try { Move-Item $f.FullName (Join-Path $dirs.queue $f.Name) -ErrorAction Stop; Log "$($f.Name): back in the queue (this host stopped during it)" } catch { }
    }
}
while ($true) {
    $online = Send-Heartbeat
    $next = $null
    if ($online) {
        # shortest first: the one-unit bakes of a shared bake (someone is waiting, baking the other end), in table
        # order; then whole jobs, oldest first. Bakes whose requester is gone leave the queue.
        $cands = @()
        foreach ($f in Get-ChildItem $dirs.queue -Filter '*.json' -ErrorAction SilentlyContinue) {
            $j = Read-Json $f.FullName
            if (-not $j) { continue }
            if (-not (Test-BatchAlive $j)) {
                Remove-Item -Force $f.FullName -ErrorAction SilentlyContinue
                if ($script:dropped -ne $j.batch) { Log "batch $($j.batch) of $($j.from): requester gone, its jobs dropped"; $script:dropped = $j.batch }
                continue
            }
            $cands += [pscustomobject]@{ File = $f; Rank = $(if ($j.type -eq 'bake') { 0 } else { 1 }) }
        }
        $next = $cands | Sort-Object Rank, { $_.File.Name } | Select-Object -First 1 | ForEach-Object { $_.File }
        # once an hour: results nobody fetched for a day, and old batch marks
        if (((Get-Date) - $script:swept).TotalHours -ge 1) {
            $script:swept = Get-Date
            Get-ChildItem $dirs.results, $dirs.batches -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-1) } |
                ForEach-Object { Remove-Item -Recurse -Force $_.FullName -ErrorAction SilentlyContinue }
        }
    }
    if ($next) {
        $runningFile = Join-Path $dirs.running $next.Name
        $claimed = $false
        try { Move-Item $next.FullName $runningFile -ErrorAction Stop; $claimed = $true } catch { }   # someone else took it
        if ($claimed) {
            $job = Read-Json $runningFile
            if (-not $job) { Log "$($next.Name): unreadable, dropped"; Remove-Item -Force $runningFile -ErrorAction SilentlyContinue; continue }
            $script:state = 'busy'; $script:jobId = $job.id
            Send-Heartbeat | Out-Null
            $resDir = Join-Path $dirs.results $job.id
            New-Item -ItemType Directory -Force $resDir | Out-Null
            $t0 = Get-Date
            try { $r = Invoke-Job $job $runningFile $resDir }
            catch { Log "job $($job.id) error: $($_.Exception.Message)"; $r = @{ status = 'error'; error = $_.Exception.Message } }
            $r.id = $job.id; $r.host = $env:COMPUTERNAME; $r.minutes = [math]::Round(((Get-Date) - $t0).TotalMinutes, 1)
            $r.finishedUtc = (Get-Date).ToUniversalTime().ToString('o')
            Log "job $($job.id): $($r.status) in $($r.minutes) min"
            if ($r.status -ne 'cancelled') { Write-Json (Join-Path $resDir 'result.json') $r }
            else { Remove-Item -Recurse -Force $resDir -ErrorAction SilentlyContinue }
            Remove-Item -Force $runningFile -ErrorAction SilentlyContinue
            $script:state = 'idle'; $script:jobId = $null
            if ($Once) { Send-Heartbeat | Out-Null; break }
            continue
        }
    }
    if ($Once -and -not $next) { break }
    Start-Sleep -Seconds 10   # a shared bake's first unit should not wait long
}
