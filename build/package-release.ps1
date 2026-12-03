$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path "$PSScriptRoot\..").Path
Set-Location $RepoRoot

Write-Host "[0/5] Generating branded multi-resolution icons..." -ForegroundColor Cyan
& "$RepoRoot\.venv\Scripts\python.exe" "$RepoRoot\build\scripts\generate_icons.py"

Write-Host "[1/5] Building production React Web UI..." -ForegroundColor Cyan
Push-Location "$RepoRoot\web-ui"
npm run build
Pop-Location

Write-Host "[2/5] Bundling AvigilonSimOrchestrator.exe & AvigilonSimTray.exe via PyInstaller..." -ForegroundColor Cyan
$StageDir = "$RepoRoot\dist\AvigilonSimulator-Portable-win64"
if (Test-Path $StageDir) { Remove-Item $StageDir -Recurse -Force }

& "$RepoRoot\.venv\Scripts\pyinstaller.exe" `
    --noconfirm --clean --onedir `
    --name "AvigilonSimOrchestrator" `
    --icon "$RepoRoot\assets\app_icon.ico" `
    --version-file "$RepoRoot\build\orch_version_info.txt" `
    --distpath "$RepoRoot\dist\_pyi" `
    --workpath "$RepoRoot\build\pyi_work" `
    --specpath "$RepoRoot\build" `
    --collect-submodules "uvicorn" `
    --collect-submodules "fastapi" `
    --collect-submodules "starlette" `
    --collect-submodules "pydantic" `
    --collect-submodules "aiosqlite" `
    --collect-submodules "serial" `
    --collect-submodules "serial_asyncio" `
    "$RepoRoot\orchestrator\__main__.py"

Move-Item "$RepoRoot\dist\_pyi\AvigilonSimOrchestrator" $StageDir

& "$RepoRoot\.venv\Scripts\pyinstaller.exe" `
    --noconfirm --clean --onefile --windowed `
    --name "AvigilonSimTray" `
    --icon "$RepoRoot\assets\tray_icon.ico" `
    --version-file "$RepoRoot\build\tray_version_info.txt" `
    --add-data "$RepoRoot\assets\tray_icon.ico;assets" `
    --distpath "$StageDir" `
    --workpath "$RepoRoot\build\pyi_tray_work" `
    --specpath "$RepoRoot\build" `
    "$RepoRoot\orchestrator\tray_app.py"
Remove-Item "$RepoRoot\dist\_pyi" -Recurse -Force

Write-Host "[3/5] Staging MediaMTX, WinSW, Pico UF2, GStreamer, FFmpeg, Icons & Web UI..." -ForegroundColor Cyan
New-Item -ItemType Directory -Force -Path "$StageDir\bin", "$StageDir\assets", "$StageDir\deploy\windows", "$StageDir\web-ui", "$StageDir\media_library", "$StageDir\data", "$StageDir\logs" | Out-Null
Copy-Item "$RepoRoot\bin\mediamtx.exe", "$RepoRoot\bin\WinSW-x64.exe", "$RepoRoot\bin\avigilon_card_bridge_pico.uf2" "$StageDir\bin\" -Force
Copy-Item "$RepoRoot\assets\*.ico" "$StageDir\assets\" -Force
Copy-Item "$RepoRoot\deploy\windows\*" "$StageDir\deploy\windows\" -Recurse -Force
Move-Item "$StageDir\deploy\windows\Start-PortableSimulator.ps1" "$StageDir\Start-PortableSimulator.ps1" -Force
Copy-Item "$RepoRoot\web-ui\dist\*" "$StageDir\web-ui\" -Recurse -Force
New-Item -ItemType Directory -Force -Path "$StageDir\docs" | Out-Null
Copy-Item "$RepoRoot\README.md" "$StageDir\README.md" -Force
Copy-Item "$RepoRoot\docs\*.md" "$StageDir\docs\" -Force

$ffmpegBin = (Get-Command ffmpeg.exe).Source | Split-Path
New-Item -ItemType Directory -Force -Path "$StageDir\runtime\ffmpeg\bin" | Out-Null
Copy-Item "$ffmpegBin\ffmpeg.exe", "$ffmpegBin\ffprobe.exe" "$StageDir\runtime\ffmpeg\bin\" -Force

$gstBin = (Get-Command gst-launch-1.0.exe).Source | Split-Path
$gstRoot = Split-Path $gstBin
New-Item -ItemType Directory -Force -Path "$StageDir\runtime\gstreamer\bin", "$StageDir\runtime\gstreamer\lib\gstreamer-1.0" | Out-Null
Copy-Item "$gstBin\gst-launch-1.0.exe", "$gstBin\gst-inspect-1.0.exe", "$gstBin\*.dll" "$StageDir\runtime\gstreamer\bin\" -Force
$essentialPlugins = @("gstcoreelements.dll", "gstmultifile.dll", "gstrtsp.dll", "gsttypefindfunctions.dll", "gstmpegtsdemux.dll", "gstvideoparsersbad.dll", "gstrtspclientsink.dll", "gstrtp.dll", "gstrtpmanager.dll", "gstudp.dll", "gsttcp.dll", "gstapp.dll", "gstplayback.dll")
foreach ($p in $essentialPlugins) {
    $srcPlugin = Join-Path $gstRoot "lib\gstreamer-1.0\$p"
    if (Test-Path $srcPlugin) { Copy-Item $srcPlugin "$StageDir\runtime\gstreamer\lib\gstreamer-1.0\" -Force }
}

Write-Host "[4/5] Creating Portable ZIP Archive..." -ForegroundColor Cyan
$ZipPath = "$RepoRoot\dist\AvigilonSimulator-Portable-win64.zip"
if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }
Compress-Archive -Path "$StageDir\*" -DestinationPath $ZipPath -CompressionLevel Optimal

Write-Host "[5/5] Compiling Inno Setup Windows Service Installer (.exe)..." -ForegroundColor Cyan
$iscc = "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
if (-not (Test-Path $iscc)) { $iscc = (Get-Command ISCC.exe).Source }
& $iscc "$RepoRoot\build\installer.iss"

Write-Host "`n=== RELEASE ARTIFACTS READY ===" -ForegroundColor Green
Get-ChildItem "$RepoRoot\dist\AvigilonSimulator-*" | Select-Object Name, @{N="SizeMB";E={[math]::Round($_.Length/1MB,2)}}