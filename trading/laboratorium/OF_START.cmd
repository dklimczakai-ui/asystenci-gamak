@echo off
chcp 65001 >nul
cd /d "%~dp0"
start "OF archiwum" /min python -B of_archiwum.py --od 2025-11-11 --do 2026-11-10
