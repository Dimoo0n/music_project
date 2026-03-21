@echo off
REM =============================================================================
REM start_dev.bat — Запуск застосунку у dev-режимі (Windows)
REM Використання: docs\scripts\start_dev.bat
REM =============================================================================
setlocal enabledelayedexpansion

set APP_DIR=%~dp0..\..
set VENV_DIR=%APP_DIR%\.venv
set PYTHON=python
set PORT=8000
set LOG_LEVEL=info

echo.
echo === Dev Start: music_project ===
echo.

REM ── Перевірка Python ──────────────────────────────────────────────────────
where python >nul 2>&1 || (
    echo [ERROR] Python не знайдено. Встановіть Python 3.11+ з python.org
    pause & exit /b 1
)
for /f "tokens=2" %%v in ('python --version 2^>^&1') do echo [INFO]  Python: %%v

REM ── venv ──────────────────────────────────────────────────────────────────
if not exist "%VENV_DIR%\Scripts\activate.bat" (
    echo [INFO]  Створення venv...
    python -m venv "%VENV_DIR%"
)

call "%VENV_DIR%\Scripts\activate.bat"

REM ── .env ──────────────────────────────────────────────────────────────────
if not exist "%APP_DIR%\.env" (
    echo [WARN]  .env не знайдено. Створення з dev-значеннями...
    (
        echo DB_URL=sqlite+aiosqlite:///./db.sqlite3
        echo SECRET_KEY=dev-secret-key-change-in-production
    ) > "%APP_DIR%\.env"
)

REM ── Залежності ────────────────────────────────────────────────────────────
echo [STEP]  Перевірка залежностей...
pip install --quiet --upgrade pip
pip install --quiet -r "%APP_DIR%\requirements.txt"

REM ── Міграції ──────────────────────────────────────────────────────────────
echo [STEP]  Застосування міграцій...
cd /d "%APP_DIR%"
alembic upgrade head

REM ── Запуск ────────────────────────────────────────────────────────────────
echo.
echo   Застосунок:  http://127.0.0.1:%PORT%
echo   Swagger UI:  http://127.0.0.1:%PORT%/docs
echo   Hot reload:  увімкнено
echo   Зупинка:     Ctrl+C
echo.

uvicorn src.main:app ^
    --host 127.0.0.1 ^
    --port %PORT% ^
    --reload ^
    --reload-dir src ^
    --log-level %LOG_LEVEL%

endlocal
