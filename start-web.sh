#!/bin/bash
# Start BME688 Sniffer Web Server

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=========================================="
echo "BME688 Sniffer Web Server"
echo "=========================================="

# Check if virtual environment exists
if [ ! -d ".venv" ]; then
    echo "[SETUP] Creating virtual environment..."
    python3 -m venv .venv
fi

# Activate virtual environment
source .venv/bin/activate

# Install SDL system dependencies for pygame audio
echo "[SETUP] Checking system dependencies..."
sudo apt-get install -y libsdl2-mixer-2.0-0 libsdl2-2.0-0 libsdl2-image-2.0-0 -qq 2>/dev/null || true

# Install dependencies
echo "[SETUP] Installing Python dependencies..."
pip install -r requirements.txt -q
pip install -r web/requirements.txt -q

# Check if frontend build exists
if [ ! -f "web/frontend/build/index.html" ]; then
    echo "[SETUP] Building frontend..."
    cd web/frontend

    # Install npm dependencies if needed
    if [ ! -d "node_modules" ]; then
        echo "[SETUP] Installing npm packages..."
        npm install
    fi

    echo "[SETUP] Building React app..."
    npm run build
    cd "$SCRIPT_DIR"
fi

echo "[START] Starting web server..."

# Show tunnel URL - always fetch fresh from logs
TUNNEL_URL=""
if systemctl is-active --quiet bme688-tunnel 2>/dev/null; then
    TUNNEL_URL=$(sudo journalctl -u bme688-tunnel --no-pager -n 100 2>/dev/null | grep -oE 'https://[a-z-]+\.trycloudflare\.com' | tail -1)
fi

if [ -n "$TUNNEL_URL" ]; then
    echo ""
    echo "=========================================="
    echo "PUBLIC URL: $TUNNEL_URL"
    echo "=========================================="
    echo ""
else
    echo ""
    echo "[WARNING] Tunnel not running. Start with: sudo systemctl start bme688-tunnel"
    echo ""
fi

# Use venv's Python explicitly to ensure packages are available
"$SCRIPT_DIR/.venv/bin/python3" web/server.py
