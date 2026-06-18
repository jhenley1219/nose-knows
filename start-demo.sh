#!/bin/bash
# NoseKnows Smart Start
# On boot:
#   1. If a WiFi network was previously provisioned, try to connect to it.
#      If successful, start the web server on that network.
#      → Phone reaches it at http://noseknows.local:5000
#   2. If no provisioned network (or connection fails), start AP mode.
#      Phone connects to "NoseKnows" WiFi and gets a captive portal
#      with a WiFi picker to provision the device.
#
# Runs at boot via systemd (install with: sudo ./install-demo.sh)
# Or manually: sudo ./start-demo.sh
# Stop: Ctrl+C or sudo ./stop-demo.sh

SSID="NoseKnows"
CHANNEL=6
AP_IP="192.168.4.1"
DHCP_START="192.168.4.10"
DHCP_END="192.168.4.50"
IFACE="wlan0"
FLASK_PORT=5000
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_DIR="/tmp/noseknows-demo"
PROVISION_FILE="$SCRIPT_DIR/config/wifi_provisioned.txt"
MODE=""  # "ap" or "lan"

# --- Must be root ---
if [ "$EUID" -ne 0 ]; then
    echo "Requires root. Run: sudo ./start-demo.sh"
    exit 1
fi

# --- Cleanup on exit ---
cleanup() {
    echo "[NOSEKNOWS] Shutting down..."

    # Kill Flask
    if [ -f "$PID_DIR/flask.pid" ]; then
        kill "$(cat "$PID_DIR/flask.pid")" 2>/dev/null || true
    fi

    if [ "$MODE" = "ap" ]; then
        # Stop hostapd
        if [ -f "$PID_DIR/hostapd.pid" ]; then
            kill "$(cat "$PID_DIR/hostapd.pid")" 2>/dev/null || true
        fi
        pkill -f "hostapd.*noseknows" 2>/dev/null || true

        # Stop dnsmasq
        if [ -f "$PID_DIR/dnsmasq.pid" ]; then
            kill "$(cat "$PID_DIR/dnsmasq.pid")" 2>/dev/null || true
        fi

        # Remove iptables rule
        iptables -t nat -D PREROUTING -i "$IFACE" -p tcp --dport 80 -j REDIRECT --to-port "$FLASK_PORT" 2>/dev/null || true

        # Restore interface to NetworkManager
        ip addr flush dev "$IFACE" 2>/dev/null || true
        ip link set "$IFACE" up 2>/dev/null || true
        nmcli device set "$IFACE" managed yes 2>/dev/null || true
        systemctl restart NetworkManager 2>/dev/null || true
        systemctl restart systemd-resolved 2>/dev/null || true
    fi

    rm -rf "$PID_DIR"
    echo "[NOSEKNOWS] Stopped."
}

trap cleanup EXIT INT TERM

# --- Prepare ---
mkdir -p "$PID_DIR"

# --- Wait for WiFi interface ---
echo "[BOOT] Waiting for WiFi interface..."
for i in $(seq 1 15); do
    if ip link show "$IFACE" &>/dev/null; then
        echo "[BOOT] $IFACE is available."
        break
    fi
    echo "[BOOT] Waiting for $IFACE... ($i/15)"
    sleep 2
done

if ! ip link show "$IFACE" &>/dev/null; then
    echo "[ERROR] WiFi interface $IFACE not found."
    exit 1
fi

# --- Ensure Python environment ---
if [ ! -d "$SCRIPT_DIR/.venv" ]; then
    echo "[SETUP] Creating virtual environment..."
    python3 -m venv "$SCRIPT_DIR/.venv"
fi
"$SCRIPT_DIR/.venv/bin/pip" install -r "$SCRIPT_DIR/requirements.txt" -q 2>/dev/null
"$SCRIPT_DIR/.venv/bin/pip" install -r "$SCRIPT_DIR/web/requirements.txt" -q 2>/dev/null

# =====================================================
# STEP 1: Try to connect to provisioned WiFi network
# =====================================================
if [ -f "$PROVISION_FILE" ]; then
    SAVED_SSID=$(cat "$PROVISION_FILE")
    echo "[WIFI] Provisioned network found: $SAVED_SSID"
    echo "[WIFI] Waiting for NetworkManager to connect..."

    # Give NetworkManager time to auto-connect on boot
    for i in $(seq 1 20); do
        CURRENT=$(nmcli -t -f GENERAL.CONNECTION dev show "$IFACE" 2>/dev/null | cut -d: -f2)
        if [ -n "$CURRENT" ] && [ "$CURRENT" != "--" ]; then
            echo "[WIFI] Connected to: $CURRENT"
            MODE="lan"
            break
        fi
        echo "[WIFI] Waiting for connection... ($i/20)"
        sleep 3
    done

    if [ "$MODE" = "lan" ]; then
        LAN_IP=$(ip -4 addr show "$IFACE" | grep -oP '(?<=inet\s)\d+(\.\d+){3}')
        echo ""
        echo "=========================================="
        echo "  NoseKnows - LAN Mode"
        echo "=========================================="
        echo ""
        echo "  WiFi:  $CURRENT"
        echo "  URL:   http://noseknows.local:5000"
        echo "  IP:    http://${LAN_IP}:5000"
        echo ""
        echo "=========================================="
        echo ""

        sudo -u nose PULSE_SERVER=unix:/run/user/1000/pulse/native XDG_RUNTIME_DIR=/run/user/1000 \
            "$SCRIPT_DIR/.venv/bin/python3" "$SCRIPT_DIR/web/server.py" &
        FLASK_PID=$!
        echo "$FLASK_PID" > "$PID_DIR/flask.pid"
        wait $FLASK_PID
        exit 0
    fi

    echo "[WIFI] Could not connect to $SAVED_SSID. Falling back to AP mode."
fi

# =====================================================
# STEP 2: No provisioned WiFi — start AP mode
# =====================================================
MODE="ap"
echo "[AP] Starting access point for WiFi provisioning..."

# Stop conflicting services
systemctl stop hostapd 2>/dev/null || true
systemctl stop dnsmasq 2>/dev/null || true
systemctl stop systemd-resolved 2>/dev/null || true
systemctl stop bme688-tunnel 2>/dev/null || true
systemctl stop bme688-web 2>/dev/null || true

# Release wlan0 from NetworkManager
nmcli device disconnect "$IFACE" 2>/dev/null || true
nmcli device set "$IFACE" managed no 2>/dev/null || true
sleep 1

rfkill unblock wifi 2>/dev/null || true
pkill -f "wpa_supplicant.*$IFACE" 2>/dev/null || true
sleep 1

# Configure static IP
ip link set "$IFACE" down
ip addr flush dev "$IFACE"
ip link set "$IFACE" up
ip addr add "$AP_IP/24" dev "$IFACE"

# hostapd config
cat > "$PID_DIR/hostapd.conf" << EOF
interface=$IFACE
driver=nl80211
ssid=$SSID
hw_mode=g
channel=$CHANNEL
ieee80211n=1
wmm_enabled=0
macaddr_acl=0
auth_algs=1
ignore_broadcast_ssid=0
wpa=0
EOF

# dnsmasq config
cat > "$PID_DIR/dnsmasq.conf" << EOF
interface=$IFACE
bind-interfaces
dhcp-range=$DHCP_START,$DHCP_END,255.255.255.0,24h
address=/#/$AP_IP
no-resolv
no-hosts
EOF

# Start hostapd
echo "[AP] Starting access point (SSID: $SSID)..."
hostapd -B -P "$PID_DIR/hostapd.pid" "$PID_DIR/hostapd.conf"
sleep 2

if ! pgrep hostapd > /dev/null; then
    echo "[ERROR] hostapd failed to start."
    exit 1
fi

# Start dnsmasq
dnsmasq -C "$PID_DIR/dnsmasq.conf" --pid-file="$PID_DIR/dnsmasq.pid"
sleep 1

# Redirect port 80 → Flask
iptables -t nat -A PREROUTING -i "$IFACE" -p tcp --dport 80 -j REDIRECT --to-port "$FLASK_PORT"

echo ""
echo "=========================================="
echo "  NoseKnows - AP Mode (Setup)"
echo "=========================================="
echo ""
echo "  WiFi: $SSID (open, no password)"
echo "  URL:  http://$AP_IP"
echo ""
echo "  Connect your phone to the NoseKnows WiFi."
echo "  A setup page will appear to pick your network."
echo ""
echo "=========================================="
echo ""

export NOSEKNOWS_DEMO_MODE=1
export NOSEKNOWS_AP_IP="$AP_IP"

sudo -u nose NOSEKNOWS_DEMO_MODE=1 NOSEKNOWS_AP_IP="$AP_IP" \
    PULSE_SERVER=unix:/run/user/1000/pulse/native XDG_RUNTIME_DIR=/run/user/1000 \
    "$SCRIPT_DIR/.venv/bin/python3" "$SCRIPT_DIR/web/server.py" &
FLASK_PID=$!
echo "$FLASK_PID" > "$PID_DIR/flask.pid"

wait $FLASK_PID
