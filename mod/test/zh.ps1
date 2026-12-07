# Test helper for the one-file generals.exe. Runs in the background by default: on an invisible desktop,
# without sound (-noaudio), never taking focus, mouse or keyboard, so the user can keep working.
#   zh.ps1 start [-Exe <generals.exe>] [-GameArgs '...'] [-Saves <dir>]   start (ZHO_TEST=1, own profile folder)
#   zh.ps1 list                                                           the test windows
#   zh.ps1 shot -Out file.png                                             screenshot of the game window (PrintWindow)
#   zh.ps1 stop                                                           ends the test processes
# Test runs use their own profile folder (default %USERPROFILE%\GeneralsBuild\test-saves) and never the
# user's own exe path (Windows keeps per-exe-path volume and firewall rules).
param(
    [Parameter(Position = 0)][ValidateSet('start', 'list', 'shot', 'stop')][string]$Cmd = 'list',
    [string]$Exe = (Join-Path $env:USERPROFILE 'GeneralsBuild\dist\generals.exe'),
    [string]$GameArgs = '-win -noaudio -xres 800 -yres 600',
    [string]$Saves = (Join-Path $env:USERPROFILE 'GeneralsBuild\test-saves'),
    [string]$Out = '',
    [string]$Desk = 'zhotest'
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

    public static int Start(string desk, string exe, string args, string dir) {
        var si = new STARTUPINFO(); si.cb = Marshal.SizeOf(si);
        if (string.IsNullOrEmpty(desk)) { si.flags = 1; si.show = 0; }   // STARTF_USESHOWWINDOW, SW_HIDE: normal desktop, hidden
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
                sb.AppendFormat("{0:X8} pid {1} '{2}' {3}x{4}\n", h.ToInt64(), pid, s, r.R - r.L, r.B - r.T); }
            return sb.ToString(); });
    }

    public static void Shot(string desk, int[] pids, string file) {
        OnDesk(desk, d => {
            IntPtr w = IntPtr.Zero; int best = 0;
            foreach (var h in Tops(d, pids)) { RECT r; GetWindowRect(h, out r); int a = (r.R - r.L) * (r.B - r.T); if (a > best) { best = a; w = h; } }
            if (w == IntPtr.Zero) throw new Exception("no game window");
            RECT rc; GetWindowRect(w, out rc);
            using (var bmp = new Bitmap(Math.Max(1, rc.R - rc.L), Math.Max(1, rc.B - rc.T))) {
                using (var g = Graphics.FromImage(bmp)) { IntPtr dc = g.GetHdc(); PrintWindow(w, dc, 2); g.ReleaseHdc(dc); }
                bmp.Save(file, ImageFormat.Png);
            }
            return 0; });
    }
}
'@

# the test processes: launcher + game started from the test exe / test profile
function Get-TestPids {
    $exeFull = [IO.Path]::GetFullPath($Exe)
    $runPrefix = [IO.Path]::GetFullPath((Join-Path $Saves 'run-test')) + '\'
    Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and ($_.ExecutablePath -eq $exeFull -or $_.ExecutablePath.StartsWith($runPrefix, 'OrdinalIgnoreCase')) } | ForEach-Object { [int]$_.ProcessId }
}

switch ($Cmd) {
    'start' {
        if ($Exe -like 'W:\*') { throw 'Never test with the user''s own exe: copy it (default: GeneralsBuild\dist\generals.exe)' }
        New-Item -ItemType Directory -Force $Saves | Out-Null
        $env:ZHO_TEST = '1'
        $env:ZHO_SAVES = $Saves
        # -headless crashes at once on an invisible desktop (any build, also upstream): it runs on the normal
        # desktop with a hidden window instead. Windowed runs fail there on DirectX (no visual tests yet).
        $headless = $GameArgs -match '(^|\s)-headless(\s|$)'
        $id = [ZhDesk]::Start($(if ($headless) { $null } else { $Desk }), [IO.Path]::GetFullPath($Exe), $GameArgs, (Split-Path ([IO.Path]::GetFullPath($Exe))))
        "started $Exe $GameArgs (pid $id, $(if ($headless) { 'hidden window' } else { "invisible desktop '$Desk'" }), profile $Saves)"
    }
    'list' { [ZhDesk]::List($Desk, @(Get-TestPids)) }
    'shot' {
        if (-not $Out) { throw '-Out file.png' }
        [ZhDesk]::Shot($Desk, @(Get-TestPids), [IO.Path]::GetFullPath($Out)); "saved $Out"
    }
    'stop' {
        $p = @(Get-TestPids)
        foreach ($id in $p) { Stop-Process -Id $id -Force -ErrorAction SilentlyContinue }
        "stopped $($p.Count) process(es)"
    }
}
