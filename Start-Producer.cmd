@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m producer
) else (
    where py >nul 2>nul
    if errorlevel 1 (
        python -m producer
    ) else (
        py -3 -m producer
    )
)
if errorlevel 1 pause
