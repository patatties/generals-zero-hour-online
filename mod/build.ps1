# Builds the Zero Hour exe from engine/ with MSVC x86 (VS 2022 Build Tools).
# Build output goes outside OneDrive: %USERPROFILE%\GeneralsBuild\<preset> (or -BuildDir).
param(
    [string]$Preset = 'win32',
    [string]$Config = 'Release',
    [string]$Target = 'z_generals',
    [string]$BuildDir = '',
    # Build folder name under %USERPROFILE%\GeneralsBuild. Give parallel worktrees their own name so builds don't collide.
    [string]$BuildName = $Preset
)
$ErrorActionPreference = 'Stop'
$repo   = Split-Path $PSScriptRoot -Parent
$engine = Join-Path $repo 'engine'
$build  = if ($BuildDir) { $BuildDir } else { Join-Path $env:USERPROFILE "GeneralsBuild\$BuildName" }

$vs = & "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe" -products * -latest -property installationPath
if (-not $vs) { throw 'Visual Studio Build Tools not found' }
$vcvars = Join-Path $vs 'VC\Auxiliary\Build\vcvarsall.bat'

# Import the x86 developer environment into this PowerShell session.
$env:PATH = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer;$env:PATH"
cmd /c "`"$vcvars`" x86 >nul 2>&1 && set" | ForEach-Object {
    if ($_ -match '^([^=]+)=(.*)$') { Set-Item "env:$($Matches[1])" $Matches[2] }
}

Push-Location $engine
$ErrorActionPreference = 'Continue'   # native tools write warnings to stderr
try {
    cmake --preset $Preset -B $build
    if ($LASTEXITCODE) { throw "configure failed ($LASTEXITCODE)" }
    cmake --build $build --config $Config --target $Target
    if ($LASTEXITCODE) { throw "build failed ($LASTEXITCODE)" }
} finally { Pop-Location }
Get-ChildItem $build -Recurse -Filter *.exe | Where-Object { $_.FullName -match "\\$Config\\" } | ForEach-Object FullName
