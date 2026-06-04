@echo off
REM DScribe Setup Script for Windows
REM This script automates the installation and configuration

echo ============================================================
echo   DScribe - AI Discharge Summary Agent
echo   Setup Script for Windows
echo ============================================================
echo.

REM Check Python installation
echo [1/5] Checking Python installation...
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.8+ from: https://www.python.org/downloads/
    pause
    exit /b 1
)
echo OK: Python is installed
echo.

REM Install dependencies
echo [2/5] Installing dependencies...
pip install -r requirements.txt
if errorlevel 1 (
    echo ERROR: Failed to install dependencies
    pause
    exit /b 1
)
echo OK: Dependencies installed
echo.

REM Check for API key
echo [3/5] Checking API key configuration...
if not exist .env (
    echo WARNING: .env file not found. Creating template...
    echo GEMINI_API_KEY=YOUR_GEMINI_API_KEY_HERE > .env
    echo.
    echo IMPORTANT: You must edit .env and add your Gemini API key!
    echo.
    echo Get a free key at: https://aistudio.google.com/app/apikey
    echo Then edit the .env file and replace YOUR_GEMINI_API_KEY_HERE
    echo.
) else (
    findstr /C:"YOUR_GEMINI_API_KEY_HERE" .env >nul
    if not errorlevel 1 (
        echo WARNING: .env file contains placeholder API key
        echo You must edit .env and add your real Gemini API key
        echo Get it at: https://aistudio.google.com/app/apikey
        echo.
    ) else (
        echo OK: .env file exists with API key
    )
)
echo.

REM Create output directories if they don't exist
echo [4/5] Creating output directories...
if not exist output mkdir output
if not exist patients mkdir patients
echo OK: Directories ready
echo.

REM Test Part 2
echo [5/5] Testing Part 2 learning loop...
echo.
python test_part2.py
if errorlevel 1 (
    echo.
    echo WARNING: Part 2 test encountered issues
    echo This may be due to missing API key
) else (
    echo.
    echo OK: Part 2 test completed successfully!
)
echo.

echo ============================================================
echo   Setup Complete!
echo ============================================================
echo.
echo Next steps:
echo   1. Edit .env file and add your Gemini API key
echo      Get it at: https://aistudio.google.com/app/apikey
echo.
echo   2. Test the agent:
echo      python main.py --patient_dir patients/patient_1
echo.
echo   3. Or launch the web dashboard:
echo      python dashboard_server.py
echo      Then open: http://localhost:5000
echo.
echo Documentation:
echo   - README.md - Full project documentation
echo   - MIGRATION_GUIDE.md - Setup and migration guide
echo   - PART2_COMPLETE.md - Part 2 verification
echo   - SUMMARY.md - Quick reference
echo.
echo ============================================================
pause
