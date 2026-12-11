# A series of in-game shots of a tank group on a formation move, to see how it drives and where it ends up: an
# all-AI skirmish in the background (-background: no focus, mouse, keyboard or sound taken from the user). One
# second in, the stress test gives every side -Units tanks in a loose block (4 wide) in front of its command centre
# and sends them, in formation, -Target towards the next base (engine: ZHO_STRESS_TARGET). The game is paused every
# -Every logic frames; each time the camera centres on the first side's tanks (WM_APP + 0x5A1 cmd 7) and one shot
# is taken. Shots: <Out>\<Label>_<nnn>.png (nnn = logic frame), and <Label>.gif next to them when ffmpeg is on PATH.
#
#   mod\test\formation-shots.ps1 -Out <dir> -Label <name> [-Exe <generals.exe>] [-Units 12]
#       [-Target '700'] [-Target '400,140,25'] [-Every 30] [-Shots 40] [-Zoom 130] [-Pitch 0]
#       [-ExtraArgs '-noLocalAvoidance']
#
# -Target: '<distance>' is a plain formation move (right-click); '<distance>,<half width>,<angle>' a right-drag
# formation line of that half width through the goal, turned <angle> degrees from square to the move.
# Needs an exe with the 0x5A1 cmd 7 hook and ZHO_STRESS_TARGET (GameLogicDispatch.cpp). Never an exe on W:\.
param(
    [Parameter(Mandatory)][string]$Out,
    [string]$Label = 'formation',
    [string]$Exe = (Join-Path $env:USERPROFILE 'GeneralsBuild\dist\generals.exe'),
    [int]$Units = 12,
    [string]$Unit = 'AmericaTankCrusader',
    [string]$Target = '700',
    [string]$Map = 'dust devil',
    [int]$Seed = 7,
    [int]$Every = 30,
    [int]$Shots = 40,
    [int]$Zoom = 130,
    [int]$Pitch = 0,                # 0: the game's own pitch
    [string]$Res = '1280x720',
    [string]$ExtraArgs = ''           # more engine arguments, e.g. '-noLocalAvoidance' for an A/B
)
$ErrorActionPreference = 'Stop'
$zh = Join-Path $PSScriptRoot 'zh.ps1'
if ([IO.Path]::GetFullPath($Exe) -like 'W:\*') { throw 'never test from W:\ (copy the exe to a local folder)' }
Add-Type @'
using System; using System.Runtime.InteropServices;
public static class FsWin {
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
$WM_SCENE = [uint32](0x8000 + 0x5A1)
$WM_SHOT = [uint32](0x8000 + 0x5A0)

New-Item -ItemType Directory -Force $Out | Out-Null
$saves = Join-Path $Out "saves-$Label"
New-Item -ItemType Directory -Force $saves | Out-Null
Remove-Item (Join-Path $saves 'Screenshots\*') -ErrorAction SilentlyContinue
$env:ZHO_SCENE_UNIT = $Unit
$env:ZHO_STRESS_UNITS = $Unit
$env:ZHO_STRESS_TARGET = $Target
$o = & $zh start -Exe $Exe -Saves $saves -GameArgs ("-xres $w -yres $h -autoSkirmish `"$Map`" -autoSkirmishAI 2 " +
    "-autoSkirmishMinutes 10 -autoSkirmishSeed $Seed -autoSkirmishStress $Units -stressFormation $ExtraArgs").Trim()
$launcher = [int]([regex]::Match(($o -join ' '), 'pid (\d+)').Groups[1].Value)
$shotFiles = @()
try {
    $t0 = Get-Date
    $game = $null
    while (-not $game -and ((Get-Date) - $t0).TotalSeconds -lt 60) {
        Start-Sleep -Milliseconds 300
        $game = Get-CimInstance Win32_Process -Filter "ParentProcessId=$launcher" | Where-Object Name -eq 'generalszh.exe' | Select-Object -First 1
    }
    if (-not $game) { throw "${Label}: the game did not start" }
    $hwnd = [IntPtr]::Zero
    while ($hwnd -eq [IntPtr]::Zero -and ((Get-Date) - $t0).TotalSeconds -lt 60) { Start-Sleep -Milliseconds 300; $hwnd = [FsWin]::Find([int]$game.ProcessId) }
    $frame = 31   # the stress spawn and move go out at frame 30
    while (((Get-Date) - $t0).TotalSeconds -lt 180) {
        if ([FsWin]::Send($hwnd, $WM_SCENE, 1, $frame) -eq 1) { break }
        Start-Sleep -Milliseconds 50
    }
    $shotDir = Join-Path $saves 'Screenshots'
    for ($k = 0; $k -lt $Shots; $k++) {
        Start-Sleep -Milliseconds ([int](1000 * $Every / 30.0) + 1500)   # until the logic reaches the pause frame
        $n = [FsWin]::Send($hwnd, $WM_SCENE, 7, 0)
        if ($n -le 0) { Write-Warning "${Label}: no $Unit at frame $frame"; break }
        [FsWin]::Send($hwnd, $WM_SCENE, 4, $Zoom) | Out-Null
        if ($Pitch) { [FsWin]::Send($hwnd, $WM_SCENE, 3, $Pitch) | Out-Null }
        Start-Sleep -Milliseconds 700
        $before = @(Get-ChildItem $shotDir -Filter 'sshot_*.png' -ErrorAction SilentlyContinue | ForEach-Object FullName)
        [FsWin]::Send($hwnd, $WM_SHOT, 0, 0) | Out-Null
        Start-Sleep -Milliseconds 800
        $new = @(Get-ChildItem $shotDir -Filter 'sshot_*.png' -ErrorAction SilentlyContinue | Where-Object { $before -notcontains $_.FullName })
        if ($new) {
            $f = Join-Path $Out ("{0}_{1:d4}.png" -f $Label, $frame)
            Move-Item $new[0].FullName $f -Force
            $shotFiles += $f
        } else { Write-Warning "${Label}: no screenshot at frame $frame" }
        $frame += $Every
        [FsWin]::Send($hwnd, $WM_SCENE, 1, $frame) | Out-Null   # pause again there ...
        [FsWin]::Send($hwnd, $WM_SCENE, 1, -1) | Out-Null       # ... and run on until then
    }
} finally {
    & $zh stop -Exe $Exe -Saves $saves -Run $launcher | Out-Null
}
$shotFiles
if ($shotFiles -and (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
    $gif = Join-Path $Out "$Label.gif"
    & ffmpeg -loglevel error -y -framerate 4 -pattern_type sequence -i (Join-Path $Out "$Label`_%04d.png") `
        -vf 'scale=800:-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse' $gif 2>$null
    if (Test-Path $gif) { $gif }
}
