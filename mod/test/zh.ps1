# Test helper for the one-file generals.exe. Test runs never disturb the user: the game is started with
# -background (engine: off-screen window without taskbar button that never takes focus, mouse or keyboard,
# no sound, no crash dialogs; launcher: no progress window or message boxes) and any number of runs may go
# at the same time, also next to the user's own game.
#   zh.ps1 start [-Exe <generals.exe>] [-GameArgs '...'] [-Saves <dir>]   start one run (ZHO_TEST=1, own profile)
#   zh.ps1 list  [-Run <n>]                                               the test processes and their windows
#   zh.ps1 shot  -Out file.png [-Run <n>]                                 screenshot of a game window (PrintWindow)
#   zh.ps1 stop  [-Run <n>]                                               ends all test runs, or one
# 'start' prints the pid of the launcher; -Run takes that pid or the game's. Several runs: call start again.
# Test runs use their own profile folder (default %USERPROFILE%\GeneralsBuild\test-saves) and never the
# user's own exe path (Windows keeps per-exe-path volume and firewall rules). Never an exe on W:\.
# -Desk <name> runs on an invisible desktop instead (old way; D3D fails there, so only -headless works).
param(
    [Parameter(Position = 0)][ValidateSet('start', 'list', 'shot', 'stop')][string]$Cmd = 'list',
    [string]$Exe = (Join-Path $env:USERPROFILE 'GeneralsBuild\dist\generals.exe'),
    [string]$GameArgs = '-xres 800 -yres 600',
    [string]$Saves = (Join-Path $env:USERPROFILE 'GeneralsBuild\test-saves'),
    [string]$Out = '',
    [int]$Run = 0,
    [string]$Desk = ''
)
$ErrorActionPreference = 'Stop'

Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;

public static class ZhDesk {
    [DllImport("user32", SetLastError=true, CharSet=CharSet.Unicode)] static extern IntPtr CreateDesktopW(string name, IntPtr dev, IntPtr mode, int flags, uint access, IntPtr sa);
    [DllImport("user32", SetLastError=true, CharSet=CharSet.Unicode)] static extern IntPtr OpenDesktopW(string name, int flags, bool inherit, uint access);
    [DllImport("user32", SetLastError=true)] static extern bool SetThreadDesktop(IntPtr d);
    delegate bool EnumProc(IntPtr h, IntPtr l);
    [DllImport("user32")] static extern bool EnumDesktopWindows(IntPtr d, EnumProc cb, IntPtr l);
    [DllImport("user32", CharSet=CharSet.Unicode)] static extern int GetWindowTextW(IntPtr h, StringBuilder s, int n);
    [DllImport("user32")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32")] static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32")] static extern bool PrintWindow(IntPtr h, IntPtr dc, uint flags);
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
    [StructLayout(LayoutKind.Sequential, CharSet=CharSet.Unicode)] struct STARTUPINFO {
        public int cb; public string reserved, desktop, title; public int x, y, w, h, xc, yc, fill, flags; public short show, r2; public IntPtr r3, i, o, e; }
    [StructLayout(LayoutKind.Sequential)] struct PROCINFO { public IntPtr hp, ht; public int pid, tid; }
    [DllImport("kernel32", SetLastError=true, CharSet=CharSet.Unicode)] static extern bool CreateProcessW(string app, StringBuilder cmd, IntPtr pa, IntPtr ta, bool inh, int flags, IntPtr env, string dir, ref STARTUPINFO si, out PROCINFO pi);
    [DllImport("kernel32")] static extern bool CloseHandle(IntPtr h);
    const uint DESKTOP_ALL = 0x01FF;

    // desk empty: the user's desktop, shown without activation (SW_SHOWNOACTIVATE), the game puts itself off-screen
    public static int Start(string desk, string exe, string args, string dir) {
        var si = new STARTUPINFO(); si.cb = Marshal.SizeOf(si);
        if (string.IsNullOrEmpty(desk)) { si.flags = 1; si.show = 4; }   // STARTF_USESHOWWINDOW, SW_SHOWNOACTIVATE
        else {
            IntPtr h = CreateDesktopW(desk, IntPtr.Zero, IntPtr.Zero, 0, DESKTOP_ALL | 0x000F0000, IntPtr.Zero);
            if (h == IntPtr.Zero) throw new Exception("CreateDesktop failed " + Marshal.GetLastWin32Error());
            si.desktop = "WinSta0\\" + desk;   // the desktop lives while a process uses it; our handle stays open
        }
        PROCINFO pi;
        var cmd = new StringBuilder("\"" + exe + "\" " + args);
        if (!CreateProcessW(exe, cmd, IntPtr.Zero, IntPtr.Zero, false, 0, IntPtr.Zero, dir, ref si, out pi))
            throw new Exception("CreateProcess failed " + Marshal.GetLastWin32Error());
        CloseHandle(pi.ht); CloseHandle(pi.hp);
        return pi.pid;
    }

    static T OnDesk<T>(string desk, Func<IntPtr, T> fn) {
        if (string.IsNullOrEmpty(desk)) return fn(IntPtr.Zero);   // the current desktop
        T result = default(T); Exception err = null;
        var t = new Thread(() => {
            try {
                IntPtr d = OpenDesktopW(desk, 0, false, DESKTOP_ALL);
                if (d == IntPtr.Zero) throw new Exception("test desktop not found (nothing started?)");
                if (!SetThreadDesktop(d)) throw new Exception("SetThreadDesktop " + Marshal.GetLastWin32Error());
                result = fn(d);
            } catch (Exception e) { err = e; }
        });
        t.Start(); t.Join();
        if (err != null) throw err;
        return result;
    }

    static List<IntPtr> Tops(IntPtr d, int[] pids) {
        var list = new List<IntPtr>();
        EnumDesktopWindows(d, (h, l) => { uint pid; GetWindowThreadProcessId(h, out pid);
            if (IsWindowVisible(h) && Array.IndexOf(pids, (int)pid) >= 0) list.Add(h); return true; }, IntPtr.Zero);
        return list;
    }

    public static string List(string desk, int[] pids) {
        return OnDesk(desk, d => { var sb = new StringBuilder();
            foreach (var h in Tops(d, pids)) { RECT r; GetWindowRect(h, out r); var s = new StringBuilder(256); GetWindowTextW(h, s, 256);
                uint pid; GetWindowThreadProcessId(h, out pid);
                sb.AppendFormat("  window {0:X8} pid {1} '{2}' {3}x{4} at {5},{6}\n", h.ToInt64(), pid, s, r.R - r.L, r.B - r.T, r.L, r.T); }
            return sb.ToString(); });
    }

    [DllImport("user32")] static extern IntPtr SendMessageTimeoutW(IntPtr h, uint msg, IntPtr w, IntPtr l, uint flags, uint ms, out IntPtr result);

    // -background games read their back buffer on request (engine WinMain: WM_APP + 0x5A0) and write
    // sshot_<time>.png to Screenshots in their user data folder; true when the game said yes
    public static bool AskShot(string desk, int[] pids) {
        return OnDesk(desk, d => {
            IntPtr w = IntPtr.Zero; int best = 0;
            foreach (var h in Tops(d, pids)) { RECT r; GetWindowRect(h, out r); int a = (r.R - r.L) * (r.B - r.T); if (a > best) { best = a; w = h; } }
            if (w == IntPtr.Zero) throw new Exception("no game window");
            IntPtr res;
            return SendMessageTimeoutW(w, 0x8000 + 0x5A0, IntPtr.Zero, IntPtr.Zero, 0x0002, 10000, out res) != IntPtr.Zero && res.ToInt64() == 1;   // SMTO_ABORTIFHUNG
        });
    }

    public static void Shot(string desk, int[] pids, string file) {
        OnDesk(desk, d => {
            IntPtr w = IntPtr.Zero; int best = 0;
            foreach (var h in Tops(d, pids)) { RECT r; GetWindowRect(h, out r); int a = (r.R - r.L) * (r.B - r.T); if (a > best) { best = a; w = h; } }
            if (w == IntPtr.Zero) throw new Exception("no game window");
            RECT rc; GetWindowRect(w, out rc);
            using (var bmp = new Bitmap(Math.Max(1, rc.R - rc.L), Math.Max(1, rc.B - rc.T))) {
                using (var g = Graphics.FromImage(bmp)) { IntPtr dc = g.GetHdc(); PrintWindow(w, dc, 2); g.ReleaseHdc(dc); }   // PW_RENDERFULLCONTENT: works off-screen
                bmp.Save(file, ImageFormat.Png);
            }
            return 0; });
    }
}
'@

# the test processes: launchers started from the test exe, and games running from the test profile's run folders
# (run-test, or run-test-<pid> for a second run at the same time). -Run: only that run (launcher or game pid).
function Get-TestProcs {
    $exeFull = [IO.Path]::GetFullPath($Exe)
    $runPrefix = [IO.Path]::GetFullPath((Join-Path $Saves 'run-test'))
    $all = @(Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and ($_.ExecutablePath -eq $exeFull -or
        ($_.ExecutablePath.StartsWith($runPrefix, 'OrdinalIgnoreCase') -and $_.ExecutablePath.Substring($runPrefix.Length) -match '^(-\d+)?\\')) })
    if ($Run) {
        $me = $all | Where-Object { $_.ProcessId -eq $Run }
        if (-not $me) { throw "pid $Run is not a test run" }
        $launcher = if ($me.ExecutablePath -eq $exeFull) { $me } else { $all | Where-Object { $_.ProcessId -eq $me.ParentProcessId } }
        $all = @($all | Where-Object { $_.ProcessId -eq $me.ProcessId -or ($launcher -and ($_.ProcessId -eq $launcher.ProcessId -or $_.ParentProcessId -eq $launcher.ProcessId)) })
    }
    $all
}

switch ($Cmd) {
    'start' {
        if ([IO.Path]::GetFullPath($Exe) -like 'W:\*') { throw 'Never test with the user''s own exe on W:\: copy it (default: GeneralsBuild\dist\generals.exe)' }
        New-Item -ItemType Directory -Force $Saves | Out-Null
        if ($GameArgs -notmatch '(^|\s)-background(\s|$)') { $GameArgs = "-background $GameArgs".Trim() }
        $env:ZHO_TEST = '1'
        $env:ZHO_SAVES = $Saves
        $id = [ZhDesk]::Start($Desk, [IO.Path]::GetFullPath($Exe), $GameArgs, (Split-Path ([IO.Path]::GetFullPath($Exe))))
        "started $Exe $GameArgs (pid $id, $(if ($Desk) { "invisible desktop '$Desk'" } else { 'in the background' }), profile $Saves)"
    }
    'list' {
        foreach ($p in Get-TestProcs) { "pid $($p.ProcessId) (parent $($p.ParentProcessId)) $($p.ExecutablePath)" }
        [ZhDesk]::List($Desk, @(Get-TestProcs | ForEach-Object { [int]$_.ProcessId }))
    }
    'shot' {
        if (-not $Out) { throw '-Out file.png' }
        New-Item -ItemType Directory -Force (Split-Path ([IO.Path]::GetFullPath($Out))) | Out-Null
        $pids = @(Get-TestProcs | ForEach-Object { [int]$_.ProcessId })
        $t0 = Get-Date
        if ([ZhDesk]::AskShot($Desk, $pids)) {
            # the game encodes the PNG on a thread: wait until it is there and can be opened
            $deadline = (Get-Date).AddSeconds(20); $file = $null
            while (-not $file -and (Get-Date) -lt $deadline) {
                Start-Sleep -Milliseconds 250
                $new = Get-ChildItem (Join-Path $Saves 'Screenshots') -Filter 'sshot_*.png' -File -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -ge $t0.AddSeconds(-1) } | Sort-Object LastWriteTime | Select-Object -Last 1
                if ($new) { try { [IO.File]::Open($new.FullName, 'Open', 'Read', 'None').Close(); $file = $new } catch {} }
            }
            if (-not $file) { throw 'the game took no screenshot (still loading?)' }
            Move-Item $file.FullName ([IO.Path]::GetFullPath($Out)) -Force
            "saved $Out (from the game's back buffer)"
        } else {
            [ZhDesk]::Shot($Desk, $pids, [IO.Path]::GetFullPath($Out)); "saved $Out (PrintWindow)"
        }
    }
    'stop' {
        $p = @(Get-TestProcs)
        foreach ($x in $p) { Stop-Process -Id $x.ProcessId -Force -ErrorAction SilentlyContinue }
        "stopped $($p.Count) process(es)"
    }
}
