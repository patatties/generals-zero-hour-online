# Build-farm helpers for tools\realism\build.ps1 and submit.ps1 (dot-sourced): share the units to bake with a
# build-farm host (the gaming pc), so both machines bake at the same time and finish together. See README.md.
#
# Work stealing: every unit to bake becomes a 'bake' job in the farm queue, in table order. The host takes them from
# the front (oldest name first), this machine from the back, each claiming a job by taking its file out of the queue.
# Whatever machine is faster simply bakes more units; they meet in the middle. A unit the host took comes back as
# units\<unit> (bake outputs and manifest) and is checked here like a local bake. When the host goes away, its unit
# is taken back and baked here. batches\<batch>.alive is rewritten every 15 s by a thread of its own while this
# machine bakes (so long checks or copies here never let it lapse): the host drops the jobs of a batch whose mark
# stopped changing for 10 minutes. Both sides judge 'gone' by their own clock only (a mark that stops changing),
# never by comparing the two machines' clocks.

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
$script:FarmStaleMinutes = 4    # to START sharing: a heartbeat at most this old (clocks may differ a little)
$script:FarmLostMinutes = 8     # mid-bake: the host is gone when its heartbeat has not changed for this long

# git without PowerShell 5.1 turning its harmless stderr (warnings) into a terminating error under
# $ErrorActionPreference = 'Stop': the exit code decides. Returns stdout lines; $LASTEXITCODE as git left it.
function Invoke-FarmGit([string]$repo, [string[]]$a) {
    $eap = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    try { $out = & git -C $repo @a 2>$null } finally { $ErrorActionPreference = $eap }
    @($out | Where-Object { $_ -is [string] })
}

# a JSON file another machine rewrites now and then (tmp + rename): read again when it is between versions
function Read-FarmJson([string]$path) {
    for ($i = 0; $i -lt 5; $i++) {
        try { return (Get-Content $path -Raw -ErrorAction Stop | ConvertFrom-Json) } catch { Start-Sleep -Milliseconds 400 }
    }
    $null
}

# writes a JSON file whole: tmp, then rename over the old one (retried: SMB refuses while a reader has it open)
function Write-FarmJson([string]$path, $obj) {
    $tmp = "$path.$PID.tmp"
    [IO.File]::WriteAllText($tmp, (ConvertTo-Json -InputObject $obj -Depth 6), (New-Object Text.UTF8Encoding $false))
    for ($i = 0; ; $i++) {
        try { Move-Item -Force $tmp $path -ErrorAction Stop; return }
        catch {
            if ($i -ge 9) { Remove-Item -Force $tmp -ErrorAction SilentlyContinue; throw }
            Start-Sleep -Milliseconds 300
        }
    }
}

function Get-FarmHost {
    if (-not $script:FarmShare) { return $null }
    $hosts = Join-Path $script:FarmShare 'hosts'
    for ($try = 0; $try -lt 2; $try++) {
        foreach ($f in Get-ChildItem $hosts -Filter '*.json' -ErrorAction SilentlyContinue) {
            $h = Read-FarmJson $f.FullName
            if (-not $h) { continue }
            try { $age = ((Get-Date).ToUniversalTime() - ([datetime]$h.utc).ToUniversalTime()).TotalMinutes } catch { continue }
            if ($age -lt $script:FarmStaleMinutes -and $h.host -ne $env:COMPUTERNAME) { return $h }
        }
        Start-Sleep -Seconds 1   # a heartbeat being rewritten right now (only its .tmp there): look once more
    }
    $null
}

# the commit the host would build: only when tools\realism has no local changes and HEAD is on GitHub
function Get-FarmCommit([string]$repo) {
    $dirty = Invoke-FarmGit $repo @('status', '--porcelain', '--', 'tools/realism')
    if ($LASTEXITCODE) { return @{ why = 'not a git checkout' } }
    if ($dirty) { return @{ why = 'tools\realism has changes that are not committed' } }
    $sha = (Invoke-FarmGit $repo @('rev-parse', 'HEAD') | Select-Object -First 1)
    if (-not $sha) { return @{ why = 'no commit' } }
    $sha = $sha.Trim()
    Invoke-FarmGit $repo @('fetch', '--quiet', 'origin') | Out-Null   # its exit code does not matter: branch -r decides
    $on = Invoke-FarmGit $repo @('branch', '-r', '--contains', $sha)
    if (-not $on) { return @{ why = "commit $($sha.Substring(0, 8)) is not pushed" } }
    @{ sha = $sha }
}

# queues one 'bake' job per unit; returns the batch, or a string saying why the farm is not used
function New-FarmBatch([string]$repo, [string[]]$units, [int]$size, [int]$samples) {
    if (-not $script:FarmShare) { return 'farm: the farm share (W:\ZHO-buildfarm) is not reachable, baking here only' }
    $h = Get-FarmHost
    if (-not $h) { return 'farm: no build-farm host is on, baking here only' }
    $c = Get-FarmCommit $repo
    if (-not $c.sha) { return "farm: $($c.why): baking here only (push it to share the bake with $($h.host))" }
    $batch = '{0:yyyyMMdd-HHmmss}-{1}' -f (Get-Date), $env:COMPUTERNAME.ToLowerInvariant()
    $b = [pscustomobject]@{ Host = $h.host; Batch = $batch; Jobs = [ordered]@{}; Taken = @{}; Alive = [datetime]::MinValue
                           HostSeen = "$($h.seq)|$($h.utc)"; HostChanged = Get-Date; Keep = $null }
    New-Item -ItemType Directory -Force (Join-Path $script:FarmShare 'batches') | Out-Null
    Start-FarmKeepAlive $b
    $i = 0
    foreach ($u in $units) {
        $id = '{0}-{1:D3}-{2}' -f $batch, $i++, $u
        Write-FarmJson (Join-Path $script:FarmShare "queue\$id.json") ([ordered]@{ id = $id; type = 'bake'; batch = $batch
            ref = $c.sha; unit = $u; size = $size; samples = $samples; from = $env:COMPUTERNAME
            utc = (Get-Date).ToUniversalTime().ToString('o') })
        $b.Jobs[$u] = $id
    }
    Write-Host "farm: sharing $($units.Count) bakes with $($h.host) (commit $($c.sha.Substring(0, 8)))"
    $b
}

# this machine is still there: a thread of its own rewrites batches\<batch>.alive every 15 s (seq counts up), until
# Stop-FarmBatch. Above-normal thread priority: Blender here at below normal never holds it up.
function Start-FarmKeepAlive($b) {
    $sync = [hashtable]::Synchronized(@{ stop = $false })
    $ps = [powershell]::Create()
    [void]$ps.AddScript({
        param($sync, $path, $batch, $from)
        [Threading.Thread]::CurrentThread.Priority = 'AboveNormal'
        $seq = 0
        while (-not $sync.stop) {
            try {
                $seq++
                $json = ConvertTo-Json -InputObject ([ordered]@{ batch = $batch; from = $from; seq = $seq; utc = (Get-Date).ToUniversalTime().ToString('o') })
                [IO.File]::WriteAllText("$path.tmp", $json, (New-Object Text.UTF8Encoding $false))
                for ($i = 0; ; $i++) { try { [IO.File]::Copy("$path.tmp", $path, $true); break } catch { if ($i -ge 9) { throw }; Start-Sleep -Milliseconds 300 } }
                [IO.File]::Delete("$path.tmp")
            } catch { }
            for ($w = 0; $w -lt 15 -and -not $sync.stop; $w++) { Start-Sleep -Seconds 1 }
        }
    }).AddArgument($sync).AddArgument((Join-Path $script:FarmShare "batches\$($b.Batch).alive")).AddArgument($b.Batch).AddArgument($env:COMPUTERNAME)
    $b.Keep = @{ Sync = $sync; Ps = $ps; Handle = $ps.BeginInvoke() }
}
function Update-FarmBatch($b) { }   # (the keep-alive thread does it; kept for callers)

# mid-bake: is the host still there? Its heartbeat must keep CHANGING (seq/utc); judged by this machine's clock
function Test-FarmHostAlive($b) {
    $f = Join-Path $script:FarmShare "hosts\$($b.Host).json"
    $h = Read-FarmJson $f
    if ($h) {
        $v = "$($h.seq)|$($h.utc)"
        if ($v -ne $b.HostSeen) { $b.HostSeen = $v; $b.HostChanged = Get-Date }
    }
    ((Get-Date) - $b.HostChanged).TotalMinutes -lt $script:FarmLostMinutes
}

# $true: this machine bakes $u (it took the job out of the queue, or there is no job); $false: the host has it
function Request-FarmUnit($b, [string]$u) {
    $id = $b.Jobs[$u]
    if (-not $id) { return $true }
    $q = Join-Path $script:FarmShare "queue\$id.json"
    for ($i = 0; $i -lt 3; $i++) {
        try { Remove-Item $q -ErrorAction Stop; $b.Jobs.Remove($u); return $true } catch { }
        if (-not (Test-Path $q)) { break }
        Start-Sleep -Milliseconds 300   # the host may be reading it right now
    }
    # not in the queue any more: the host has it only when it is running there or done; otherwise (the job was
    # dropped, or a delete failed) it is baked here
    if (-not (Test-Path (Join-Path $script:FarmShare "running\$id.json")) -and -not (Test-Path (Join-Path $script:FarmShare "results\$id"))) {
        Remove-Item $q -ErrorAction SilentlyContinue
        $b.Jobs.Remove($u); return $true
    }
    $b.Taken[$u] = Get-Date
    $false
}

# a unit the host has: 'wait', 'ok' (its units\<unit> copied to $dest), 'lost' (the host went away: bake it here)
# or throws when the bake failed there
function Receive-FarmUnit($b, [string]$u, [string]$dest, [string]$log) {
    Update-FarmBatch $b
    $id = $b.Jobs[$u]
    $res = Join-Path $script:FarmShare "results\$id"
    $rj = Join-Path $res 'result.json'
    if (Test-Path $rj) {
        $r = Read-FarmJson $rj
        if (-not $r) { return @{ state = 'wait' } }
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
    # dropped there (neither running nor done, nor back in its queue): bake it here, no need to wait
    if (-not (Test-Path (Join-Path $script:FarmShare "running\$id.json")) -and -not (Test-Path (Join-Path $script:FarmShare "queue\$id.json")) -and -not (Test-Path $rj)) {
        Start-Sleep -Seconds 2
        if (-not (Test-Path $rj) -and -not (Test-Path (Join-Path $script:FarmShare "running\$id.json"))) {
            Write-Warning "farm: $($b.Host) dropped $u"
            $b.Jobs.Remove($u); $b.Taken.Remove($u)
            return @{ state = 'lost' }
        }
    }
    if (-not (Test-FarmHostAlive $b)) {
        Write-Warning "farm: $($b.Host)'s heartbeat has not changed for $($script:FarmLostMinutes) minutes (last: $($b.HostSeen))"
        Remove-Item -Force (Join-Path $script:FarmShare "running\$id.json") -ErrorAction SilentlyContinue   # the host stops it when it is back
        $b.Jobs.Remove($u); $b.Taken.Remove($u)
        return @{ state = 'lost' }
    }
    @{ state = 'wait' }
}

# the end (or an error): jobs nobody took yet leave the queue, jobs the host is on are taken back
function Stop-FarmBatch($b) {
    if (-not $b -or $b -is [string]) { return }
    foreach ($id in @($b.Jobs.Values)) {
        Remove-Item -Force (Join-Path $script:FarmShare "queue\$id.json") -ErrorAction SilentlyContinue
        Remove-Item -Force (Join-Path $script:FarmShare "running\$id.json") -ErrorAction SilentlyContinue
        Remove-Item -Recurse -Force (Join-Path $script:FarmShare "results\$id") -ErrorAction SilentlyContinue
    }
    $b.Jobs.Clear()
    if ($b.Keep) { $b.Keep.Sync.stop = $true; try { [void]$b.Keep.Ps.EndInvoke($b.Keep.Handle) } catch { }; $b.Keep.Ps.Dispose(); $b.Keep = $null }
    Remove-Item -Force (Join-Path $script:FarmShare "batches\$($b.Batch).alive") -ErrorAction SilentlyContinue
}
