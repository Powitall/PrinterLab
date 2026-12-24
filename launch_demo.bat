@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" app.py --demo
) else (
  where py >nul 2>nul
  if not errorlevel 1 (
    py -3 app.py --demo
  ) else (
    where python >nul 2>nul
    if not errorlevel 1 (
      python app.py --demo
    ) else (
      echo Python 3 was not found. Install Python and try again.
      pause
      exit /b 1
    )
  )
)
set "RC=%errorlevel%"
if not "%RC%"=="0" pause
exit /b %RC%
