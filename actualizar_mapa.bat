@echo off
chcp 65001 >nul
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (
    py agregar_fraccion.py
) else (
    where python >nul 2>nul
    if %errorlevel%==0 (
        python agregar_fraccion.py
    ) else (
        echo [ERROR] No se encontro Python instalado en esta PC.
        echo Descargalo gratis desde https://www.python.org/downloads/
        echo y marca la casilla "Add Python to PATH" al instalar.
    )
)

echo.
pause
