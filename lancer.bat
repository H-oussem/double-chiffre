@echo off
rem Double-cliquer pour ouvrir Double Chiffre dans le navigateur.
cd /d "%~dp0"
set PY=python
if exist .venv\Scripts\python.exe set PY=.venv\Scripts\python.exe
%PY% -m doublechiffre
pause
