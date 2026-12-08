@echo off
chcp 65001 >nul
cd /d "%~dp0"
python -B of_archiwum.py --status
powershell -NoProfile -Command "Get-Content data\of\postep.log -Tail 8"
pause
