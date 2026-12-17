@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
  echo Run setup.cmd to prepare the Python environment.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -c "import PyQt6.QtWidgets, PyQt6.QtSvg, markdown_it, yaml"
if errorlevel 1 (
  echo Missing packages. Run setup.cmd first.
  pause
  exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" -m skilltree %*
