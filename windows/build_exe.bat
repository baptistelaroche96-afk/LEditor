@echo off
rem Fabrique "dist\L Editor.exe" (a lancer sous Windows, avec Python 3 installe).
cd /d "%~dp0.."
py -m pip install pyinstaller || exit /b 1
py -m PyInstaller --noconfirm --clean --onefile --windowed --name "L Editor" ^
  --icon "%CD%\windows\icone.ico" --add-data "%CD%\src\index.html;." ^
  --specpath build src\server.py || exit /b 1
echo OK : dist\L Editor.exe
