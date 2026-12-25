@echo off
rem Jartin's Leveling Guide: sends the data codes the guide left in its saved file to the guide's author.
rem What is sent, and what is not, is written at the top of upload.ps1 and in README.txt, both in this folder.
title Jartin's Leveling Guide - send my data
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0upload.ps1" %*
if /i "%~1"=="-Auto" exit /b %errorlevel%
echo.
pause
