@echo off
rem Makes a Python environment in this folder and downloads numpy, scipy, pyproj, Pillow from pypi.org.
cd /d "%~dp0"
echo This downloads 4 Python packages from pypi.org into "%~dp0venv". Nothing else on this computer is changed.
where py >nul 2>nul && (py -3 -m venv venv) || (python -m venv venv)
if not exist venv\Scripts\python.exe (echo Python 3.10 or later, 64-bit, was not found. Install it from python.org and run this again.& pause & exit /b 1)
venv\Scripts\python.exe -m pip install --disable-pip-version-check -r tool\requirements.txt || (echo Download failed. Check the internet connection.& pause & exit /b 1)
echo.
echo Finished. Next: venv\Scripts\python.exe tool\post_qc.py check --project "your job folder"
