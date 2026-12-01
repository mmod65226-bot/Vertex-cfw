@echo off
py -m pip install -r requirements.txt
py -m PyInstaller --noconfirm --onefile --windowed --name "VERTEX CFW" app.py
echo.
echo EXE created in dist folder.
pause
