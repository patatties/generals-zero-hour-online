# Makes this machine a build-farm host (see README.md): copies runner.ps1 to %USERPROFILE%\GeneralsBuild\farm and
# registers the Task Scheduler task "ZHO build-farm runner" that starts it hidden at logon (and now), restarts it
# when it fails, at the lowest task priority. Run it again after runner.ps1 changes. -Uninstall removes the task.
#
#   powershell -ExecutionPolicy Bypass -File tools\buildfarm\install.ps1 [-Farm <share>] [-Uninstall]
param(
    [string]$Farm = '\\172.16.1.198\public\ZHO-buildfarm',
    [switch]$Uninstall
)
$ErrorActionPreference = 'Stop'
$name = 'ZHO build-farm runner'
$root = Join-Path $env:USERPROFILE 'GeneralsBuild\farm'

if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
    Stop-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName $name -Confirm:$false
}
# the runner's own process (a restart picks up the new script)
Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" | Where-Object { $_.CommandLine -like '*GeneralsBuild\farm\runner.ps1*' } |
    ForEach-Object { & taskkill.exe /T /F /PID $_.ProcessId 2>&1 | Out-Null }
if ($Uninstall) { "removed $name"; return }

New-Item -ItemType Directory -Force $root | Out-Null
$runner = Join-Path $root 'runner.ps1'
Copy-Item -Force (Join-Path $PSScriptRoot 'runner.ps1') $runner

# conhost --headless: a console with no window at all (powershell -WindowStyle Hidden still flashes one)
$action = New-ScheduledTaskAction -Execute "$env:WINDIR\System32\conhost.exe" `
    -Argument "--headless powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$runner`" -Farm `"$Farm`""
$trigger = @(
    New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
    # and every 15 minutes: starts it again if it ever stopped (IgnoreNew: never a second one)
    New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 15)
)
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) `
    -MultipleInstances IgnoreNew -Priority 10
# interactive token (Limited): the runner needs the user's network credentials for the share
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Principal $principal `
    -Description 'Runs Generals Zero Hour mod build jobs from the shared queue, hidden, idle priority, efficiency cores (tools\buildfarm).' | Out-Null
Start-ScheduledTask -TaskName $name
"registered and started '$name' ($runner, farm $Farm)"
