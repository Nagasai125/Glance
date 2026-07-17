#!/bin/bash
# Glance - Start Script
# Starts both the backend (FastAPI) and frontend (Vite React) servers.

set -e

echo "Starting Glance..."

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m'

# Get the script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Create data directories
mkdir -p data/{incoming,processed,plots,artifacts,sqlite_dbs}
mkdir -p metadata_cache

# Check for .env
if [ ! -f .env ]; then
    echo "❌ .env file not found. Please create one from the template."
    exit 1
fi

# Start backend
echo -e "${GREEN}Starting backend on port 8000...${NC}"
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload &
BACKEND_PID=$!

# Wait for backend to be ready
echo "Waiting for backend..."
for i in {1..30}; do
    if curl -s http://localhost:8000/api/health > /dev/null 2>&1; then
        echo -e "${GREEN}✅ Backend ready!${NC}"
        break
    fi
    sleep 1
done

# Start frontend
if [ -d "frontend" ] && [ -f "frontend/package.json" ]; then
    echo -e "${BLUE}Starting frontend on port 5173...${NC}"
    cd frontend
    npm run dev &
    FRONTEND_PID=$!
    cd ..
    echo -e "${BLUE}✅ Frontend starting...${NC}"
fi

echo ""
echo -e "${GREEN}═══════════════════════════════════════════${NC}"
echo -e "${GREEN}  Glance is running!${NC}"
echo -e "${GREEN}  Backend:  http://localhost:8000${NC}"
echo -e "${GREEN}  Frontend: http://localhost:5173${NC}"
echo -e "${GREEN}  API Docs: http://localhost:8000/docs${NC}"
echo -e "${GREEN}═══════════════════════════════════════════${NC}"

# Wait for any background process to exit
wait
