@echo off
cd /d "%~dp0"
py -m pip install -r requirements.txt
py baixar.py
py verificar.py
pause
