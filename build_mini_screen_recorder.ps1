$ErrorActionPreference = 'Stop'

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$PyLauncher = 'C:\Users\HWX\AppData\Local\Programs\Python\Launcher\py.exe'
$PyInstallerTarget = Join-Path $Root 'vendor_imports\pyinstaller_build'
$AudioVendorTarget = Join-Path $Root 'vendor_imports\mini_recorder_audio'
$FFmpegVendorTarget = Join-Path $Root 'vendor_imports\mini_recorder_ffmpeg'
$BuildRoot = Join-Path $Root 'build\mini_screen_recorder'
$DistRoot = Join-Path $Root 'dist'
$AppName = 'MiniScreenRecorder'
$AppDist = Join-Path $DistRoot $AppName
$ZipPath = Join-Path $DistRoot ($AppName + '_Portable.zip')
$ScriptPath = Join-Path $Root 'mini_screen_recorder.py'
$ManualPath = Join-Path $Root 'MiniScreenRecorder_使用功能说明书.md'

if (-not (Test-Path $PyLauncher)) {
    throw "Python launcher not found: $PyLauncher"
}

if (-not (Test-Path $PyInstallerTarget)) {
    throw "PyInstaller target not found: $PyInstallerTarget"
}

$PythonPathParts = @($PyInstallerTarget)
if (Test-Path $AudioVendorTarget) {
    $PythonPathParts += $AudioVendorTarget
}
if (Test-Path $FFmpegVendorTarget) {
    $PythonPathParts += $FFmpegVendorTarget
}

Remove-Item -Recurse -Force $BuildRoot -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force $AppDist -ErrorAction SilentlyContinue
Remove-Item -Force $ZipPath -ErrorAction SilentlyContinue

New-Item -ItemType Directory -Force -Path $BuildRoot | Out-Null
New-Item -ItemType Directory -Force -Path $DistRoot | Out-Null

$prefix = [string]::Join(';', $PythonPathParts)
$env:PYTHONPATH = if ($env:PYTHONPATH) { "$prefix;$env:PYTHONPATH" } else { $prefix }

& $PyLauncher -3 -m PyInstaller `
    --noconfirm `
    --clean `
    --windowed `
    --onedir `
    --name $AppName `
    --distpath $DistRoot `
    --workpath (Join-Path $BuildRoot 'work') `
    --specpath (Join-Path $BuildRoot 'spec') `
    --hidden-import PIL.ImageGrab `
    --hidden-import PIL._tkinter_finder `
    --hidden-import pyaudiowpatch `
    --hidden-import pyaudio `
    --hidden-import imageio_ffmpeg `
    --collect-all imageio_ffmpeg `
    $ScriptPath

Copy-Item -LiteralPath $ManualPath -Destination $AppDist -Force

Compress-Archive -Path (Join-Path $AppDist '*') -DestinationPath $ZipPath -Force

Write-Host "Build complete:"
Write-Host "App folder: $AppDist"
Write-Host "Zip file : $ZipPath"
