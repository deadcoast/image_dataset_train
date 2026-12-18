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
if "%~2"=="" if exist "%~f1\." (
    python "%~dp0scripts\trainime_home.py" "%~f1"
    exit /b
)
set "PYTHONPATH=%~dp0src"
if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" -m image_dataset_train train --base-model "%~dp0models\NoobAI-XL-v1.1.safetensors" %*
) else (
    dataset train --base-model "%~dp0models\NoobAI-XL-v1.1.safetensors" %*
)
set "result=%errorlevel%"
exit /b %result%
