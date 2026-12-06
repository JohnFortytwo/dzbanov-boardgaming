@echo off
REM Build Windows app folder (onedir) for Dread Claws Warlock macro.
REM Prefer onedir over onefile: fewer false SmartScreen hits from temp unpackers.
REM Unsigned builds can still show SmartScreen — see README (More info → Run anyway).

setlocal
cd /d "%~dp0"

echo [1/3] Creating venv (if missing)...
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv
  if errorlevel 1 (
    echo Failed to create venv. Is Python on PATH?
    exit /b 1
  )
)

echo [2/3] Installing dependencies...
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
  echo pip install failed.
  exit /b 1
)

echo [3/3] PyInstaller onedir windowed build...
pyinstaller --noconfirm --clean --onedir --windowed ^
  --name "D4-DreadClaws-Macro" ^
  --version-file version_info.txt ^
  --hidden-import=pynput.keyboard._win32 ^
  --hidden-import=pynput._util.win32 ^
  macro_app.py
if errorlevel 1 (
  echo PyInstaller failed.
  exit /b 1
)

echo.
echo Done. Launch:
echo   %~dp0dist\D4-DreadClaws-Macro\D4-DreadClaws-Macro.exe
echo Keep the whole folder together (onedir). No Python needed for the end user.
endlocal
