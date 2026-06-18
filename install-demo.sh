#!/bin/bash
# Install NoseKnows Demo Mode as a boot service
# Run this ONCE on the Pi to make demo mode start automatically on power-on.
#
# Usage: sudo ./install-demo.sh
#
# After install, the Pi will:
#   1. Boot up
#   2. Create "NoseKnows" WiFi network automatically
#   3. Serve the dashboard at http://192.168.4.1
#   Phone just needs to connect to WiFi and refresh the page.
#
# To uninstall: sudo ./install-demo.sh --uninstall

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVICE_NAME="noseknows-demo"
SERVICE_FILE="/etc/systemd/system/${SERVICE_NAME}.service"

if [ "$EUID" -ne 0 ]; then
    echo "Run: sudo ./install-demo.sh"
    exit 1
fi

# --- Uninstall ---
if [ "$1" = "--uninstall" ]; then
    echo "[UNINSTALL] Removing NoseKnows demo boot service..."
    systemctl stop "$SERVICE_NAME" 2>/dev/null || true
    systemctl disable "$SERVICE_NAME" 2>/dev/null || true
    rm -f "$SERVICE_FILE"
    systemctl daemon-reload
    echo "[UNINSTALL] Done. Demo mode will no longer start on boot."
    echo "  To re-enable the old tunnel setup:"
    echo "    sudo systemctl enable bme688-tunnel bme688-web"
    exit 0
fi

# --- Install dependencies ---
echo "[1/5] Installing AP mode packages..."
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y hostapd dnsmasq -qq

# Prevent them from running as standalone services (we manage them ourselves)
systemctl unmask hostapd 2>/dev/null || true
systemctl disable hostapd 2>/dev/null || true
systemctl stop hostapd 2>/dev/null || true
systemctl disable dnsmasq 2>/dev/null || true
systemctl stop dnsmasq 2>/dev/null || true

# --- Set up Python environment ---
echo "[2/5] Checking Python environment..."
if [ ! -d "$SCRIPT_DIR/.venv" ]; then
    echo "  Creating virtual environment..."
    python3 -m venv "$SCRIPT_DIR/.venv"
fi
source "$SCRIPT_DIR/.venv/bin/activate"
pip install -r "$SCRIPT_DIR/requirements.txt" -q 2>/dev/null
pip install -r "$SCRIPT_DIR/web/requirements.txt" -q 2>/dev/null

# --- Build frontend ---
echo "[3/5] Checking frontend build..."
if [ ! -f "$SCRIPT_DIR/web/frontend/build/index.html" ]; then
    echo "  Building frontend..."
    cd "$SCRIPT_DIR/web/frontend"
    [ ! -d "node_modules" ] && npm install
    npm run build
    cd "$SCRIPT_DIR"
fi

# --- Disable old services ---
echo "[4/5] Disabling old tunnel/web services..."
systemctl stop bme688-tunnel 2>/dev/null || true
systemctl disable bme688-tunnel 2>/dev/null || true
systemctl stop bme688-web 2>/dev/null || true
systemctl disable bme688-web 2>/dev/null || true

# --- Install systemd service ---
echo "[5/5] Installing boot service..."

cat > "$SERVICE_FILE" << EOF
[Unit]
Description=NoseKnows Demo Mode (WiFi AP + Web Server)
After=network.target
Wants=network.target

[Service]
Type=simple
ExecStart=${SCRIPT_DIR}/start-demo.sh
ExecStop=${SCRIPT_DIR}/stop-demo.sh
WorkingDirectory=${SCRIPT_DIR}
Restart=on-failure
RestartSec=5
User=root
TimeoutStopSec=15
Environment=HOME=/home/nose

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable "$SERVICE_NAME"

echo ""
echo "=========================================="
echo "  NoseKnows Demo Mode - INSTALLED"
echo "=========================================="
echo ""
echo "  The Pi will now automatically start demo mode on boot."
echo ""
echo "  On your phone:"
echo "    1. Connect to 'NoseKnows' WiFi"
echo "    2. Setup page appears — pick your WiFi network"
echo "    3. After setup, use: http://noseknows.local:5000"
echo ""
echo "  Commands:"
echo "    Start now:    sudo systemctl start $SERVICE_NAME"
echo "    Stop:         sudo systemctl stop $SERVICE_NAME"
echo "    Status:       sudo systemctl status $SERVICE_NAME"
echo "    Logs:         sudo journalctl -u $SERVICE_NAME -f"
echo "    Uninstall:    sudo ./install-demo.sh --uninstall"
echo "=========================================="
echo ""

read -p "Start demo mode now? (Y/n) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Nn]$ ]]; then
    systemctl start "$SERVICE_NAME"
    echo ""
    echo "Demo mode starting... check status with:"
    echo "  sudo systemctl status $SERVICE_NAME"
fi
