@echo off
setlocal
cd /d "%~dp0"

rem Usage: build_windows.bat [version]      e.g.  build_windows.bat 1.0.1
set "VERSION=%~1"
if "%VERSION%"=="" set "VERSION=1.1.0"
rem Python that is bundled for computers that have none (needs an "embeddable package" release).
set "PYVER=3.12.8"

echo.
echo === PyIDE %VERSION% ===

where python >nul 2>nul
if errorlevel 1 goto nopython

echo.
echo [1/4] Installing PyInstaller...
python -m pip install --upgrade pip pyinstaller
if errorlevel 1 goto fail

echo.
echo [2/4] Building PyIDE.exe...
if exist build_tmp rmdir /s /q build_tmp
mkdir build_tmp
set "REPO="
for /f "delims=" %%R in ('git config --get remote.origin.url 2^>nul') do set "REPO=%%R"
python tools\stamp.py pyide.py build_tmp\pyide.py %VERSION% "%REPO%"
if errorlevel 1 goto fail
python -m PyInstaller --noconsole --onedir --clean --noconfirm --name PyIDE --icon assets\pyide.ico build_tmp\pyide.py
if errorlevel 1 goto fail

echo.
echo [3/4] Adding a bundled Python for computers that have none...
set "EMBED=%TEMP%\python-%PYVER%-embed-amd64.zip"
powershell -NoProfile -Command "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; Invoke-WebRequest 'https://www.python.org/ftp/python/%PYVER%/python-%PYVER%-embed-amd64.zip' -OutFile '%EMBED%'; if (Test-Path 'dist\PyIDE\python') { Remove-Item -Recurse -Force 'dist\PyIDE\python' }; Expand-Archive -Force '%EMBED%' 'dist\PyIDE\python'; Remove-Item 'dist\PyIDE\python\python*._pth'"
if errorlevel 1 goto fail

echo.
echo [4/4] Building the installer...
set "ISCC="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
rem Not in a standard folder? Ask PATH and the Windows uninstall registry.
if "%ISCC%"=="" for /f "delims=" %%I in ('where ISCC 2^>nul') do set "ISCC=%%I"
for %%K in ("HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall" "HKLM\Software\Microsoft\Windows\CurrentVersion\Uninstall" "HKLM\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall") do if "%ISCC%"=="" for /f "tokens=2,*" %%A in ('reg query "%%~K\Inno Setup 6_is1" /v InstallLocation 2^>nul') do if exist "%%B\ISCC.exe" set "ISCC=%%B\ISCC.exe"
if not "%ISCC%"=="" echo Using Inno Setup: %ISCC%
if "%ISCC%"=="" goto noinno
"%ISCC%" /DAppVersion=%VERSION% installer\pyide.iss
if errorlevel 1 goto fail

echo.
echo Done. Your installer is: installer\Output\PyIDE-Setup-%VERSION%.exe
explorer installer\Output
goto end

:noinno
echo.
echo The app is built: dist\PyIDE\PyIDE.exe  (keep the whole PyIDE folder together).
echo Inno Setup was not found, so no Setup.exe was made.
echo Or open installer\pyide.iss in Inno Setup and press Compile (F9).
echo To make it: install Inno Setup 6 (free, https://jrsoftware.org/isdl.php) and run this file again.
explorer dist\PyIDE
goto end

:nopython
echo.
echo Python was not found. Install Python 3.8 or newer from https://www.python.org/downloads/
echo and tick "Add python.exe to PATH" in the installer, then run this file again.
goto end

:fail
echo.
echo The build failed. Read the messages above to see which step went wrong.

:end
echo.
pause
