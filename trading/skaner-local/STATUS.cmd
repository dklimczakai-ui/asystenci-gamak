@echo off
chcp 65001 >nul
cd /d "%~dp0"
python -B run_local.py --status
pause
