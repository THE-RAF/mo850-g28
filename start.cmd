@echo off
rem Double-click to open the dashboard. The first time, it creates .venv and installs the requirements.
rem Closing this window stops the dashboard.
cd /d "%~dp0"
title Painel MO850 G28

if not exist ".venv\Scripts\python.exe" (
    echo Primeira vez: criando o ambiente Python em .venv ...
    where py >nul 2>nul && (py -3 -m venv .venv) || (python -m venv .venv)
    if not exist ".venv\Scripts\python.exe" (
        echo.
        echo Nao achei o Python. Instale o Python 3.10+ em https://www.python.org e rode de novo.
        pause
        exit /b 1
    )
)

".venv\Scripts\python.exe" -c "import fastapi, uvicorn, anthropic" 2>nul || (
    echo Instalando as dependencias ...
    ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt || (
        echo.
        echo A instalacao falhou. Veja a mensagem acima.
        pause
        exit /b 1
    )
)

echo Abrindo o painel no navegador. Feche esta janela para parar.
".venv\Scripts\python.exe" -m dashboard %*
if errorlevel 1 pause
