#!/bin/bash

# FB Scaling Agent - Start Script
# This script starts all components of the system

echo "🚀 Starting FB Scaling Agent..."
echo ""

# Check if .env exists
if [ ! -f .env ]; then
    echo "⚠️  Warning: .env file not found!"
    echo "Creating from .env.example..."
    cp .env.example .env
    echo "✓ .env created. Please edit it with your credentials before proceeding."
    exit 1
fi

# Check if Redis is running
echo "Checking Redis..."
if ! redis-cli ping > /dev/null 2>&1; then
    echo "❌ Redis is not running!"
    echo "Please start Redis first: redis-server"
    exit 1
fi
echo "✓ Redis is running"

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python -m venv venv
    echo "✓ Virtual environment created"
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install -q -r requirements.txt
echo "✓ Dependencies installed"

echo ""
echo "═══════════════════════════════════════════════════"
echo "  Starting components..."
echo "═══════════════════════════════════════════════════"
echo ""

# Function to cleanup on exit
cleanup() {
    echo ""
    echo "Shutting down..."
    kill $API_PID $AGENT_PID $DASHBOARD_PID 2>/dev/null
    exit 0
}

trap cleanup SIGINT SIGTERM

# Start API server
echo "1. Starting API Server..."
python -m uvicorn api.server:app --host 0.0.0.0 --port 8000 > logs/api.log 2>&1 &
API_PID=$!
echo "   ✓ API Server started (PID: $API_PID)"
echo "   📡 API: http://localhost:8000"

sleep 2

# Start Agent
echo ""
echo "2. Starting Agent..."
python main.py > logs/agent.log 2>&1 &
AGENT_PID=$!
echo "   ✓ Agent started (PID: $AGENT_PID)"

sleep 2

# Start Dashboard
echo ""
echo "3. Starting Dashboard..."
streamlit run dashboard/app.py --server.port 8501 > logs/dashboard.log 2>&1 &
DASHBOARD_PID=$!
echo "   ✓ Dashboard started (PID: $DASHBOARD_PID)"
echo "   🎯 Dashboard: http://localhost:8501"

echo ""
echo "═══════════════════════════════════════════════════"
echo "  🎉 All components are running!"
echo "═══════════════════════════════════════════════════"
echo ""
echo "Dashboard: http://localhost:8501"
echo "API:       http://localhost:8000"
echo ""
echo "Press Ctrl+C to stop all components"
echo ""

# Wait for all processes
wait
