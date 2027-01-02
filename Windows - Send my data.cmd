@echo off
rem Jartin's Leveling Guide: sends the data codes the guide left in its saved file to the guide's author.
rem What is sent, and what is not, is written at the top of upload.ps1 and in README.txt, both in this folder.
title Jartin's Leveling Guide - send my data
setlocal
rem (2 tells upload.ps1 that a start file by its new name started it: those up to version 1.4.1 say 1)
set "JLG_LAUNCHER=2"
if exist "%~dp0upload.ps1" goto run
if /i "%~1"=="-Auto" exit /b 2
echo This file cannot work alone: upload.ps1 has to be beside it. Nothing was sent.
echo If you opened the zip and started this inside it: close this window, right-click the zip, choose
echo "Extract All", and start "Windows - Send my data.cmd" in the folder that makes.
echo.
pause
exit /b 2
:run
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0upload.ps1" %*
if /i "%~1"=="-Auto" exit /b %errorlevel%
echo.
pause
