@echo off
cd /d "%~dp0"
py -3 -m venv .venv || goto err
.venv\Scripts\python -m pip install --upgrade pip || goto err
.venv\Scripts\python -m pip install -r requirements.txt || goto err
.venv\Scripts\python nexus.py --make-icon || goto err
.venv\Scripts\pyinstaller --noconfirm --onefile --windowed --uac-admin --icon nexus.ico --name NEXUS-Windows-Setup nexus.py || goto err
echo Done: dist\NEXUS-Windows-Setup.exe
pause
exit /b 0
:err
echo Build failed
pause
exit /b 1
