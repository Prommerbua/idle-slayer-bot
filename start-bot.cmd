@echo off
rem Starts Idle Slayer Bot with its window. Double-click this file, or run it from a terminal.
rem It runs from this folder, so config.toml, state.json and logs\ are the ones next to it.
cd /d "%~dp0"

where uv >nul 2>nul
if errorlevel 1 (
    echo uv was not found. Install it from https://docs.astral.sh/uv/ and try again.
    pause
    exit /b 1
)

rem uv run installs or updates the dependencies from uv.lock first, then starts the bot.
uv run python -m idle_runner %*
if errorlevel 1 (
    echo.
    echo The bot stopped with an error. The details are in logs\idle_runner.log.
    pause
)
