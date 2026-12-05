@echo off
setlocal
pushd "%~dp0"

echo ==================================================
echo  Face Recognition Attendance System - Setup
echo ==================================================
echo.

where uv >nul 2>&1
if errorlevel 1 (
    echo [ERROR] 'uv' was not found on your PATH.
    echo Please install uv first by running this in PowerShell:
    echo   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    echo Then restart your terminal and run setup.bat again.
    popd
    exit /b 1
)

echo [1/2] Installing Python dependencies with uv...
uv sync
if errorlevel 1 (
    echo [ERROR] 'uv sync' failed. Please check the output above.
    popd
    exit /b 1
)

echo.
echo [2/2] Preparing local folders and downloading OpenCV Zoo models...
uv run python models_helper.py
if errorlevel 1 (
    echo [ERROR] Failed to download or verify models. Check your internet connection and try again.
    popd
    exit /b 1
)

echo.
echo Setup complete!
echo Launch the desktop GUI with:
echo   uv run python app.py
echo.
popd
exit /b 0
