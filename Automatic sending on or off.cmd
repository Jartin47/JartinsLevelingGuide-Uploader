@echo off
rem Jartin's Leveling Guide: asks whether to send new data each time you sign in to Windows, and sets that.
title Jartin's Leveling Guide - automatic sending
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0upload.ps1" -Setup
echo.
pause
