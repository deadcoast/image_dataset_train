@echo off
setlocal
if "%~1"=="" (
    echo Drop an image folder onto train.cmd to prepare the images and train an SDXL LoRA.
    echo For options run dataset train --help.
    pause
    exit /b 2
)
dataset train --base-model "%~dp0models\NoobAI-XL-v1.1.safetensors" %*
set "result=%errorlevel%"
if "%~2"=="" if exist "%~f1\." pause
exit /b %result%
