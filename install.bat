@echo off
setlocal
cd /d "%~dp0"
set "TARGET=%USERPROFILE%\.claude\skills\chopscene"
set "PY=python"
%PY% -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>nul || set "PY=py -3"
%PY% -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>nul || (
  echo ChopScene needs Python 3.14. To get it, open a terminal and run: winget install Python.Python.3.14
  echo Then run this again.
  pause & exit /b 1
)
echo Copying the ChopScene skill to %TARGET%
robocopy "skills\chopscene" "%TARGET%" /MIR /XD __pycache__ /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 (echo The skill could not be copied. & pause & exit /b 1)
echo.
%PY% "%TARGET%\scripts\chopscene.py" setup
if not errorlevel 1 goto done
echo.
choice /m "Install this now"
if errorlevel 2 (echo Fine. Claude will offer it again the first time you use ChopScene. & goto done)
%PY% "%TARGET%\scripts\chopscene.py" setup --yes || (pause & exit /b 1)
:done
echo.
echo The skill is installed. Open Claude Code in any folder and type:  /chopscene
pause
