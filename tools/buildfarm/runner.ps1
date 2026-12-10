# Build-farm runner: takes jobs from the shared queue (see README.md) and runs them on this machine, strictly in
# the background. Started hidden by the Task Scheduler task that install.ps1 registers (at logon, restarted on
# failure); never needs a window, sound, mouse or keyboard.
#
#   - everything it starts runs at Idle priority on every core: whatever Peter runs (a game, the desktop) always
#     goes first, the build gets what is left. Bakes use the CPU only, the GPU stays free. The runner itself (it
#     mostly sleeps) runs at BelowNormal, so a game that takes every core cannot starve its heartbeat
#   - a thread of its own writes hosts\<COMPUTERNAME>.json (its heartbeat) every 15 s, also while the main loop
#     is busy (git, copying results); requesters only send work while it is fresh, and take a job back when it
#     stops changing for minutes: the runner then stops that job
#   - one job at a time; the realism output dir stays the same between jobs, so a bake cache in it is kept
#   - it keeps itself up to date: when idle, every 10 minutes it compares itself with tools\buildfarm\runner.ps1 on
#     GitHub's main; a different one that parses replaces this file (the old one stays as runner.ps1.prev) and is
#     started in its place, hidden, before this one ends
param(
    [string]$Farm = '\\172.16.1.198\public\ZHO-buildfarm',   # W:\ZHO-buildfarm
    [string]$Root = (Join-Path $env:USERPROFILE 'GeneralsBuild\farm'),
    [string]$RepoUrl = 'https://github.com/patatties/generals-zero-hour-online.git',
    [switch]$Once    # handle at most one job, then stop (testing)
)
$ErrorActionPreference = 'Stop'
$RunnerVersion = 7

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

# --- background only --------------------------------------------------------------------------------------------------
# the runner: BelowNormal (it only polls; Idle let a game starve it for minutes and its heartbeat went stale). Every
# process it starts is set to Idle at once (Start-Job below) and kept there (Set-TreeIdle).
$me = Get-Process -Id $PID
$me.PriorityClass = 'BelowNormal'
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
# a shared bake's requester rewrites batches\<batch>.alive while it waits (its own thread, every 15 s). Judged by
# this machine's clock only: the mark must CHANGE (seq/utc) within 10 minutes; the clocks of the two machines are
# never compared (this one runs without the time service, a few minutes of skew must not drop a live bake).
$script:batchSeen = @{}
function Test-BatchAlive($job) {
    if ($job.type -ne 'bake' -or -not $job.batch) { return $true }   # (bakes queued before runner v5 have no mark)
    $a = Join-Path $dirs.batches "$($job.batch).alive"
    $v = if (Test-Path $a) { $m = Read-Json $a; if ($m) { "$($m.seq)|$($m.utc)" } else { $null } } else { 'none' }
    $s = $script:batchSeen[$job.batch]
    if (-not $s -or ($v -and $v -ne $s.v)) { $script:batchSeen[$job.batch] = @{ v = $v; t = Get-Date }; return $true }
    ((Get-Date) - $s.t).TotalMinutes -lt 10
}
$script:state = 'idle'; $script:jobId = $null; $script:swept = [datetime]::MinValue; $script:dropped = $null

# the heartbeat: a thread of its own (highest in this process), so nothing the main loop does (git, robocopy, CIM queries, a
# game taking every core) can hold it up. The main loop only sets $hb.state / $hb.job.
$hb = [hashtable]::Synchronized(@{ state = 'idle'; job = $null; stop = $false; ok = $false; error = $null; beats = 0 })
$hbPs = [powershell]::Create()
[void]$hbPs.AddScript({
    param($hb, $path, $hostName, $version)
    [Threading.Thread]::CurrentThread.Priority = 'Highest'   # BelowNormal + 2: level with a game's normal threads
    $seq = 0
    while (-not $hb.stop) {
        try {
            $seq++
            $json = ConvertTo-Json -InputObject ([ordered]@{ host = $hostName; utc = (Get-Date).ToUniversalTime().ToString('o'); seq = $seq
                state = $hb.state; job = $hb.job; runner = $version })
            $tmp = "$path.hb.tmp"
            [IO.File]::WriteAllText($tmp, $json, (New-Object Text.UTF8Encoding $false))
            for ($i = 0; ; $i++) { try { [IO.File]::Copy($tmp, $path, $true); break } catch { if ($i -ge 9) { throw }; Start-Sleep -Milliseconds 300 } }
            [IO.File]::Delete($tmp)
            $hb.ok = $true; $hb.beats = $seq; $hb.error = $null
        } catch { $hb.ok = $false; $hb.error = $_.Exception.Message }
        for ($w = 0; $w -lt 15 -and -not $hb.stop; $w++) { Start-Sleep -Seconds 1 }
    }
}).AddArgument($hb).AddArgument((Join-Path $dirs.hosts "$env:COMPUTERNAME.json")).AddArgument($env:COMPUTERNAME).AddArgument($RunnerVersion)
$script:hbErr = $null
function Send-Heartbeat {
    # the share's folders, and the state for the heartbeat thread; $true while the share is reachable
    try {
        foreach ($d in $dirs.Values) { if (-not (Test-Path $d)) { New-Item -ItemType Directory -Force $d | Out-Null } }
        $hb.state = $script:state; $hb.job = $script:jobId
        if ($hb.error -and $hb.error -ne $script:hbErr) { Log "heartbeat failed: $($hb.error)" }
        $script:hbErr = $hb.error
        return $true
    } catch { Log "share not reachable: $($_.Exception.Message)"; return $false }
}
foreach ($d in $dirs.Values) { try { if (-not (Test-Path $d)) { New-Item -ItemType Directory -Force $d | Out-Null } } catch { } }
$hbHandle = $hbPs.BeginInvoke()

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
    try { $p.PriorityClass = 'Idle' } catch { }   # at once (it starts at the runner's BelowNormal)
    $treeIdle = [datetime]::MinValue
    $last = Get-Date
    while (-not $p.WaitForExit(5000)) {
        if (((Get-Date) - $treeIdle).TotalSeconds -ge 15) { Set-TreeIdle $p.Id; $treeIdle = Get-Date }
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

# --- updating itself ------------------------------------------------------------------------------------------------
# $true: a new runner from GitHub's main is in place and running; this one must end now
$script:updateCheck = [datetime]::MinValue
function Update-Runner {
    try {
        if (-not (Test-Path (Join-Path $src '.git'))) { return $false }
        $eap = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
        try {
            & git -C $src fetch --quiet origin main 2>$null
            if ($LASTEXITCODE) { return $false }
            # the file's bytes as they are (a PowerShell pipeline would re-decode them with the console code page)
            $tmp = Join-Path $Root 'runner.ps1.new'
            & cmd.exe /c "git -C `"$src`" show FETCH_HEAD:tools/buildfarm/runner.ps1 > `"$tmp`" 2>nul"
            if ($LASTEXITCODE -or -not (Test-Path $tmp)) { return $false }
            $new = [IO.File]::ReadAllText($tmp); Remove-Item -Force $tmp
            if (-not $new) { return $false }
            $sha = (& git -C $src rev-parse FETCH_HEAD 2>$null | Select-Object -First 1)
        } finally { $ErrorActionPreference = $eap }
        $me = $PSCommandPath
        $old = [IO.File]::ReadAllText($me)
        # line endings do not count (git may check the file out with LF or CRLF)
        if ($new.Replace("`r`n", "`n").Trim() -eq $old.Replace("`r`n", "`n").Trim()) { return $false }
        $errs = $null
        [void][Management.Automation.Language.Parser]::ParseInput($new, [ref]$null, [ref]$errs)
        if ($errs) { Log "update: main's runner.ps1 ($sha) does not parse, staying on v$RunnerVersion"; return $false }
        Copy-Item -Force $me "$me.prev"
        [IO.File]::WriteAllText($me, $new, (New-Object Text.UTF8Encoding $false))
        Log "update: runner.ps1 from main ($sha), restarting"
        # the new one starts as soon as this one lets go of the mutex; hidden like the task starts it. (If this
        # fails, the task's 15-minute trigger starts the new file anyway.)
        $hb.stop = $true
        $mutex.ReleaseMutex()
        Start-Process -FilePath "$env:WINDIR\System32\conhost.exe" -WindowStyle Hidden -ArgumentList ('--headless powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "{0}" -Farm "{1}" -Root "{2}"' -f $me, $Farm, $Root)
        return $true
    } catch { Log "update failed: $($_.Exception.Message)"; return $false }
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
    if (-not $next -and -not $Once -and ((Get-Date) - $script:updateCheck).TotalMinutes -ge 10) {
        $script:updateCheck = Get-Date
        if (Update-Runner) { break }
    }
    Start-Sleep -Seconds 10   # a shared bake's first unit should not wait long
}
