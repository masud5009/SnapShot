@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo ============================================
echo   SnapShot - Build EXE and Installer
echo ============================================

if not exist "venv\Scripts\activate.bat" (
    echo.
    echo ERROR: Virtual environment not found at "venv\Scripts\activate.bat".
    echo Please create the venv and install requirements.txt first.
    pause
    exit /b 1
)

call "venv\Scripts\activate.bat"
if errorlevel 1 (
    echo.
    echo ERROR: Failed to activate virtual environment.
    pause
    exit /b 1
)

echo.
echo [1/4] Closing any running SnapShot.exe instance...
taskkill /IM SnapShot.exe /F >nul 2>&1

echo.
echo [2/4] Building SnapShot.exe with PyInstaller...
pyinstaller --clean --noconfirm snapshot.spec
if errorlevel 1 (
    echo.
    echo ERROR: PyInstaller build failed ^(exit code %errorlevel%^).
    pause
    exit /b 1
)

echo.
echo [3/4] Locating Inno Setup Compiler (ISCC.exe)...
set "ISCC="
for /f "delims=" %%I in ('where ISCC.exe 2^>nul') do (
    set "ISCC=%%I"
    goto :found_iscc
)
for %%P in (
    "%ProgramFiles%\Inno Setup 7\ISCC.exe"
    "%ProgramFiles(x86)%\Inno Setup 7\ISCC.exe"
    "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
    "%ProgramFiles%\Inno Setup 6\ISCC.exe"
    "%LocalAppData%\Programs\Inno Setup 7\ISCC.exe"
    "%LocalAppData%\Programs\Inno Setup 6\ISCC.exe"
) do (
    if exist "%%~P" (
        set "ISCC=%%~P"
        goto :found_iscc
    )
)

:found_iscc
if not defined ISCC (
    echo.
    echo ERROR: ISCC.exe ^(Inno Setup 6/7^) was not found.
    echo Install Inno Setup from https://jrsoftware.org/isdl.php and try again.
    pause
    exit /b 1
)
echo Found: "%ISCC%"

echo.
echo [4/4] Compiling installer with ISCC.exe...
"%ISCC%" "installer\snapshot.iss"
if errorlevel 1 (
    echo.
    echo ERROR: Inno Setup compilation failed ^(exit code %errorlevel%^).
    pause
    exit /b 1
)

set "SETUP_EXE=installer\Output\SnapShot-Setup-1.0.0.exe"
if not exist "%SETUP_EXE%" (
    echo.
    echo ERROR: Expected installer not found at "%SETUP_EXE%".
    pause
    exit /b 1
)

echo.
echo ============================================
echo   BUILD SUCCEEDED
echo ============================================
echo Installer: %SETUP_EXE%
echo.
echo SHA256:
powershell -NoProfile -Command "(Get-FileHash -LiteralPath '%SETUP_EXE%' -Algorithm SHA256).Hash"
if errorlevel 1 (
    echo.
    echo ERROR: Failed to compute SHA256 hash.
    pause
    exit /b 1
)
echo.
pause
exit /b 0
