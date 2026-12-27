@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist "otkrytka.pyw" goto nofile
set "PY=py"
where py >nul 2>nul || set "PY=python"
%PY% --version >nul 2>nul || goto nopython
echo Собираю программу, это займет пару минут...
%PY% -m pip install --upgrade pyinstaller || goto fail
%PY% -m PyInstaller --noconfirm --onefile --windowed --name Otkrytka --icon "%~dp0icon.ico" --distpath "%~dp0." --workpath "%TEMP%\new_year_card_build" --specpath "%TEMP%\new_year_card_build" "%~dp0otkrytka.pyw" || goto fail
echo.
echo Готово! Рядом появился файл Otkrytka.exe
pause
exit /b 0
:nofile
echo Файл otkrytka.pyw должен лежать в этой же папке.
pause
exit /b 1
:nopython
echo Не нашел Python на этом компьютере.
pause
exit /b 1
:fail
echo Не получилось собрать. Текст ошибки выше.
pause
exit /b 1
