@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv
  if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
echo Ready. Open SkillTree.cmd to launch the editor.
exit /b 0
:fail
echo Setup failed. Check Python 3.11+ and the pip output above.
pause
exit /b 1
