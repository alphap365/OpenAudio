@echo off
setlocal
pushd "%~dp0.." || exit /b 1
where uv >nul 2>nul
if errorlevel 1 (
    echo Error: uv is required. Install it from https://docs.astral.sh/uv/getting-started/installation/.
    popd
    exit /b 1
)

echo Checking Visual C++ runtime...
where vcruntime140.dll >nul 2>nul
if errorlevel 1 (
    where winget >nul 2>nul
    if errorlevel 1 (
        echo Error: install the Microsoft Visual C++ 2015-2022 Redistributable from https://aka.ms/vs/17/release/vc_redist.x64.exe
        popd
        exit /b 1
    )
    echo Installing Microsoft Visual C++ Runtime...
    winget install --id Microsoft.VCRedist.2015+.x64 --exact --accept-package-agreements --accept-source-agreements
    if errorlevel 1 (
        echo Error: failed to install the Microsoft Visual C++ Redistributable.
        popd
        exit /b 1
    )
)

echo Checking C++ Build Tools...
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "VCTOOLS_PATH="
if exist "%VSWHERE%" (
    for /f "usebackq tokens=*" %%I in (`"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VCTOOLS_PATH=%%I"
)
if not defined VCTOOLS_PATH (
    where winget >nul 2>nul
    if errorlevel 1 (
        echo Error: install Microsoft C++ Build Tools with the C++ workload.
        popd
        exit /b 1
    )
    echo Installing Microsoft C++ Build Tools...
    winget install --id Microsoft.VisualStudio.2022.BuildTools --exact --force --override "--wait --quiet --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended" --accept-package-agreements --accept-source-agreements
    if errorlevel 1 (
        echo Error: failed to install Microsoft C++ Build Tools.
        popd
        exit /b 1
    )
)

echo Checking FFmpeg...
where ffmpeg >nul 2>nul
if errorlevel 1 (
    where winget >nul 2>nul
    if errorlevel 1 (
        echo Error: FFmpeg is required. Install it with "winget install Gyan.FFmpeg".
        popd
        exit /b 1
    )
    echo Installing FFmpeg...
    winget install --id Gyan.FFmpeg --exact --accept-package-agreements --accept-source-agreements
    if errorlevel 1 (
        echo Error: failed to install FFmpeg.
        popd
        exit /b 1
    )
    echo If FFmpeg is not recognized in this terminal, reopen it to refresh PATH.
)

echo Checking VLC...
if exist "%ProgramFiles%\VideoLAN\VLC\vlc.exe" goto vlc_ready
if defined ProgramFiles(x86) if exist "%ProgramFiles(x86)%\VideoLAN\VLC\vlc.exe" goto vlc_ready
where vlc.exe >nul 2>nul
if not errorlevel 1 goto vlc_ready
where winget >nul 2>nul
if errorlevel 1 (
    echo Error: VLC is required. Install it with "winget install VideoLAN.VLC".
    popd
    exit /b 1
)
echo Installing VLC...
winget install --id VideoLAN.VLC --exact --accept-package-agreements --accept-source-agreements
if errorlevel 1 (
    echo Error: failed to install VLC.
    popd
    exit /b 1
)
:vlc_ready

echo Installing Python dependencies...
uv sync
set "EXIT_CODE=%ERRORLEVEL%"
popd
exit /b %EXIT_CODE%
