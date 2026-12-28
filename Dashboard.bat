@echo off
cd /d "%~dp0"
python ozb_alert.py dashboard || pause
