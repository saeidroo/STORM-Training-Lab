@echo off
setlocal EnableExtensions
chcp 65001 >nul

rem STORM Training Lab - Stage 1: read-only preflight only.
rem No training starts until the Radar replay adapter and resume tests pass.
set "LAB_ROOT=%~dp0"
set "BYBIT_DB=%~1"
set "APP_ROOT=%~2"
set "RADAR_DB=%~3"

if not defined BYBIT_DB set "BYBIT_DB=C:\TradingAI\output\storm_top100_bybit_only.sqlite3"
if not defined APP_ROOT set "APP_ROOT=C:\TradingAI\trading_ai"
if not defined RADAR_DB set "RADAR_DB=%APP_ROOT%\data\storm_learning.sqlite3"

if not exist "%BYBIT_DB%" (
  echo [STOP] Bybit database not found:
  echo        %BYBIT_DB%
  echo Usage: 01_RADAR_PREFLIGHT.cmd "BYBIT_DB" "MAIN_APP_ROOT" "RADAR_DB"
  exit /b 10
)

set "VENV_PY=%APP_ROOT%\.venv\Scripts\python.exe"
set "USE_VENV=0"
if exist "%VENV_PY%" set "USE_VENV=1"
if "%USE_VENV%"=="0" (
  where py >nul 2>nul
  if errorlevel 1 (
    echo [STOP] Python launcher 'py' was not found. Install Python 3.10+.
    exit /b 11
  )
)

if not exist "%LAB_ROOT%tools\radar_training_preflight.py" (
  echo [STOP] tools\radar_training_preflight.py is missing from this folder.
  exit /b 12
)

set "HAS_RADAR_DB=0"
if exist "%RADAR_DB%" set "HAS_RADAR_DB=1"

echo ============================================================
echo STORM RADAR TRAINING - STAGE 1 / PREFLIGHT
echo Bybit archive: %BYBIT_DB%
echo Main app root: %APP_ROOT%
echo Radar DB:      %RADAR_DB%
echo ============================================================

if "%USE_VENV%"=="1" (
  if "%HAS_RADAR_DB%"=="1" (
    "%VENV_PY%" "%LAB_ROOT%tools\radar_training_preflight.py" --ohlcv-db "%BYBIT_DB%" --main-app-root "%APP_ROOT%" --radar-db "%RADAR_DB%" --output-dir "%LAB_ROOT%reports\preflight"
  ) else (
    "%VENV_PY%" "%LAB_ROOT%tools\radar_training_preflight.py" --ohlcv-db "%BYBIT_DB%" --main-app-root "%APP_ROOT%" --output-dir "%LAB_ROOT%reports\preflight"
  )
) else (
  if "%HAS_RADAR_DB%"=="1" (
    py -3.10 "%LAB_ROOT%tools\radar_training_preflight.py" --ohlcv-db "%BYBIT_DB%" --main-app-root "%APP_ROOT%" --radar-db "%RADAR_DB%" --output-dir "%LAB_ROOT%reports\preflight"
  ) else (
    py -3.10 "%LAB_ROOT%tools\radar_training_preflight.py" --ohlcv-db "%BYBIT_DB%" --main-app-root "%APP_ROOT%" --output-dir "%LAB_ROOT%reports\preflight"
  )
)
set "RC=%ERRORLEVEL%"

echo.
if "%RC%"=="0" (
  echo [OK] Stage 1 audit completed. No model was trained.
) else if "%RC%"=="2" (
  echo [BLOCKED] Historical candle archive is not ready. See reports\preflight\preflight_report.json
) else if "%RC%"=="3" (
  echo [FAILED] The real Radar scorer did not pass its smoke test.
) else (
  echo [ERROR] Preflight returned code %RC%.
)
echo Reports: %LAB_ROOT%reports\preflight
exit /b %RC%