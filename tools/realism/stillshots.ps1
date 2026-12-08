# In-game shots of a replaced model standing still, from several sides: an all-AI skirmish in the background
# (-background: no focus, mouse, keyboard or sound taken from the user), once with the realism content pak and
# once without. One second in, the stress test puts units in front of each command centre (with -Stress 1 one
# Crusader each); the game is paused a few frames later, before they have moved, and the camera is set by the
# engine's -background test hook (WM_APP + 0x5A1: pause, yaw, pitch, zoom, centre on a Crusader). Posted mouse
# drags can't turn the camera: the engine drops mouse moves while its window is not the active one.
#
#   tools\realism\stillshots.ps1 -Pak <zh-content-realism.pak> -Out <dir> [-Exe <generals.exe>]
#       [-Views 'front:0,front34:35,side:90,rear34:145,rear:180'] [-Zooms 'rts:100,close:13:28'] [-Res 1600x900]
#       [-Tank 0] [-PauseFrame 34] [-YawOffset 90] [-Stress 1] [-Unit AmericaTankCrusader] [-Label abrams]
#       [-StressUnits AmericaJetAurora]
#
# -StressUnits: the stress test spawns these templates (comma list) for every side instead of its tank/infantry lists,
# so units no AI owns at the start (an Aurora) stand in the scene; a jet spawned this way still sits on the ground
# at the pause frame, before its take-off. Needs an exe with that engine switch (GameLogicDispatch.cpp, ZHO_STRESS_UNITS).
# Views: name:degrees around the tank, 0 = looking at its front. Zooms: name:zoom[:pitch] (zoom in 1/100, 100 = the normal
# RTS distance; pitch in degrees, 0 = level with the ground). Shots: <Out>\<abrams|original>_<zoom>_<view>.png. Needs a game exe with the 0x5A1 hook.
param(
    [Parameter(Mandatory)][string]$Pak,
    [Parameter(Mandatory)][string]$Out,
    [string]$Exe = (Join-Path $env:USERPROFILE 'GeneralsBuild\dist\generals.exe'),
    [string]$Views = 'front:0,front34:35,side:90,rear34:145,rear:180',
    [string]$Zooms = 'rts:100,close:13:28',
    [string]$Res = '1600x900',
    [string]$Map = 'dust devil',
    [int]$Seed = 7,
    [int]$Stress = 1,
    [int]$Tank = 0,
    [int]$PauseFrame = 34,
    [int]$YawOffset = 90,           # camera yaw (degrees) that looks at the front of a unit with facing 0
    [string]$Unit = 'AmericaTankCrusader',   # the template the camera centres on (engine: ZHO_SCENE_UNIT)
    [string]$Label = 'abrams',      # shot names: <Label>_<zoom>_<view>.png with the pak, original_... without
    [string]$StressUnits = '',      # templates the stress test spawns instead of its own lists (engine: ZHO_STRESS_UNITS)
    [string]$RealUnits = '1',       # ZHO_REALISM for the run with the pak (0: check that the switch keeps it out)
    [switch]$Only                   # with the pak only (to try views)
)
$ErrorActionPreference = 'Stop'
$zh = Join-Path $PSScriptRoot '..\..\mod\test\zh.ps1'
if ($Exe -like 'W:*') { throw 'never test from W:\ (copy the exe to a local folder)' }
Add-Type @'
using System; using System.Runtime.InteropServices;
public static class RsWin {
    delegate bool EnumProc(IntPtr h, IntPtr l);
    [DllImport("user32")] static extern bool EnumWindows(EnumProc cb, IntPtr l);
    [DllImport("user32")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
    [DllImport("user32")] static extern IntPtr SendMessageTimeout(IntPtr h, uint m, IntPtr w, IntPtr l, uint flags, uint ms, out IntPtr result);
    public static IntPtr Find(int pid) {
        IntPtr found = IntPtr.Zero;
        EnumWindows((h, l) => { uint p; GetWindowThreadProcessId(h, out p); if (p == pid && IsWindowVisible(h)) { found = h; return false; } return true; }, IntPtr.Zero);
        return found;
    }
    public static long Send(IntPtr h, uint m, int w, int l) {
        IntPtr r; if (SendMessageTimeout(h, m, (IntPtr)w, (IntPtr)l, 2, 5000, out r) == IntPtr.Zero) return -1; return (long)r;
    }
}
'@
$w, $h = $Res.Split('x') | ForEach-Object { [int]$_ }
$viewList = @($Views.Split(',') | ForEach-Object { $n, $d = $_.Split(':'); [pscustomobject]@{ Name = $n; Deg = [int]$d } })
$zoomList = @($Zooms.Split(',') | ForEach-Object { $p = $_.Split(':'); [pscustomobject]@{ Name = $p[0]; Zoom = [int]$p[1]; Pitch = $(if ($p.Count -gt 2) { [int]$p[2] } else { $null }) } })
$WM_SCENE = [uint32](0x8000 + 0x5A1)
$WM_SHOT = [uint32](0x8000 + 0x5A0)

function Invoke-Run([string]$label, [string]$contentDir) {
    $saves = Join-Path $Out "saves-$label"
    New-Item -ItemType Directory -Force $saves, $contentDir | Out-Null
    Remove-Item (Join-Path $saves 'content\*') -ErrorAction SilentlyContinue   # only what $contentDir holds
    Remove-Item (Join-Path $saves 'Logs\game.log') -ErrorAction SilentlyContinue
    $env:ZHO_CONTENT_DIR = $contentDir
    $env:ZHO_SCENE_UNIT = $Unit
    $env:ZHO_STRESS_UNITS = $StressUnits
    $env:ZHO_REALISM = $RealUnits   # the realism pak is only mounted with Real-units on (test runs skip the pre-launcher)
    $o = & $zh start -Exe $Exe -Saves $saves -GameArgs ("-xres $w -yres $h -autoSkirmish `"$Map`" -autoSkirmishAI 2 " +
        "-autoSkirmishMinutes 10 -autoSkirmishSeed $Seed -autoSkirmishStress $Stress")
    $launcher = [int]([regex]::Match(($o -join ' '), 'pid (\d+)').Groups[1].Value)
    try {
        $t0 = Get-Date
        $game = $null
        while (-not $game -and ((Get-Date) - $t0).TotalSeconds -lt 60) {
            Start-Sleep -Milliseconds 300
            $game = Get-CimInstance Win32_Process -Filter "ParentProcessId=$launcher" | Where-Object Name -eq 'generalszh.exe' | Select-Object -First 1
        }
        if (-not $game) { throw "${label}: the game did not start" }
        $hwnd = [IntPtr]::Zero
        while ($hwnd -eq [IntPtr]::Zero -and ((Get-Date) - $t0).TotalSeconds -lt 60) { Start-Sleep -Milliseconds 300; $hwnd = [RsWin]::Find([int]$game.ProcessId) }
        # pause a few frames after the stress spawn (frame 30): the hook answers 0 until the game is running
        while (((Get-Date) - $t0).TotalSeconds -lt 180) {
            if ([RsWin]::Send($hwnd, $WM_SCENE, 1, $PauseFrame) -eq 1) { break }
            Start-Sleep -Milliseconds 50
        }
        Start-Sleep 4
        $facing = [RsWin]::Send($hwnd, $WM_SCENE, 5, $Tank)
        if ($facing -lt 50000) { throw "${label}: no $Unit found (the hook answered $facing)" }
        $facing = ($facing - 100000) / 10.0
        "${label}: $Unit $Tank faces $facing degrees"
        $shotDir = Join-Path $saves 'Screenshots'
        $shots = @()
        foreach ($z in $zoomList) {
            foreach ($v in $viewList) {
                [RsWin]::Send($hwnd, $WM_SCENE, 5, $Tank) | Out-Null
                [RsWin]::Send($hwnd, $WM_SCENE, 2, [int][Math]::Round($facing + $YawOffset + $v.Deg)) | Out-Null
                [RsWin]::Send($hwnd, $WM_SCENE, 4, $z.Zoom) | Out-Null
                if ($null -ne $z.Pitch) { [RsWin]::Send($hwnd, $WM_SCENE, 3, $z.Pitch) | Out-Null }
                Start-Sleep -Milliseconds 1500      # let the camera settle and the terrain stream in
                $before = @(Get-ChildItem $shotDir -Filter 'sshot_*.png' -ErrorAction SilentlyContinue | ForEach-Object FullName)
                [RsWin]::Send($hwnd, $WM_SHOT, 0, 0) | Out-Null
                Start-Sleep -Milliseconds 800
                $new = @(Get-ChildItem $shotDir -Filter 'sshot_*.png' | Where-Object { $before -notcontains $_.FullName })
                if (-not $new) { Write-Warning "${label}: no screenshot for $($z.Name) $($v.Name)"; continue }
                $f = Join-Path $Out ("{0}_{1}_{2}.png" -f $label, $z.Name, $v.Name)
                Move-Item $new[0].FullName $f -Force
                $shots += $f
            }
        }
        $shots
    } finally {
        & $zh stop -Exe $Exe -Saves $saves -Run $launcher | Out-Null
    }
}

New-Item -ItemType Directory -Force $Out | Out-Null
$modDir = Join-Path $Out 'content-mod'
New-Item -ItemType Directory -Force $modDir | Out-Null
Copy-Item $Pak (Join-Path $modDir 'zh-content-realism.pak') -Force
Invoke-Run $Label $modDir
if (-not $Only) { Invoke-Run 'original' (Join-Path $Out 'content-none') }
