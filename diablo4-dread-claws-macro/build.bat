@echo off
REM onedir build — fewer SmartScreen false positives than onefile unpackers.
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv
  if errorlevel 1 exit /b 1
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 exit /b 1

pyinstaller --noconfirm --clean --onedir --windowed ^
  --name "D4-DreadClaws-Macro" ^
  --version-file version_info.txt ^
  --add-data "evade_config.json;." ^
  --add-data "assets;assets" ^
  --hidden-import=pynput.keyboard._win32 ^
  --hidden-import=pynput._util.win32 ^
  --hidden-import=PIL ^
  --hidden-import=numpy ^
  macro_app.py
if errorlevel 1 exit /b 1

echo.
echo Launch: %~dp0dist\D4-DreadClaws-Macro\D4-DreadClaws-Macro.exe
endlocal
