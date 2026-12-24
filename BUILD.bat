@echo off
cd /d "%~dp0"
py -m pip install PySide6 pyinstaller || goto err
py test_core.py || goto err
py app.py --smoke || goto err
py -m PyInstaller --noconfirm --clean --windowed --name Inventar_App app.py || goto err
copy README.txt dist\Inventar_App\
echo GATA: dist\Inventar_App\Inventar_App.exe
pause
exit /b
:err
echo EROARE - vezi mesajul de mai sus.
pause
