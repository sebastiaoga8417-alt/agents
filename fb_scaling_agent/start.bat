@echo off
REM FB Scaling Agent - Start Script (Windows)

echo Starting FB Scaling Agent...
echo.

REM Check if .env exists
if not exist .env (
    echo Warning: .env file not found!
    echo Creating from .env.example...
    copy .env.example .env
    echo .env created. Please edit it with your credentials before proceeding.
    exit /b 1
)

REM Check if virtual environment exists
if not exist venv (
    echo Creating virtual environment...
    python -m venv venv
    echo Virtual environment created
)

REM Activate virtual environment
echo Activating virtual environment...
call venv\Scripts\activate.bat

REM Install dependencies
echo Installing dependencies...
pip install -q -r requirements.txt
echo Dependencies installed

echo.
echo ===============================================
echo   Starting components...
echo ===============================================
echo.

REM Create logs directory
if not exist logs mkdir logs

REM Start API server
echo 1. Starting API Server...
start "API Server" cmd /c "python -m uvicorn api.server:app --host 0.0.0.0 --port 8000 > logs\api.log 2>&1"
echo    API Server started
echo    API: http://localhost:8000

timeout /t 2 /nobreak > nul

REM Start Agent
echo.
echo 2. Starting Agent...
start "Agent" cmd /c "python main.py > logs\agent.log 2>&1"
echo    Agent started

timeout /t 2 /nobreak > nul

REM Start Dashboard
echo.
echo 3. Starting Dashboard...
start "Dashboard" cmd /c "streamlit run dashboard\app.py --server.port 8501 > logs\dashboard.log 2>&1"
echo    Dashboard started
echo    Dashboard: http://localhost:8501

echo.
echo ===============================================
echo   All components are running!
echo ===============================================
echo.
echo Dashboard: http://localhost:8501
echo API:       http://localhost:8000
echo.
echo Close the command windows to stop the components
echo.

pause
