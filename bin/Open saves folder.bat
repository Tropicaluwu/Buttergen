@echo off
rem opens the folder where Buttergen.exe keeps your Clans (and makes it if it isn't there yet).
rem The dev app and the stable app each have their own, like scripts/housekeeping/datadir.py
set "SAVES=%LocalAppData%\Buttergen\Buttergen Stable\saves"
findstr /r /c:"^update_channel *= *dev" "%~dp0_internal\version.ini" >nul 2>&1 && set "SAVES=%LocalAppData%\Buttergen\Buttergen\saves"
if not exist "%SAVES%" mkdir "%SAVES%"
start "" "%SAVES%"
