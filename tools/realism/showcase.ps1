# In-game comparison shots of a replaced model: plays one replay in the background (-background: no focus, mouse,
# keyboard or sound taken from the user), with the realism content pak and without, and takes the same screenshots
# in both at the same replay times: once at the normal RTS camera distance, once zoomed in.
# The camera is zoomed by mouse-wheel notches: window messages posted to the game's own off-screen window only;
# the user's cursor and keyboard are never touched. Posted drags, edge scrolls and radar clicks do NOT move the
# camera, so pick a replay where the units are in the start view (and raise -Res to crop closer).
#
#   tools\realism\showcase.ps1 -Replay <file.rep> -Pak <zh-content-realism.pak> -Out <dir>
#       [-Exe <generals.exe>] [-Times '1.2,1.8,2.4'] [-ZoomSteps 8] [-Res 1280x720]
#
# -Times: seconds (wall clock) after the replay's first logic frame; replays play at about twice game speed.
#
# A replay of an all-AI skirmish with US players works well, recorded with mod\test\zh.ps1 start -GameArgs
#   '-autoSkirmish "dust devil" -autoSkirmishAI 2 -autoSkirmishMinutes 1 -autoSkirmishSeed 7 -autoSkirmishStress 30'
# (seed 7 on Dust Devil: two US armies; one second into the game the stress test puts a block of units, every fifth
# a Crusader, 200 units in front of each command centre).
param(
    [Parameter(Mandatory)][string]$Replay,
    [Parameter(Mandatory)][string]$Pak,
    [Parameter(Mandatory)][string]$Out,
    [string]$Exe = (Join-Path $env:USERPROFILE 'GeneralsBuild\dist\generals.exe'),
    [string]$Times = '1.2,1.8,2.4',
    [int]$ZoomSteps = 8,
    [string]$Res = '1280x720',
    [switch]$Quick                   # one zoomed run with the mod only (to find the times)
)
$ErrorActionPreference = 'Stop'
$zh = Join-Path $PSScriptRoot '..\..\mod\test\zh.ps1'
if ($Exe -like 'W:*') { throw 'never test from W:\ (copy the exe to a local folder)' }
Add-Type @'
using System; using System.Runtime.InteropServices; using System.Text;
public static class RmWin {
    delegate bool EnumProc(IntPtr h, IntPtr l);
    [DllImport("user32")] static extern bool EnumWindows(EnumProc cb, IntPtr l);
    [DllImport("user32")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
    [DllImport("user32")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32")] public static extern bool ClientToScreen(IntPtr h, ref POINT p);
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
    [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X, Y; }
    public static IntPtr Find(int pid) {
        IntPtr found = IntPtr.Zero;
        EnumWindows((h, l) => { uint p; GetWindowThreadProcessId(h, out p); if (p == pid && IsWindowVisible(h)) { found = h; return false; } return true; }, IntPtr.Zero);
        return found;
    }
    public static IntPtr XY(int x, int y) { return (IntPtr)(((y & 0xFFFF) << 16) | (x & 0xFFFF)); }
}
'@
$w, $h = $Res.Split('x') | ForEach-Object { [int]$_ }
$timesList = @($Times.Split(',') | ForEach-Object { [double]$_ })

function Send-Zoom([IntPtr]$hwnd, [int]$steps) {
    # the wheel message carries screen coordinates: the centre of the 3D view (above the control bar)
    $p = New-Object RmWin+POINT
    $p.X = [int]($w / 2); $p.Y = [int]($h * 0.4)
    [RmWin]::PostMessage($hwnd, 0x0200, [IntPtr]::Zero, [RmWin]::XY($p.X, $p.Y)) | Out-Null
    [RmWin]::ClientToScreen($hwnd, [ref]$p) | Out-Null
    for ($i = 0; $i -lt $steps; $i++) {
        [RmWin]::PostMessage($hwnd, 0x020A, [IntPtr](120 -shl 16), [RmWin]::XY($p.X, $p.Y)) | Out-Null   # WM_MOUSEWHEEL
        Start-Sleep -Milliseconds 70
    }
}

function Invoke-Run([string]$label, [string]$contentDir, [int]$zoom) {
    $saves = Join-Path $Out "saves-$label"
    New-Item -ItemType Directory -Force $saves, $contentDir | Out-Null
    Remove-Item (Join-Path $saves 'content\*') -ErrorAction SilentlyContinue   # only what $contentDir holds
    Remove-Item (Join-Path $saves 'Logs\game.log') -ErrorAction SilentlyContinue
    $env:ZHO_CONTENT_DIR = $contentDir
    $env:ZHO_REALISM = '1'      # the realism pak is only mounted with Real-units on (test runs skip the pre-launcher)
    $o = & $zh start -Exe $Exe -Saves $saves -GameArgs "-xres $w -yres $h -replay `"$Replay`""
    $launcher = [int]([regex]::Match(($o -join ' '), 'pid (\d+)').Groups[1].Value)
    $t0 = Get-Date
    $game = $null
    while (-not $game -and ((Get-Date) - $t0).TotalSeconds -lt 60) {
        Start-Sleep -Milliseconds 300
        $game = Get-CimInstance Win32_Process -Filter "ParentProcessId=$launcher" | Where-Object Name -eq 'generalszh.exe' | Select-Object -First 1
    }
    if (-not $game) { throw "${label}: the game did not start" }
    $hwnd = [IntPtr]::Zero
    while ($hwnd -eq [IntPtr]::Zero -and ((Get-Date) - $t0).TotalSeconds -lt 60) { Start-Sleep -Milliseconds 300; $hwnd = [RmWin]::Find([int]$game.ProcessId) }
    $log = Join-Path $saves 'Logs\game.log'
    $tGame = $null
    while (-not $tGame -and ((Get-Date) - $t0).TotalSeconds -lt 120) {
        Start-Sleep -Milliseconds 100
        if ((Test-Path $log) -and (Select-String -Path $log -Pattern 'logic frame 1\b' -Quiet)) { $tGame = Get-Date }
    }
    if (-not $tGame) { throw "${label}: the replay did not start" }
    if ($zoom) { Send-Zoom $hwnd $zoom }
    # screenshots: the game writes its back buffer to Screenshots\sshot_*.png when asked (engine WinMain,
    # WM_APP + 0x5A0, -background only); asked directly here so the times are exact
    $shotDir = Join-Path $saves 'Screenshots'
    $before = @(Get-ChildItem $shotDir -Filter 'sshot_*.png' -ErrorAction SilentlyContinue | ForEach-Object FullName)
    foreach ($t in $timesList) {
        while (((Get-Date) - $tGame).TotalSeconds -lt $t) { Start-Sleep -Milliseconds 10 }
        [RmWin]::PostMessage($hwnd, 0x8000 + 0x5A0, [IntPtr]::Zero, [IntPtr]::Zero) | Out-Null
    }
    Start-Sleep 3
    & $zh stop -Exe $Exe -Saves $saves -Run $launcher | Out-Null
    $new = @(Get-ChildItem $shotDir -Filter 'sshot_*.png' | Where-Object { $before -notcontains $_.FullName } | Sort-Object Name)
    $shots = @()
    for ($i = 0; $i -lt [Math]::Min($new.Count, $timesList.Count); $i++) {
        $f = Join-Path $Out ("{0}{1}_t{2:00.0}.png" -f $label, $(if ($zoom) { '_zoom' } else { '' }), $timesList[$i])
        Move-Item $new[$i].FullName $f -Force
        $shots += $f
    }
    if ($new.Count -ne $timesList.Count) { Write-Warning "${label}: $($new.Count) screenshots for $($timesList.Count) times" }
    $shots
}

New-Item -ItemType Directory -Force $Out | Out-Null
$modDir = Join-Path $Out 'content-mod'
New-Item -ItemType Directory -Force $modDir | Out-Null
Copy-Item $Pak (Join-Path $modDir 'zh-content-realism.pak') -Force
if ($Quick) { Invoke-Run 'abrams' $modDir $ZoomSteps; return }
foreach ($zoom in 0, $ZoomSteps) {
    Invoke-Run 'abrams' $modDir $zoom
    Invoke-Run 'original' (Join-Path $Out 'content-none') $zoom
}
