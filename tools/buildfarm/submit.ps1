# Runs a job on a build-farm host (the gaming pc) when one is up, and on this machine when not (see README.md).
#
#   realism bake:  powershell -ExecutionPolicy Bypass -File tools\buildfarm\submit.ps1 -Units abrams,f16 [-Render] [-Size 2048] [-Samples 48]
#   any script:    powershell -ExecutionPolicy Bypass -File tools\buildfarm\submit.ps1 -Script mod\build.ps1 -ScriptArgs a,b -Collect build\x.exe
#
# The farm builds exactly -Ref (default: this checkout's HEAD commit), which must be pushed to GitHub. Results land in
# -Dest (default %USERPROFILE%\GeneralsBuild\farm-results\<id>); never in the default realism output, so a bake that
# runs on this machine is not touched. Falls back to running here when no host's heartbeat is fresh, when no host
# takes it (a busy host is waited for; an idle one gets -ClaimMinutes), or when the host goes away mid-job (it is taken back and stopped there).
# -NoFallback: exit 3 instead. Exit codes: 0 ok, 1 the job failed (no fallback: it would fail here too), 3 no farm.
param(
    [string]$Ref = '',
    [string[]]$Units = @(),
    [int]$Size = 0,
    [int]$Samples = 0,
    [switch]$Render,
    [switch]$CameosOnly,
    [string]$Script = '',
    [string[]]$ScriptArgs = @(),
    [string[]]$Collect = @(),
    [string]$Dest = '',
    [string]$Farm = '',            # default: $env:ZHO_FARM, else W:\ZHO-buildfarm, else \\172.16.1.198\public\ZHO-buildfarm
    [int]$ClaimMinutes = 5,
    [int]$StaleMinutes = 4,
    [int]$LostMinutes = 8,
    [switch]$NoFallback
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$type = if ($Script) { 'script' } else { 'realism' }
$id = '{0:yyyyMMdd-HHmmss}-{1}-{2}' -f (Get-Date), $env:COMPUTERNAME.ToLowerInvariant(), ([guid]::NewGuid().ToString('N').Substring(0, 6))
if (-not $Dest) { $Dest = Join-Path $env:USERPROFILE "GeneralsBuild\farm-results\$id" }
. (Join-Path $PSScriptRoot 'farmlib.ps1')
$head = (Invoke-FarmGit $repo @('rev-parse', 'HEAD') | Select-Object -First 1).Trim()
if (-not $Ref) { $Ref = $head }
if (-not $Farm) { $Farm = Resolve-FarmShare }
$script:FarmShare = $Farm
$script:FarmStaleMinutes = $StaleMinutes

function Invoke-Local([string]$why) {
    if ($NoFallback) { Write-Warning "farm: $why"; exit 3 }
    Write-Warning "farm: $why; running on $env:COMPUTERNAME"
    # exactly the commit asked for: this checkout when it is at that commit, else a temporary worktree of it
    $root = $repo; $wt = $null
    Invoke-FarmGit $repo @('fetch', '--quiet', 'origin') | Out-Null   # git's warnings on stderr are no failure
    # a branch name means GitHub's branch (as on the farm), not a local branch of the same name
    $sha = Invoke-FarmGit $repo @('rev-parse', '--verify', '--quiet', "origin/$Ref^{commit}") | Select-Object -First 1
    if (-not $sha) { $sha = Invoke-FarmGit $repo @('rev-parse', '--verify', '--quiet', "$Ref^{commit}") | Select-Object -First 1 }
    if (-not $sha) { Write-Warning "farm: commit $Ref not found here"; exit 1 }
    $sha = $sha.Trim()
    if ($sha -ne $head) {
        $wt = Join-Path $env:TEMP "zho-farm-$id"
        Invoke-FarmGit $repo @('worktree', 'add', '--quiet', '--detach', $wt, $sha) | Out-Null
        if ($LASTEXITCODE) { Write-Warning "farm: could not check out $sha"; exit 1 }
        $root = $wt
        "building $($sha.Substring(0, 8)) in $wt (this checkout is at $($head.Substring(0, 8)))"
    }
    New-Item -ItemType Directory -Force $Dest | Out-Null
    try {
    if ($type -eq 'realism') {
        $p = @{ Out = $Dest }
        if ($Units) { $p.Units = $Units }; if ($Size) { $p.Size = $Size }; if ($Samples) { $p.Samples = $Samples }
        if ($Render) { $p.Render = $true }; if ($CameosOnly) { $p.CameosOnly = $true }
        $p.Local = $true
        & (Join-Path $root 'tools\realism\build.ps1') @p
    } else {
        # as the farm runs it: arguments as on a command line (-Name value)
        & powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File (Join-Path $root $Script) @ScriptArgs
        if ($LASTEXITCODE) { throw "$Script failed (exit $LASTEXITCODE)" }
        foreach ($c in $Collect) { $path = if ([IO.Path]::IsPathRooted($c)) { $c } else { Join-Path $root $c }; if (Test-Path $path) { Copy-Item -Recurse -Force $path $Dest } }
    }
    } catch { Write-Warning "$_"; exit 1 }
    finally { if ($wt) { Invoke-FarmGit $repo @('worktree', 'remove', '--force', $wt) | Out-Null } }
    "done here: $Dest"
    exit 0
}


# 1. is a host up?
if (-not $Farm -or -not (Test-Path $Farm)) { Invoke-Local "the farm share is not reachable ($(if ($Farm) { $Farm } else { 'W:\ZHO-buildfarm' }))" }
$h0 = Get-FarmHost
if (-not $h0) { Invoke-Local 'no build-farm host is on' }
# mid-job the host counts as gone only when its heartbeat stops changing for -LostMinutes (this machine's clock)
$watch = [pscustomobject]@{ Host = $h0.host; HostSeen = "$($h0.seq)|$($h0.utc)"; HostChanged = Get-Date }
$script:FarmLostMinutes = $LostMinutes

# 2. the job
$job = [ordered]@{ id = $id; type = $type; ref = $Ref; from = $env:COMPUTERNAME; utc = (Get-Date).ToUniversalTime().ToString('o') }
if ($type -eq 'realism') {
    if ($Units) { $job.units = @($Units | ForEach-Object { $_ -split ',' } | Where-Object { $_ }) }
    if ($Size) { $job.size = $Size }; if ($Samples) { $job.samples = $Samples }
    if ($Render) { $job.render = $true }; if ($CameosOnly) { $job.cameosOnly = $true }
} else { $job.script = $Script; $job.args = @($ScriptArgs); $job.collect = @($Collect) }
$q = Join-Path $Farm "queue\$id.json"
Write-FarmJson $q $job
$running = Join-Path $Farm "running\$id.json"
$resDir = Join-Path $Farm "results\$id"
$result = Join-Path $resDir 'result.json'
"farm: queued $id ($type at $Ref)"

# 3. taken? While the host is busy (with earlier jobs) this waits for it; given back only when the host is gone, or
# idle for -ClaimMinutes without taking it
$idleSince = $null
while (Test-Path $q) {
    Start-Sleep 10
    if (-not (Test-Path $q)) { break }
    $why = $null
    if (-not (Test-FarmHostAlive $watch)) { $why = "$($watch.Host) went away before taking the job" }
    else {
        $h = Read-FarmJson (Join-Path $Farm "hosts\$($watch.Host).json")
        if ($h -and $h.state -eq 'idle') { if (-not $idleSince) { $idleSince = Get-Date } } else { $idleSince = $null }
        if ($idleSince -and ((Get-Date) - $idleSince).TotalMinutes -ge $ClaimMinutes) { $why = "$($watch.Host) stayed idle for $ClaimMinutes minutes without taking the job" }
    }
    if ($why) {
        $back = $true
        try { Remove-Item $q -ErrorAction Stop } catch { $back = $false }   # taken just now
        if ($back) { Invoke-Local $why }
    }
}

# 4. wait; take it back when the host goes away
$h = $null
while (-not (Test-Path $result)) {
    Start-Sleep 20
    if (Test-Path $result) { break }
    if (-not (Test-FarmHostAlive $watch)) {
        Remove-Item -Force $running -ErrorAction SilentlyContinue   # the host stops the job when it comes back
        Invoke-Local 'the build-farm host went away during the job'
    }
}

# 5. the results
$r = Read-FarmJson $result
New-Item -ItemType Directory -Force $Dest | Out-Null
& robocopy.exe $resDir $Dest /E /NFL /NDL /NJH /NJS /NP /R:2 /W:5 | Out-Null
"farm: $($r.status) on $($r.host) in $($r.minutes) min (commit $($r.sha)); results in $Dest"
if ($r.status -ne 'ok') {
    if (Test-Path (Join-Path $Dest 'job.log')) { Get-Content (Join-Path $Dest 'job.log') -Tail 30 }
    if ($r.error) { Write-Warning $r.error }
    exit 1
}
Remove-Item -Recurse -Force $resDir -ErrorAction SilentlyContinue   # the share only holds what is not collected yet
exit 0
