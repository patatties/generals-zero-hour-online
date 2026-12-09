# In-game shots of the build panel with the Real-units cameos and names: an all-AI skirmish in the background
# (-background: no focus, mouse, keyboard or sound taken from the user) where the local player is a USA side that sits
# still (engine test switch ZHO_AUTOSKIRMISH_PLAYER) and the stress spawn puts a building (-Building, e.g. a War
# Factory) in front of each command centre. The game is paused a few frames later, the local player's building is
# selected through the -background test hook (WM_APP + 0x5A1, cmd 6), so its build buttons show, and the engine takes
# a screenshot. -Hover x,y[;x,y...]: posted mouse moves (client pixels) over build buttons, one shot each, for the
# tooltip with the unit's name.
#
#   tools\realism\cameoshots.ps1 -Pak <zh-content-realism.pak> -Out <dir> [-Exe <generals.exe>] [-Building AmericaWarFactory] [-Player FactionAmerica]
#       [-Res 1280x720] [-Hover '600,650'] [-RealUnits 1] [-Label realunits]
#
# Shots: <Out>\<Label>_<building>.png and <Label>_<building>_hover<n>.png. Run it once with -RealUnits 0 for the original.
# Only one game at a time on this PC: the script waits while another generalszh.exe runs.
param(
    [Parameter(Mandatory)][string]$Pak,
    [Parameter(Mandatory)][string]$Out,
    [string]$Exe = (Join-Path $env:USERPROFILE 'GeneralsBuild\dist\generals.exe'),
    [string]$Building = 'AmericaWarFactory',
    [string]$Player = 'FactionAmerica',   # the local player's side (FactionChina for ChinaWarFactory, ...)
    [string]$Res = '1280x720',
    [string]$Map = 'dust devil',
    [int]$Seed = 7,
    [int]$PauseFrame = 40,
    [int]$Zoom = 70,
    [string]$Hover = '',
    [string]$RealUnits = '1',
    [string]$Label = ''
)
$ErrorActionPreference = 'Stop'
$zh = Join-Path $PSScriptRoot '..\..\mod\test\zh.ps1'
if ($Exe -like 'W:*') { throw 'never test from W:\ (copy the exe to a local folder)' }
if (-not $Label) { $Label = if ($RealUnits -eq '1') { 'realunits' } else { 'original' } }
Add-Type @'
using System; using System.Runtime.InteropServices;
public static class CsWin {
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
$WM_SCENE = [uint32](0x8000 + 0x5A1)
$WM_SHOT = [uint32](0x8000 + 0x5A0)

# one game at a time on this PC
while (Get-Process generalszh -ErrorAction SilentlyContinue) { Write-Host 'another generalszh.exe runs: waiting'; Start-Sleep 15 }

New-Item -ItemType Directory -Force $Out | Out-Null
$saves = Join-Path $Out "saves-$Label"
$content = Join-Path $Out "content-$Label"
New-Item -ItemType Directory -Force $saves, $content | Out-Null
Remove-Item (Join-Path $saves 'content\*'), (Join-Path $content '*') -ErrorAction SilentlyContinue
Copy-Item $Pak (Join-Path $content 'zh-content-realism.pak') -Force
$env:ZHO_CONTENT_DIR = $content
$env:ZHO_REALISM = $RealUnits
$env:ZHO_AUTOSKIRMISH_PLAYER = $Player
$env:ZHO_STRESS_UNITS = $Building
$env:ZHO_SCENE_UNIT = $Building
$o = & $zh start -Exe $Exe -Saves $saves -GameArgs ("-xres $w -yres $h -autoSkirmish `"$Map`" -autoSkirmishAI 1 " +
    "-autoSkirmishMinutes 10 -autoSkirmishSeed $Seed -autoSkirmishStress 1")
$launcher = [int]([regex]::Match(($o -join ' '), 'pid (\d+)').Groups[1].Value)
try {
    $t0 = Get-Date
    $game = $null
    while (-not $game -and ((Get-Date) - $t0).TotalSeconds -lt 60) {
        Start-Sleep -Milliseconds 300
        $game = Get-CimInstance Win32_Process -Filter "ParentProcessId=$launcher" | Where-Object Name -eq 'generalszh.exe' | Select-Object -First 1
    }
    if (-not $game) { throw 'the game did not start' }
    $hwnd = [IntPtr]::Zero
    while ($hwnd -eq [IntPtr]::Zero -and ((Get-Date) - $t0).TotalSeconds -lt 60) { Start-Sleep -Milliseconds 300; $hwnd = [CsWin]::Find([int]$game.ProcessId) }
    while (((Get-Date) - $t0).TotalSeconds -lt 180) {
        if ([CsWin]::Send($hwnd, $WM_SCENE, 1, $PauseFrame) -eq 1) { break }
        Start-Sleep -Milliseconds 50
    }
    Start-Sleep 4
    $shotDir = Join-Path $saves 'Screenshots'
    function Take([string]$name) {
        $before = @(Get-ChildItem $shotDir -Filter 'sshot_*.png' -ErrorAction SilentlyContinue | ForEach-Object FullName)
        [CsWin]::Send($hwnd, $WM_SHOT, 0, 0) | Out-Null
        Start-Sleep -Milliseconds 1200
        $new = @(Get-ChildItem $shotDir -Filter 'sshot_*.png' | Where-Object { $before -notcontains $_.FullName })
        if (-not $new) { Write-Warning "no screenshot for $name"; return }
        $f = Join-Path $Out $name
        Move-Item $new[0].FullName $f -Force
        $f
    }
    if ([CsWin]::Send($hwnd, $WM_SCENE, 6, 0) -ne 1) {
        $any = (0..3 | ForEach-Object { [CsWin]::Send($hwnd, $WM_SCENE, 5, $_) }) -join ','
        Start-Sleep 3
        Take ("{0}_{1}_failed.png" -f $Label, $Building)
        throw "no $Building of the local player to select (any player's: $any)"
    }
    [CsWin]::Send($hwnd, $WM_SCENE, 4, $Zoom) | Out-Null
    Start-Sleep 2
    Take ("{0}_{1}.png" -f $Label, $Building)
    $k = 0
    foreach ($p in ($Hover.Split(';') | Where-Object { $_ })) {
        $x, $y = $p.Split(',') | ForEach-Object { [int]$_ }
        [CsWin]::PostMessage($hwnd, 0x001C, [IntPtr]1, [IntPtr]::Zero) | Out-Null       # WM_ACTIVATEAPP
        for ($i = 0; $i -lt 6; ++$i) {
            [CsWin]::PostMessage($hwnd, 0x0200, [IntPtr]::Zero, [IntPtr](($y -shl 16) -bor ($x + $i))) | Out-Null   # WM_MOUSEMOVE
            Start-Sleep -Milliseconds 300
        }
        Start-Sleep 2
        Take ("{0}_{1}_hover{2}.png" -f $Label, $Building, ++$k)
    }
} finally {
    & $zh stop -Exe $Exe -Saves $saves -Run $launcher | Out-Null
    Remove-Item Env:ZHO_AUTOSKIRMISH_PLAYER, Env:ZHO_STRESS_UNITS, Env:ZHO_SCENE_UNIT -ErrorAction SilentlyContinue
}
