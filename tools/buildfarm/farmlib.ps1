# Build-farm helpers for tools\realism\build.ps1 (dot-sourced): share the units to bake with a build-farm host (the
# gaming pc), so both machines bake at the same time and finish together. See README.md.
#
# Work stealing: every unit to bake becomes a 'bake' job in the farm queue, in table order. The host takes them from
# the front (oldest name first), this machine from the back, each claiming a job by taking its file out of the queue.
# Whatever machine is faster simply bakes more units; they meet in the middle. A unit the host took comes back as
# units\<unit> (bake outputs and manifest) and is checked here like a local bake. When the host goes away, its unit
# is taken back and baked here.

# the queue share: $env:ZHO_FARM when set, else the W: drive (as Peter's machines map \\172.16.1.198\public, with
# the credentials saved for that name), else the NAS by address
function Resolve-FarmShare {
    for ($try = 0; $try -lt 2; $try++) {
        foreach ($d in @($env:ZHO_FARM, 'W:\ZHO-buildfarm', '\\172.16.1.198\public\ZHO-buildfarm') | Where-Object { $_ }) {
            try { if (Test-Path (Join-Path $d 'hosts')) { return $d } } catch { }
        }
        # a mapped drive that Windows shows as Disconnected is only reconnected by Explorer: connect the share
        # once with the saved credentials, then look again (<nul: a password prompt fails at once, nothing waits)
        if ($try -eq 0) { & cmd.exe /c 'net use \\172.16.1.198\public <nul >nul 2>&1' }
    }
    $null
}
$script:FarmShare = Resolve-FarmShare
$script:FarmStaleMinutes = 4

function Get-FarmHost {
    $hosts = Join-Path $script:FarmShare 'hosts'
    if (-not (Test-Path $hosts)) { return $null }
    foreach ($f in Get-ChildItem $hosts -Filter '*.json' -ErrorAction SilentlyContinue) {
        try {
            $h = Get-Content $f.FullName -Raw | ConvertFrom-Json
            $age = ((Get-Date).ToUniversalTime() - ([datetime]$h.utc).ToUniversalTime()).TotalMinutes
            if ($age -lt $script:FarmStaleMinutes -and $h.host -ne $env:COMPUTERNAME) { return $h }
        } catch { }
    }
    $null
}

# the commit the host would build: only when tools\realism has no local changes and HEAD is on GitHub
function Get-FarmCommit([string]$repo) {
    $dirty = & git -C $repo status --porcelain -- tools/realism 2>$null
    if ($LASTEXITCODE) { return @{ why = 'not a git checkout' } }
    if ($dirty) { return @{ why = 'tools\realism has changes that are not committed' } }
    $sha = (& git -C $repo rev-parse HEAD).Trim()
    & git -C $repo fetch --quiet origin 2>$null
    $on = & git -C $repo branch -r --contains $sha 2>$null
    if (-not $on) { return @{ why = "commit $($sha.Substring(0, 8)) is not pushed" } }
    @{ sha = $sha }
}

# queues one 'bake' job per unit; $null (and why) when the farm is not used
function New-FarmBatch([string]$repo, [string[]]$units, [int]$size, [int]$samples) {
    if (-not $script:FarmShare) { 'farm: the farm share (W:\ZHO-buildfarm) is not reachable, baking here only'; return }
    $h = Get-FarmHost
    if (-not $h) { "farm: no build-farm host is on, baking here only"; return }
    $c = Get-FarmCommit $repo
    if (-not $c.sha) { "farm: $($c.why): baking here only (push it to share the bake with $($h.host))"; return }
    $batch = '{0:yyyyMMdd-HHmmss}-{1}' -f (Get-Date), $env:COMPUTERNAME.ToLowerInvariant()
    $jobs = [ordered]@{}
    $i = 0
    foreach ($u in $units) {
        $id = '{0}-{1:D3}-{2}' -f $batch, $i++, $u
        $job = [ordered]@{ id = $id; type = 'bake'; ref = $c.sha; unit = $u; size = $size; samples = $samples
                           from = $env:COMPUTERNAME; utc = (Get-Date).ToUniversalTime().ToString('o') }
        $q = Join-Path $script:FarmShare "queue\$id.json"
        $job | ConvertTo-Json | Set-Content -Path "$q.tmp" -Encoding utf8
        Move-Item -Force "$q.tmp" $q
        $jobs[$u] = $id
    }
    "farm: sharing $($units.Count) bakes with $($h.host) (commit $($c.sha.Substring(0, 8)))"
    [pscustomobject]@{ Host = $h.host; Jobs = $jobs; Taken = @{} }
}

# $true: this machine bakes $u (it took the job out of the queue, or there is no job); $false: the host has it
function Request-FarmUnit($b, [string]$u) {
    $id = $b.Jobs[$u]
    if (-not $id) { return $true }
    try { Remove-Item (Join-Path $script:FarmShare "queue\$id.json") -ErrorAction Stop; $b.Jobs.Remove($u); return $true } catch { }
    $b.Taken[$u] = Get-Date
    $false
}

# a unit the host has: 'wait', 'ok' (its units\<unit> copied to $dest), 'lost' (the host went away: bake it here)
# or throws when the bake failed there
function Receive-FarmUnit($b, [string]$u, [string]$dest, [string]$log) {
    $id = $b.Jobs[$u]
    $res = Join-Path $script:FarmShare "results\$id"
    $rj = Join-Path $res 'result.json'
    if (Test-Path $rj) {
        $r = Get-Content $rj -Raw | ConvertFrom-Json
        foreach ($f in 'job.log', 'job.log.err') { if (Test-Path (Join-Path $res $f)) { Copy-Item (Join-Path $res $f) "$log$($f.Substring(7))" -Force } }
        if ($r.status -ne 'ok') {
            Get-Content (Join-Path $res 'job.log') -Tail 30 -ErrorAction SilentlyContinue
            throw "${u}: bake failed on $($r.host) ($($r.status)$(if ($r.error) { ": $($r.error)" }))"
        }
        & robocopy.exe (Join-Path $res "units\$u") $dest /MIR /NFL /NDL /NJH /NJS /NP /R:2 /W:5 | Out-Null
        if ($LASTEXITCODE -ge 8) { throw "${u}: copying the bake from the farm failed" }
        Remove-Item -Recurse -Force $res -ErrorAction SilentlyContinue
        $b.Jobs.Remove($u); $b.Taken.Remove($u)
        return @{ state = 'ok'; seconds = [int]($r.minutes * 60); host = $r.host }
    }
    if (-not (Get-FarmHost)) {
        Remove-Item -Force (Join-Path $script:FarmShare "running\$id.json") -ErrorAction SilentlyContinue   # the host stops it when it is back
        $b.Jobs.Remove($u); $b.Taken.Remove($u)
        return @{ state = 'lost' }
    }
    @{ state = 'wait' }
}

# the end (or an error): jobs nobody took yet leave the queue, jobs the host is on are taken back
function Stop-FarmBatch($b) {
    if (-not $b) { return }
    foreach ($id in @($b.Jobs.Values)) {
        Remove-Item -Force (Join-Path $script:FarmShare "queue\$id.json") -ErrorAction SilentlyContinue
        Remove-Item -Force (Join-Path $script:FarmShare "running\$id.json") -ErrorAction SilentlyContinue
    }
    $b.Jobs.Clear()
}
