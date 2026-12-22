@echo off
rem Germes installer launcher (Windows)
title Germes - ustanovshchik agenta
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0wizard\germes-installer.ps1"
echo.
echo Rabota zavershena. Mozhno zakryt eto okno.
pause >nul
