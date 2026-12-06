@echo off
REM Build clickable Windows .exe for Dread Claws Warlock macro.
REM Run this on Windows (Python 3.11+ recommended).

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

echo [3/3] PyInstaller one-file windowed build...
pyinstaller --noconfirm --clean --onefile --windowed ^
  --name "D4-DreadClaws-Macro" ^
  --hidden-import=pynput.keyboard._win32 ^
  --hidden-import=pynput._util.win32 ^
  macro_app.py
if errorlevel 1 (
  echo PyInstaller failed.
  exit /b 1
)

echo.
echo Done. EXE:
echo   %~dp0dist\D4-DreadClaws-Macro.exe
echo Double-click that file. No Python needed for the end user.
endlocal
