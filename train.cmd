@echo off
setlocal
if "%~1"=="" (
    python "%~dp0scripts\trainime_home.py"
    if errorlevel 1 (
        echo Trainime needs Python 3.12 or newer with Tk and the installed dataset CLI.
        pause
        exit /b 1
    )
    exit /b 0
)
dataset train --base-model "%~dp0models\NoobAI-XL-v1.1.safetensors" %*
set "result=%errorlevel%"
if "%~2"=="" if exist "%~f1\." pause
exit /b %result%
