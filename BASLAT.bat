@echo off
chcp 65001 >nul 2>&1
set PYTHONUTF8=1
cd /d "%~dp0"
if not exist "%~dp0baslat.py" (
  echo.
  echo   Bu dosya zip'in icinden acilmis, bu yuzden calisamaz.
  echo   Zip dosyasina sag tiklayin, "Tumunu ayikla" deyin,
  echo   sonra cikan klasordeki BASLAT.bat dosyasini acin.
  goto son
)
py -3 --version >nul 2>&1
if not errorlevel 1 (
  py -3 baslat.py
  goto son
)
python --version >nul 2>&1
if not errorlevel 1 (
  python baslat.py
  goto son
)
echo.
echo   Python bulunamadi. Su adresten kurun: https://www.python.org/downloads/
echo   Kurulumda "Add python.exe to PATH" kutusunu isaretleyin, sonra bu dosyayi yeniden acin.
:son
echo.
pause
