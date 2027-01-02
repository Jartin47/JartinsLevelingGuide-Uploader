@echo off
rem Jartin's Leveling Guide: asks whether to send new data by itself after you play, and whether to send numbers from
rem the combat log too, and sets both. A no ends what is running in the background at once.
title Jartin's Leveling Guide - automatic sending
setlocal
rem (2 tells upload.ps1 that a start file by its new name started it: those up to version 1.4.1 say 1)
set "JLG_LAUNCHER=2"
if exist "%~dp0upload.ps1" goto run
echo This file cannot work alone: upload.ps1 has to be beside it. Nothing was changed.
echo If you opened the zip and started this inside it: close this window, right-click the zip, choose
echo "Extract All", and start this file in the folder that makes.
goto end
:run
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0upload.ps1" -Setup
:end
echo.
pause
