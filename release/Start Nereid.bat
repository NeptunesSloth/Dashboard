@echo off
rem Start Nereid: double-click this file.
rem Nereid runs on the Python in this folder (python\python.exe, with the packages it needs already in
rem python\site-packages): nothing is installed, no Python on the PC is used, and no internet is needed.
rem Only when that Python is missing or does not start is a Python installed on the PC used instead: the
rem first start then makes a Python environment (.venv) in this folder and installs the packages from the
rem wheels folder, also with no internet. The first line printed says which of the two is in use.
rem Progress is kept in %LOCALAPPDATA%\Nereid, outside this folder, so a
rem newer copy unzipped over this one or beside it goes on with the same progress.
rem (Kept in the repository as release\Start Nereid.bat; scripts\build_release.py fills in the Python
rem versions and writes it with Windows line endings. No parenthesised blocks below: a path with brackets
rem in it, such as "Nereid (1)", would end one early.)

setlocal EnableExtensions DisableDelayedExpansion
set "HERE=%~dp0"
title Nereid
cd /d "%HERE%"

set "OWN_PY=%HERE%python\python.exe"
set "VENV=%HERE%.venv"
set "VENV_PY=%HERE%.venv\Scripts\python.exe"
set "STAMP=%HERE%.venv\nereid-requirements.txt"
rem The Python versions the wheels folder has packages for: newest first, and in words.
set "COVERED=@PYTHONS@"
set "COVERED_TEXT=@PYTHONS_TEXT@"
set "CARRY="

rem Started from inside the zip, Windows copies out this one file and nothing beside it.
if not exist "%HERE%nereid\__main__.py" goto not_unzipped
if not exist "%HERE%wheels\" goto not_unzipped
if not exist "%HERE%launch.py" goto not_unzipped

rem Where progress is kept: NEREID_FILE (or the older SECT_ACADEMY_FILE) if you have set one, else here.
if defined NEREID_FILE goto save_chosen
if defined SECT_ACADEMY_FILE goto save_chosen
set "DATA=%LOCALAPPDATA%"
if not defined DATA set "DATA=%USERPROFILE%\AppData\Local"
if not exist "%DATA%\Nereid\" mkdir "%DATA%\Nereid"
set "NEREID_FILE=%DATA%\Nereid\nereid_state.json"
set "CARRY=--carry-over"
:save_chosen

rem The Python in this folder first: used when it starts and finds the packages the app imports (a check
rem of about a second). The check's exit code is tested both ways: a program that Windows could not load
rem ends with a negative one, and "if errorlevel 1" alone does not see those.
if not exist "%OWN_PY%" goto own_missing
"%OWN_PY%" -c "import fastapi, pydantic, uvicorn, yaml" <nul >nul 2>nul
if errorlevel 1 goto own_failed
if not errorlevel 0 goto own_failed
echo Nereid is using the Python in this folder (python\python.exe, Python @PYTHON_BUNDLED@). Nothing installed on this PC is needed.
"%OWN_PY%" "%HERE%launch.py" %CARRY%
if errorlevel 1 goto stopped
endlocal
exit /b 0

:own_missing
echo Nereid's own Python (the python folder) is not in this folder, so it falls back on a Python installed on this PC.
goto fallback

:own_failed
echo Nereid's own Python (python\python.exe) did not start, so it falls back on a Python installed on this PC. What its own said:
"%OWN_PY%" -c "import fastapi, pydantic, uvicorn, yaml" <nul
echo.
goto fallback

:fallback
rem From here on, as before there was a Python in this folder: one installed on the PC, .venv, the wheels.
rem Set up already? Then start, after a reinstall if requirements.txt changed (a newer copy unzipped over this one).
if not exist "%VENV_PY%" goto setup
"%VENV_PY%" -c "import sys" <nul >nul 2>nul
if errorlevel 1 goto rebuild
fc /b "%HERE%requirements.txt" "%STAMP%" >nul 2>nul
if errorlevel 1 goto install
goto run

:rebuild
echo The Python this copy of Nereid was set up with is no longer on this PC. Setting it up again...
rmdir /s /q "%VENV%"
goto setup

:setup
rem Find Python 3.11 or newer, one the wheels cover first. Never let the Python install manager
rem download a version on its own, or wait for an answer.
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"
set "PY="
for %%V in (%COVERED%) do call :try_python py -%%V
if not defined PY call :try_python py -3
if not defined PY call :try_python python
if not defined PY goto no_python
echo Setting up Nereid for its first start. This takes a minute or two and needs no internet.
%PY% -m venv "%VENV%" <nul
if errorlevel 1 goto venv_failed
if not exist "%VENV_PY%" goto venv_failed

:install
echo Installing the packages Nereid needs from the wheels folder...
"%VENV_PY%" -m pip install --disable-pip-version-check --no-input -q --no-index --find-links "%HERE%wheels" -r "%HERE%requirements.txt" >"%VENV%\nereid-install.log" 2>&1
if errorlevel 1 goto install_online
copy /y "%HERE%requirements.txt" "%STAMP%" >nul
goto run

:install_online
echo The packages in this download are for Python %COVERED_TEXT%, and they did not fit the Python on this PC.
echo Trying to download them instead (this once, it needs the internet)...
"%VENV_PY%" -m pip install --disable-pip-version-check --no-input -q --find-links "%HERE%wheels" -r "%HERE%requirements.txt"
if errorlevel 1 goto install_failed
copy /y "%HERE%requirements.txt" "%STAMP%" >nul
goto run

:run
"%VENV_PY%" "%HERE%launch.py" %CARRY%
if errorlevel 1 goto stopped
endlocal
exit /b 0

:try_python
rem Sets PY to the command given if it runs a 64-bit Python 3.11 or newer.
if defined PY exit /b 0
%* -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) and sys.maxsize > 2**32 else 1)" <nul >nul 2>nul
if errorlevel 1 exit /b 0
set "PY=%*"
exit /b 0

:not_unzipped
echo Nereid has to be unzipped before it can start.
echo Right-click the zip file, choose "Extract All...", then open the folder it makes
echo and double-click "Start Nereid" in it.
echo.
pause
exit /b 1

:no_python
echo But this PC has no Python installed, so Nereid cannot start. The quickest way to put it right:
echo unzip the Nereid download again into a new folder and start it from there. That brings its own Python back.
echo.
echo Or install Python (once):
echo   1. Go to https://www.python.org/downloads/windows/
echo   2. Download the "Windows installer (64-bit)" of Python @PYTHON_BEST@ (versions %COVERED_TEXT% all work).
echo   3. Run it, tick "Add python.exe to PATH" at the bottom of its first screen, then click "Install Now".
echo   4. Double-click "Start Nereid" again.
echo.
pause
exit /b 1

:venv_failed
echo Could not make the Python environment in "%VENV%".
echo Check that this folder is not read-only, or move it to your Documents folder and try again.
echo.
pause
exit /b 1

:install_failed
echo Could not install the packages Nereid needs.
echo The details of the first try are in "%VENV%\nereid-install.log".
echo Install Python @PYTHON_BEST@ from https://www.python.org/downloads/windows/ (tick "Add python.exe to PATH"),
echo delete the .venv folder in this folder, and double-click "Start Nereid" again.
echo.
pause
exit /b 1

:stopped
echo.
echo Nereid stopped because of the problem shown above.
pause
exit /b 1
