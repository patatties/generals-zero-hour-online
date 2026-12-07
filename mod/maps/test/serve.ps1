# A tiny HTTP server for the map download tests: serves the files in -Root on 127.0.0.1:-Port (GET only, one
# request at a time) and appends one line per request to -Log. Stops when -StopFile exists. Test use only.
param(
    [Parameter(Mandatory)][string]$Root,
    [Parameter(Mandatory)][int]$Port,
    [Parameter(Mandatory)][string]$Log,
    [Parameter(Mandatory)][string]$StopFile
)
$ErrorActionPreference = 'Stop'
$listener = New-Object System.Net.Sockets.TcpListener([System.Net.IPAddress]::Loopback, $Port)
$listener.Start()
try {
    while (-not (Test-Path $StopFile)) {
        if (-not $listener.Pending()) { Start-Sleep -Milliseconds 50; continue }
        $client = $listener.AcceptTcpClient()
        try {
            $stream = $client.GetStream()
            $reader = New-Object System.IO.StreamReader($stream, [Text.Encoding]::ASCII, $false, 4096, $true)
            $first = $reader.ReadLine()
            while ($true) { $l = $reader.ReadLine(); if ($null -eq $l -or $l -eq '') { break } }
            $path = if ($first -match '^GET (\S+) HTTP') { [Uri]::UnescapeDataString($Matches[1].Split('?')[0].TrimStart('/')) } else { '' }
            $file = if ($path -and $path -notmatch '\.\.') { Join-Path $Root $path } else { $null }
            if ($file -and (Test-Path -LiteralPath $file -PathType Leaf)) {
                $body = [IO.File]::ReadAllBytes($file)
                $head = "HTTP/1.1 200 OK`r`nContent-Type: application/octet-stream`r`nContent-Length: $($body.Length)`r`nConnection: close`r`n`r`n"
                $status = 200
            } else {
                $body = [Text.Encoding]::ASCII.GetBytes('not found')
                $head = "HTTP/1.1 404 Not Found`r`nContent-Length: $($body.Length)`r`nConnection: close`r`n`r`n"
                $status = 404
            }
            $h = [Text.Encoding]::ASCII.GetBytes($head)
            $stream.Write($h, 0, $h.Length)
            $stream.Write($body, 0, $body.Length)
            $stream.Flush()
            Add-Content -Path $Log -Value "$status $path"
        } catch {
            Add-Content -Path $Log -Value "error $($_.Exception.Message)"
        } finally { $client.Close() }
    }
} finally { $listener.Stop() }
