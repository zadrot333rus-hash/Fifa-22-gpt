@echo off
setlocal
cd /d "%~dp0"
echo === Python diagnostic ===
where py
if not errorlevel 1 goto use_py
where python
if errorlevel 1 goto missing
python --version
python -c "import sys, tkinter; print('Executable:',sys.executable); print('Tkinter: OK'); print('Version:',sys.version)"
goto finish
:use_py
py -3 --version
py -3 -c "import sys, tkinter; print('Executable:',sys.executable); print('Tkinter: OK'); print('Version:',sys.version)"
goto finish
:missing
echo Python launcher was not found.
:finish
echo.
echo If Tkinter import fails, reinstall Python and include Tcl/Tk.
pause
endlocal
