#!/bin/bash
# NoseKnows LAN Mode
# Runs the web server on the local network — no WiFi AP, no tunnel.
# Phone and Pi must be on the same WiFi network.
#
# Usage: ./start-lan.sh
# Stop:  Ctrl+C

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# --- Python environment ---
if [ ! -d ".venv" ]; then
    echo "[SETUP] Creating virtual environment..."
    python3 -m venv .venv
fi

source .venv/bin/activate

echo "[SETUP] Installing dependencies..."
pip install -r requirements.txt -q
pip install -r web/requirements.txt -q

# --- Build frontend if needed ---
if [ ! -f "web/frontend/build/index.html" ]; then
    echo "[SETUP] Building frontend..."
    cd web/frontend
    [ ! -d "node_modules" ] && npm install
    npm run build
    cd "$SCRIPT_DIR"
fi

# --- Get LAN IP ---
LAN_IP=$(python3 -c "
import socket
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.connect(('8.8.8.8', 80))
print(s.getsockname()[0])
s.close()
" 2>/dev/null || echo "unknown")

echo ""
echo "=========================================="
echo "  NoseKnows LAN Mode - READY"
echo "=========================================="
echo ""
echo "  On your phone (same WiFi):"
echo "  URL:  http://${LAN_IP}:5000"
echo ""
echo "=========================================="
echo ""

# --- Start server ---
"$SCRIPT_DIR/.venv/bin/python3" web/server.py
