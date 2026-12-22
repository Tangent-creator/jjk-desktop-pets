@echo off
cd /d "%~dp0"
start "" /D "%~dp0sukuna_pet" pythonw main.py
timeout /t 1 /nobreak >nul
start "" /D "%~dp0gojo_pet" pythonw main.py
timeout /t 1 /nobreak >nul
start "" /D "%~dp0mahoraga_pet" pythonw main.py
