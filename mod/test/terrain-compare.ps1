# Terrain/camera before-after run: an all-AI skirmish in the background (-background: no focus, mouse, keyboard
# or sound taken from the user) with Real-units on, so the HD terrain pak is mounted. A few frames in, the game is
# paused and the camera centred on a unit through the engine's test hook (WM_APP + 0x5A1, see WinMain.cpp): one
# screenshot per -Zooms entry. Then the game runs on with the camera held there and the engine writes its frame
# rate to game.log every 5 s (ZHO_FPS_LOG): -PausedFpsSeconds with the game still paused (drawing only), then
# -FpsSeconds running. Both averages are printed.
#
#   mod\test\terrain-compare.ps1 -Exe <generals.exe> -Label <name> -Out <dir> [-ContentDir <dir with zh-content-*.pak>]
#       [-Zooms 'far:100,close:25'] [-FpsZoom 100] [-FpsSeconds 90] [-Map 'twilight flame'] [-AI 3] [-Stress 25]
#       [-Res 1920x1080] [-Seed 7] [-Unit ChinaInfantryRedguard] [-Yaw 0]
#
# Zooms: name:zoom[:pitch], zoom in 1/100 of the user camera's maximum height (that maximum is GameData
# MaxCameraHeight x ViewMaxCameraHeightScale, so a build with another scale needs other numbers for the same
# camera height). Shots: <Out>\<Label>_<name>.png. Same -Seed, map and AI = the same game, so runs compare.
# Check `tasklist | findstr /i generals` first: other test runs on this machine skew the fps.
param(
    [Parameter(Mandatory)][string]$Exe,
    [Parameter(Mandatory)][string]$Label,
    [Parameter(Mandatory)][string]$Out,
    [string]$ContentDir = '',
    [string]$Zooms = 'far:100,close:25',
    [int]$FpsZoom = 100,
    [int]$FpsSeconds = 90,
    [string]$Map = 'twilight flame',
    [int]$AI = 3,
    [int]$Stress = 25,
    [string]$Res = '1920x1080',
    [int]$Seed = 7,
    [string]$Unit = 'ChinaInfantryRedguard',
    [int]$UnitIndex = 0,
    [int]$Yaw = 0,
    [int]$PauseFrame = 60,
    [int]$PausedFpsSeconds = 30,
    # extra Options.ini lines, ';'-separated (e.g. 'AntiAliasing = 8;AnisotropyLevel = 16' to match a player's setup)
    [string]$ExtraOptions = '',
    # the stress test spawns these for every side (engine: ZHO_STRESS_UNITS), so -Unit is there whatever sides the
    # seed gives the AI players
    [string]$StressUnits = 'ChinaInfantryRedguard,AmericaTankCrusader,GLATankScorpion,AmericaInfantryRanger,ChinaTankBattleMaster,GLAInfantryRebel'
)
$ErrorActionPreference = 'Stop'
$zh = Join-Path $PSScriptRoot 'zh.ps1'
if ($Exe -like 'W:*') { throw 'never test from W:\ (copy the exe to a local folder)' }
if (-not $ContentDir) { $ContentDir = Split-Path $Exe -Parent }
Add-Type @'
using System; using System.Runtime.InteropServices;
public static class TcWin {
    delegate bool EnumProc(IntPtr h, IntPtr l);
    [DllImport("user32")] static extern bool EnumWindows(EnumProc cb, IntPtr l);
    [DllImport("user32")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32")] static extern bool IsWindowVisible(IntPtr h);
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
$zoomList = @($Zooms.Split(',') | ForEach-Object { $p = $_.Split(':'); [pscustomobject]@{ Name = $p[0]; Zoom = [int]$p[1]; Pitch = $(if ($p.Count -gt 2) { [int]$p[2] } else { $null }) } })
$WM_SCENE = [uint32](0x8000 + 0x5A1)
$WM_SHOT = [uint32](0x8000 + 0x5A0)

New-Item -ItemType Directory -Force $Out | Out-Null
$saves = Join-Path $Out "saves-$Label"
New-Item -ItemType Directory -Force $saves | Out-Null
Remove-Item (Join-Path $saves 'Logs\game.log') -ErrorAction SilentlyContinue
# uncapped, decoupled, high detail: background runs otherwise get Low LOD and a 60 fps cap. Runs with -background
# are multi-instance and read Options_InstanceNN.ini.
$opts = "IdealStaticGameLOD = High`r`nStaticGameLOD = High`r`nMaxRenderFps = uncapped`r`nDecoupledRenderFps = yes`r`n"
foreach ($x in ($ExtraOptions -split ';' | Where-Object { $_.Trim() })) { $opts += $x.Trim() + "`r`n" }
foreach ($n in @('Options.ini') + (1..9 | ForEach-Object { 'Options_Instance{0:D2}.ini' -f $_ })) {
    Set-Content -LiteralPath (Join-Path $saves $n) -Value $opts -Encoding ASCII -NoNewline
}
$env:ZHO_CONTENT_DIR = $ContentDir
$env:ZHO_REALISM = '1'
$env:ZHO_FPS_LOG = '5'
$env:ZHO_SCENE_UNIT = $Unit
if ($StressUnits) { $env:ZHO_STRESS_UNITS = $StressUnits } else { Remove-Item Env:ZHO_STRESS_UNITS -ErrorAction SilentlyContinue }
$o = & $zh start -Exe $Exe -Saves $saves -GameArgs ("-xres $w -yres $h -autoSkirmish `"$Map`" -autoSkirmishAI $AI " +
    "-autoSkirmishMinutes 15 -autoSkirmishSeed $Seed -autoSkirmishStress $Stress")
$launcher = [int]([regex]::Match(($o -join ' '), 'pid (\d+)').Groups[1].Value)
try {
    $t0 = Get-Date
    $game = $null
    while (-not $game -and ((Get-Date) - $t0).TotalSeconds -lt 90) {
        Start-Sleep -Milliseconds 300
        $game = Get-CimInstance Win32_Process -Filter "ParentProcessId=$launcher" | Where-Object Name -eq 'generalszh.exe' | Select-Object -First 1
    }
    if (-not $game) { throw "${Label}: the game did not start" }
    $hwnd = [IntPtr]::Zero
    while ($hwnd -eq [IntPtr]::Zero -and ((Get-Date) - $t0).TotalSeconds -lt 90) { Start-Sleep -Milliseconds 300; $hwnd = [TcWin]::Find([int]$game.ProcessId) }
    while (((Get-Date) - $t0).TotalSeconds -lt 240) {
        if ([TcWin]::Send($hwnd, $WM_SCENE, 1, $PauseFrame) -eq 1) { break }
        Start-Sleep -Milliseconds 50
    }
    Start-Sleep 5
    $r = [TcWin]::Send($hwnd, $WM_SCENE, 5, $UnitIndex)
    if ($r -lt 50000) { throw "${Label}: no $Unit found (the hook answered $r)" }
    $shotDir = Join-Path $saves 'Screenshots'
    foreach ($z in $zoomList) {
        [TcWin]::Send($hwnd, $WM_SCENE, 5, $UnitIndex) | Out-Null
        [TcWin]::Send($hwnd, $WM_SCENE, 2, $Yaw) | Out-Null
        [TcWin]::Send($hwnd, $WM_SCENE, 4, $z.Zoom) | Out-Null
        if ($null -ne $z.Pitch) { [TcWin]::Send($hwnd, $WM_SCENE, 3, $z.Pitch) | Out-Null }
        Start-Sleep -Milliseconds 2500      # camera settles, terrain streams in
        $before = @(Get-ChildItem $shotDir -Filter 'sshot_*.png' -ErrorAction SilentlyContinue | ForEach-Object FullName)
        [TcWin]::Send($hwnd, $WM_SHOT, 0, 0) | Out-Null
        Start-Sleep -Milliseconds 1200
        $new = @(Get-ChildItem $shotDir -Filter 'sshot_*.png' -ErrorAction SilentlyContinue | Where-Object { $before -notcontains $_.FullName })
        if (-not $new) { Write-Warning "${Label}: no screenshot for $($z.Name)"; continue }
        $f = Join-Path $Out ('{0}_{1}.png' -f $Label, $z.Name)
        Move-Item $new[0].FullName $f -Force
        "shot $f"
    }
    if ($FpsSeconds -gt 0) {
        # first the still scene (logic paused: drawing only), then the running game, the camera held in place
        [TcWin]::Send($hwnd, $WM_SCENE, 5, $UnitIndex) | Out-Null
        [TcWin]::Send($hwnd, $WM_SCENE, 2, $Yaw) | Out-Null
        [TcWin]::Send($hwnd, $WM_SCENE, 4, $FpsZoom) | Out-Null
        Start-Sleep ($PausedFpsSeconds + 6)
        [TcWin]::Send($hwnd, $WM_SCENE, 1, -1) | Out-Null   # resume
        Start-Sleep ($FpsSeconds + 6)
    }
} finally {
    & $zh stop -Exe $Exe -Saves $saves -Run $launcher | Out-Null
}
$log = Join-Path $saves 'Logs\game.log'
$fps = @(Select-String -LiteralPath $log -Pattern 'fps: ([\d.]+) avg, worst frame ([\d.]+) ms, (\d+) frames in ([\d.]+) s, logic frame \d+, (\w+)' -ErrorAction SilentlyContinue |
    ForEach-Object { [pscustomobject]@{ Fps = [double]$_.Matches[0].Groups[1].Value; Worst = [double]$_.Matches[0].Groups[2].Value
        Frames = [int]$_.Matches[0].Groups[3].Value; Secs = [double]$_.Matches[0].Groups[4].Value; Mode = $_.Matches[0].Groups[5].Value } })
foreach ($mode in 'paused', 'running') {
    $m = @($fps | Where-Object { $_.Mode -eq $mode -and $_.Secs -ge 4 })   # whole 5 s windows only
    if (-not $m.Count) { if ($FpsSeconds -gt 0) { Write-Warning "${Label}: no $mode fps lines in $log" }; continue }
    $frames = ($m | Measure-Object Frames -Sum).Sum
    $secs = ($m | Measure-Object Secs -Sum).Sum
    '{0} {1}: {2:N1} fps average over {3:N0} s ({4} windows, lowest {5:N1} fps, worst frame {6:N1} ms)' -f $Label, $mode,
        ($frames / $secs), $secs, $m.Count, ($m | Measure-Object Fps -Minimum).Minimum, ($m | Measure-Object Worst -Maximum).Maximum
}
Select-String -LiteralPath $log -Pattern 'HD terrain|terrain: ' -ErrorAction SilentlyContinue | ForEach-Object { $_.Line }
