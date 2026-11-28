@echo off
setlocal
cd /d "%~dp0"
python -m pip install -r requirements.txt
if errorlevel 1 exit /b 1
python -m pytest -q
if errorlevel 1 exit /b 1
python -m PyInstaller --noconfirm --clean --onefile --windowed --uac-admin --name PhysicalDiskMonitor --paths . --collect-all customtkinter --hidden-import win32timezone --hidden-import pythoncom --hidden-import win32com.client src/main.py
if errorlevel 1 exit /b 1
echo Built dist\PhysicalDiskMonitor.exe
