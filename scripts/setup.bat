@echo off
setlocal
pushd "%~dp0.." || exit /b 1
where uv >nul 2>nul
if errorlevel 1 (
    echo Error: uv is required. Install it from https://docs.astral.sh/uv/getting-started/installation/.
    popd
    exit /b 1
)

echo Resolving required Windows system dependencies...
where vcruntime140.dll >nul 2>nul
if errorlevel 1 (
    where winget >nul 2>nul
    if errorlevel 1 (
        echo Error: Microsoft Visual C++ 2015-2022 Redistributable is required by the locked RapidFuzz package.
        echo Install it from https://aka.ms/vs/17/release/vc_redist.x64.exe
        popd
        exit /b 1
    )
    winget install --id Microsoft.VCRedist.2015+.x64 --exact --accept-package-agreements --accept-source-agreements
    if errorlevel 1 (
        echo Error: failed to install the Microsoft Visual C++ Redistributable.
        popd
        exit /b 1
    )
)

where ffmpeg >nul 2>nul
if errorlevel 1 (
    where winget >nul 2>nul
    if errorlevel 1 (
        echo Error: FFmpeg is required. Install it with "winget install Gyan.FFmpeg".
        popd
        exit /b 1
    )
    winget install --id Gyan.FFmpeg --exact --accept-package-agreements --accept-source-agreements
    if errorlevel 1 (
        echo Error: failed to install FFmpeg.
        popd
        exit /b 1
    )
    echo If FFmpeg is not recognized in this terminal, reopen it to refresh PATH.
)

uv sync
set "EXIT_CODE=%ERRORLEVEL%"
popd
exit /b %EXIT_CODE%
