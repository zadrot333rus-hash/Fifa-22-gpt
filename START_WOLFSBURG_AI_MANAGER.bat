@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
set "PYTHON_CMD="
where py >nul 2>&1
if not errorlevel 1 set "PYTHON_CMD=py -3"
if defined PYTHON_CMD goto check_python
where python >nul 2>&1
if not errorlevel 1 set "PYTHON_CMD=python"
if not defined PYTHON_CMD goto no_python
:check_python
%PYTHON_CMD% -c "import sys, tkinter; sys.exit(0 if sys.version_info >= (3,10) else 2)" >nul 2>&1
if errorlevel 1 goto bad_python
%PYTHON_CMD% manager_app.py
if errorlevel 1 goto app_error
goto done
:no_python
echo Python 3 was not found.
echo Install Python 3.10 or newer from python.org.
echo During setup, enable "Add Python to PATH" and include Tcl/Tk.
pause
goto done
:bad_python
echo Python was found, but Python 3.10+ or Tkinter is missing.
echo Reinstall Python 3.10+ and include Tcl/Tk.
pause
goto done
:app_error
echo The assistant closed with an error.
echo Check the Python message above. If needed, run DIAGNOSE_PYTHON.bat.
pause
:done
endlocal
