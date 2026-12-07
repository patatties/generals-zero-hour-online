# Builds the one-file game's small tools: mod/launcher/launcher.c (the generals.exe stub) and mod/pak/zhopack.c.
# Dot-source it, then: Build-ZhoTools -Repo <repo> -Version <x.y.z> -OutDir <dir>
# Compiler: llvm-mingw when $env:LLVM_MINGW points at one (or x86_64-w64-mingw32-gcc is on PATH), else MSVC
# (VS 2022 Build Tools, the same as mod\build.ps1).

function Import-MsvcEnv {
    $vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
    if (-not (Test-Path $vswhere)) { throw 'No compiler: set $env:LLVM_MINGW to an llvm-mingw folder, or install VS 2022 Build Tools' }
    $vs = & $vswhere -products * -latest -property installationPath
    $vcvars = Join-Path $vs 'VC\Auxiliary\Build\vcvarsall.bat'
    cmd /c "`"$vcvars`" x64 >nul 2>&1 && set" | ForEach-Object {
        if ($_ -match '^([^=]+)=(.*)$') { Set-Item "env:$($Matches[1])" $Matches[2] }
    }
}

function Build-ZhoTools([string]$Repo, [string]$Version, [string]$OutDir) {
    New-Item -ItemType Directory -Force $OutDir | Out-Null
    $launcherSrc = Join-Path $Repo 'mod\launcher\launcher.c'
    $packSrc = Join-Path $Repo 'mod\pak\zhopack.c'
    $launcher = Join-Path $OutDir 'launcher.exe'
    $zhopack = Join-Path $OutDir 'zhopack.exe'

    # generals.exe's icon (Explorer, taskbar, the start window: prelaunch.c loads icon 1): Zero Hour's own, from
    # EA's GPL source release in the engine subtree
    $icon = Join-Path $Repo 'engine\Core\Tools\Launcher\GeneralsZH.ico'
    $rc = Join-Path $OutDir 'launcher.rc'
    Set-Content -LiteralPath $rc -Encoding Ascii -Value ('1 ICON "' + $icon.Replace('\', '\\') + '"')
    $res = Join-Path $OutDir 'launcher.res'

    $gcc = $null
    if ($env:LLVM_MINGW) { $gcc = Join-Path $env:LLVM_MINGW 'bin\x86_64-w64-mingw32-gcc.exe' }
    elseif (Get-Command x86_64-w64-mingw32-gcc -ErrorAction SilentlyContinue) { $gcc = 'x86_64-w64-mingw32-gcc' }
    $ErrorActionPreference = 'Continue'
    if ($gcc) {
        $windres = if ($env:LLVM_MINGW) { Join-Path $env:LLVM_MINGW 'bin\x86_64-w64-mingw32-windres.exe' } else { 'x86_64-w64-mingw32-windres' }
        $resObj = Join-Path $OutDir 'launcher-res.o'
        & $windres $rc -O coff -o $resObj
        if ($LASTEXITCODE) { throw 'launcher icon (windres) failed' }
        & $gcc -O2 -Wall -s -mwindows "-DZHO_VERSION_RAW=$Version" -o $launcher $launcherSrc $resObj -lwinhttp -lbcrypt -lole32 -lshell32
        if ($LASTEXITCODE) { throw 'launcher build failed' }
        & $gcc -O2 -Wall -s -o $zhopack $packSrc -lbcrypt
        if ($LASTEXITCODE) { throw 'zhopack build failed' }
    } else {
        Import-MsvcEnv
        Push-Location $OutDir
        try {
            rc /nologo /fo $res $rc
            if ($LASTEXITCODE) { throw 'launcher icon (rc) failed' }
            cl /nologo /O2 /W3 /MT "/DZHO_VERSION_RAW=$Version" /D_CRT_SECURE_NO_WARNINGS $launcherSrc /Fe:$launcher /link /SUBSYSTEM:WINDOWS $res winhttp.lib bcrypt.lib user32.lib gdi32.lib shell32.lib advapi32.lib ole32.lib
            if ($LASTEXITCODE) { throw 'launcher build failed' }
            cl /nologo /O2 /W3 /MT /D_CRT_SECURE_NO_WARNINGS $packSrc /Fe:$zhopack
            if ($LASTEXITCODE) { throw 'zhopack build failed' }
        } finally { Pop-Location }
    }
    $ErrorActionPreference = 'Stop'
}
