@echo off
rem Creates a "GyraCore Primer Design" shortcut on the desktop (with the icon)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_gyracore.ps1" -CreateShortcut
