# Build-farm runner: takes jobs from the shared queue (see README.md) and runs them on this machine, strictly in
# the background. Started hidden by the Task Scheduler task that install.ps1 registers (at logon, restarted on
# failure); never needs a window, sound, mouse or keyboard.
#
#   - the runner and everything it starts run at Idle priority, pinned to the CPU's efficiency cores when it has
#     them (else all cores but 4), so games and the desktop keep the performance cores and the GPU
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
$RunnerVersion = 1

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

# --- background only: idle priority, efficiency cores --------------------------------------------------------------
Add-Type @'
using System; using System.Runtime.InteropServices;
public static class ZhoCpu {
    [DllImport("kernel32.dll", SetLastError=true)] static extern bool GetLogicalProcessorInformationEx(int rel, IntPtr buf, ref int len);
    // affinity mask of the cores with the lowest efficiency class (E-cores); 0 when all cores are alike
    public static long EfficiencyMask() {
        int len = 0; GetLogicalProcessorInformationEx(0, IntPtr.Zero, ref len);
        IntPtr b = Marshal.AllocHGlobal(len);
        try {
            if (!GetLogicalProcessorInformationEx(0, b, ref len)) return 0;
            long low = 0; int minEff = 255, maxEff = 0, off = 0;
            while (off < len) { int size = Marshal.ReadInt32(b, off + 4); int eff = Marshal.ReadByte(b, off + 9);
                if (eff < minEff) minEff = eff; if (eff > maxEff) maxEff = eff; off += size; }
            if (minEff == maxEff) return 0;
            off = 0;
            while (off < len) { int size = Marshal.ReadInt32(b, off + 4); int eff = Marshal.ReadByte(b, off + 9);
                long mask = Marshal.ReadInt64(b, off + 8 + 24); if (eff == minEff) low |= mask; off += size; }
            return low;
        } finally { Marshal.FreeHGlobal(b); }
    }
}
'@
$mask = [ZhoCpu]::EfficiencyMask()
if (-not $mask) {
    $n = [Environment]::ProcessorCount
    $mask = if ($n -gt 6) { ([long]1 -shl ($n - 4)) - 1 } else { ([long]1 -shl $n) - 1 }
}
$me = Get-Process -Id $PID
$me.PriorityClass = 'Idle'
$me.ProcessorAffinity = [IntPtr]$mask      # inherited by every process the runner starts
Log ("runner v{0} started on {1}, cores 0x{2:X}, farm {3}" -f $RunnerVersion, $env:COMPUTERNAME, $mask, $Farm)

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
foreach ($d in 'queue', 'running', 'results', 'hosts') { $dirs[$d] = Join-Path $Farm $d }
function Write-Json([string]$path, $obj) {
    $tmp = "$path.$PID.tmp"
    $obj | ConvertTo-Json -Depth 6 | Set-Content -Path $tmp -Encoding utf8
    Move-Item -Force $tmp $path
}
$script:state = 'idle'; $script:jobId = $null
function Send-Heartbeat {
    try {
        foreach ($d in $dirs.Values) { if (-not (Test-Path $d)) { New-Item -ItemType Directory -Force $d | Out-Null } }
        Write-Json (Join-Path $dirs.hosts "$env:COMPUTERNAME.json") ([ordered]@{
            host = $env:COMPUTERNAME; utc = (Get-Date).ToUniversalTime().ToString('o'); state = $script:state
            job = $script:jobId; runner = $RunnerVersion; cores = ('0x{0:X}' -f $mask)
        })
        return $true
    } catch { Log "heartbeat failed: $($_.Exception.Message)"; return $false }
}

# --- one job ----------------------------------------------------------------------------------------------------------
$src = Join-Path $Root 'src'
$realismOut = Join-Path $env:USERPROFILE 'GeneralsBuild\realism-farm'   # stays between jobs (bake cache)
$tools = Join-Path $env:USERPROFILE 'GeneralsBuild\tools'

function Invoke-Git([string[]]$a) {
    $out = & git -C $src @a 2>&1
    if ($LASTEXITCODE) { throw "git $($a -join ' '): $($out | Out-String)" }
    $out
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
        'script' {
            # any script in the repo (code only ever comes from the GitHub commit above), arguments passed as-is
            $rel = [string]$job.script
            if ($rel -match '\.\.' -or [IO.Path]::IsPathRooted($rel) -or $rel -notmatch '\.ps1$') { throw "script must be a .ps1 path inside the repo: $rel" }
            $a = @('-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', "`"$(Join-Path $src $rel)`"")
            foreach ($x in @($job.args)) { if ($null -ne $x) { $a += "`"$x`"" } }
        }
        default { throw "unknown job type '$($job.type)'" }
    }
    $p = Start-Process -FilePath 'powershell.exe' -ArgumentList $a -WorkingDirectory $src -NoNewWindow -PassThru `
        -RedirectStandardOutput $jobLog -RedirectStandardError "$jobLog.err"
    $handle = $p.Handle   # keeps ExitCode readable
    $last = Get-Date
    while (-not $p.WaitForExit(5000)) {
        Set-TreeIdle $p.Id
        if (-not (Test-Path $runningFile)) {
            Log "job $($job.id): taken back by the requester, stopping"
            Stop-Tree $p.Id
            return @{ status = 'cancelled'; sha = $sha }
        }
        if (((Get-Date) - $last).TotalSeconds -ge 30) { Send-Heartbeat | Out-Null; $last = Get-Date }
    }
    $code = $p.ExitCode

    # 3. the results next to the log (the realism dir minus EA's extracted models and the preview scenes)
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
while ($true) {
    $online = Send-Heartbeat
    $next = $null
    if ($online) {
        $next = Get-ChildItem $dirs.queue -Filter '*.json' -ErrorAction SilentlyContinue | Sort-Object LastWriteTimeUtc | Select-Object -First 1
    }
    if ($next) {
        $runningFile = Join-Path $dirs.running $next.Name
        $claimed = $false
        try { Move-Item $next.FullName $runningFile -ErrorAction Stop; $claimed = $true } catch { }   # someone else took it
        if ($claimed) {
            $job = Get-Content $runningFile -Raw | ConvertFrom-Json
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
    Start-Sleep -Seconds 30
}
