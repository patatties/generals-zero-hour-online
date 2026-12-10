# Runs a job on a build-farm host (the gaming pc) when one is up, and on this machine when not (see README.md).
#
#   realism bake:  powershell -ExecutionPolicy Bypass -File tools\buildfarm\submit.ps1 -Units abrams,f16 [-Render] [-Size 2048] [-Samples 48]
#   any script:    powershell -ExecutionPolicy Bypass -File tools\buildfarm\submit.ps1 -Script mod\build.ps1 -ScriptArgs a,b -Collect build\x.exe
#
# The farm builds exactly -Ref (default: this checkout's HEAD commit), which must be pushed to GitHub. Results land in
# -Dest (default %USERPROFILE%\GeneralsBuild\farm-results\<id>); never in the default realism output, so a bake that
# runs on this machine is not touched. Falls back to running here when no host's heartbeat is fresh, when no host
# takes the job within -ClaimMinutes, or when the host goes away mid-job (it is taken back and stopped there).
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
    [switch]$NoFallback
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$type = if ($Script) { 'script' } else { 'realism' }
$id = '{0:yyyyMMdd-HHmmss}-{1}-{2}' -f (Get-Date), $env:COMPUTERNAME.ToLowerInvariant(), ([guid]::NewGuid().ToString('N').Substring(0, 6))
if (-not $Dest) { $Dest = Join-Path $env:USERPROFILE "GeneralsBuild\farm-results\$id" }
$head = (& git -C $repo rev-parse HEAD).Trim()
if (-not $Ref) { $Ref = $head }
. (Join-Path $PSScriptRoot 'farmlib.ps1')
if (-not $Farm) { $Farm = Resolve-FarmShare }

function Invoke-Local([string]$why) {
    if ($NoFallback) { Write-Warning "farm: $why"; exit 3 }
    Write-Warning "farm: $why; running on $env:COMPUTERNAME"
    # exactly the commit asked for: this checkout when it is at that commit, else a temporary worktree of it
    $root = $repo; $wt = $null
    & git -C $repo fetch --quiet origin 2>$null
    # a branch name means GitHub's branch (as on the farm), not a local branch of the same name
    $sha = & git -C $repo rev-parse --verify --quiet "origin/$Ref^{commit}" 2>$null
    if (-not $sha) { $sha = & git -C $repo rev-parse --verify --quiet "$Ref^{commit}" 2>$null }
    if (-not $sha) { Write-Warning "farm: commit $Ref not found here"; exit 1 }
    $sha = $sha.Trim()
    if ($sha -ne $head) {
        $wt = Join-Path $env:TEMP "zho-farm-$id"
        & git -C $repo worktree add --quiet --detach $wt $sha 2>&1 | Out-Null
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
    finally { if ($wt) { & git -C $repo worktree remove --force $wt 2>&1 | Out-Null } }
    "done here: $Dest"
    exit 0
}

function Get-FreshHost {
    $hosts = Join-Path $Farm 'hosts'
    if (-not (Test-Path $hosts)) { return $null }
    foreach ($f in Get-ChildItem $hosts -Filter '*.json' -ErrorAction SilentlyContinue) {
        try {
            $h = Get-Content $f.FullName -Raw | ConvertFrom-Json
            $age = ((Get-Date).ToUniversalTime() - [datetime]::Parse($h.utc).ToUniversalTime()).TotalMinutes
            if ($age -lt $StaleMinutes -and $h.host -ne $env:COMPUTERNAME) { return $h }
        } catch { }
    }
    $null
}

# 1. is a host up?
if (-not $Farm -or -not (Test-Path $Farm)) { Invoke-Local "the farm share is not reachable ($(if ($Farm) { $Farm } else { 'W:\ZHO-buildfarm' }))" }
if (-not (Get-FreshHost)) { Invoke-Local 'no build-farm host is on' }

# 2. the job
$job = [ordered]@{ id = $id; type = $type; ref = $Ref; from = $env:COMPUTERNAME; utc = (Get-Date).ToUniversalTime().ToString('o') }
if ($type -eq 'realism') {
    if ($Units) { $job.units = @($Units | ForEach-Object { $_ -split ',' } | Where-Object { $_ }) }
    if ($Size) { $job.size = $Size }; if ($Samples) { $job.samples = $Samples }
    if ($Render) { $job.render = $true }; if ($CameosOnly) { $job.cameosOnly = $true }
} else { $job.script = $Script; $job.args = @($ScriptArgs); $job.collect = @($Collect) }
$q = Join-Path $Farm "queue\$id.json"
$job | ConvertTo-Json -Depth 5 | Set-Content -Path "$q.tmp" -Encoding utf8
Move-Item -Force "$q.tmp" $q
$running = Join-Path $Farm "running\$id.json"
$resDir = Join-Path $Farm "results\$id"
$result = Join-Path $resDir 'result.json'
"farm: queued $id ($type at $Ref)"

# 3. taken within -ClaimMinutes?
$t0 = Get-Date
while ((Test-Path $q) -and ((Get-Date) - $t0).TotalMinutes -lt $ClaimMinutes) { Start-Sleep 10 }
if (Test-Path $q) {
    $back = $true
    try { Remove-Item $q -ErrorAction Stop } catch { $back = $false }   # taken just now
    if ($back) { Invoke-Local "no host took the job within $ClaimMinutes minutes" }
}

# 4. wait; take it back when the host goes away
$h = $null
while (-not (Test-Path $result)) {
    Start-Sleep 20
    if (Test-Path $result) { break }
    $h = Get-FreshHost
    if (-not $h) {
        Remove-Item -Force $running -ErrorAction SilentlyContinue   # the host stops the job when it comes back
        Invoke-Local 'the build-farm host went away during the job'
    }
}

# 5. the results
$r = Get-Content $result -Raw | ConvertFrom-Json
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
