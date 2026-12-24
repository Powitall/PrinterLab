@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"
set "PRINTER_HOST="
set /p "PRINTER_HOST=Enter your printer IP address: "
if not defined PRINTER_HOST (
  echo A printer address is required.
  pause
  exit /b 1
)
if exist ".venv\Scripts\python.exe" goto venv
where py >nul 2>nul
if not errorlevel 1 goto py
where python >nul 2>nul
if not errorlevel 1 goto python
echo Python 3 was not found. Install Python and try again.
pause
exit /b 1
:venv
".venv\Scripts\python.exe" -c "import paramiko" >nul 2>nul
if errorlevel 1 goto dep
".venv\Scripts\python.exe" -c "import os,sys,runpy; sys.argv=['app.py','--live','--host='+os.environ['PRINTER_HOST']]; runpy.run_path('app.py',run_name='__main__')"
goto done
:py
py -3 -c "import paramiko" >nul 2>nul
if errorlevel 1 goto dep
py -3 -c "import os,sys,runpy; sys.argv=['app.py','--live','--host='+os.environ['PRINTER_HOST']]; runpy.run_path('app.py',run_name='__main__')"
goto done
:python
python -c "import paramiko" >nul 2>nul
if errorlevel 1 goto dep
python -c "import os,sys,runpy; sys.argv=['app.py','--live','--host='+os.environ['PRINTER_HOST']]; runpy.run_path('app.py',run_name='__main__')"
goto done
:dep
echo Paramiko is missing from this Python environment.
echo Follow the setup in README.md to install the local requirements.
echo No packages have been installed automatically.
pause
exit /b 1
:done
set "RC=%errorlevel%"
if not "%RC%"=="0" pause
exit /b %RC%
