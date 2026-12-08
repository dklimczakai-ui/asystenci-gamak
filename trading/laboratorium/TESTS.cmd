@echo off
cd /d "%~dp0"
python -B -X utf8 -m unittest -v test_lab
pause
