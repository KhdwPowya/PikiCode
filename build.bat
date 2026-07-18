@echo off
REM Build pikicode.exe on Windows.
REM Requires Python 3.9+ installed and on PATH.

echo Installing dependencies...
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller

echo Building the executable...
pyinstaller --onefile --name pikicode run.py

echo.
echo Done! Your executable is here:  dist\pikicode.exe
pause
