#!/bin/bash
# Stop NoseKnows Demo Mode
# Kills AP processes and restores normal WiFi
#
# Usage: sudo ./stop-demo.sh

IFACE="wlan0"
FLASK_PORT=5000
PID_DIR="/tmp/noseknows-demo"

if [ "$EUID" -ne 0 ]; then
    echo "Run: sudo ./stop-demo.sh"
    exit 1
fi

echo "[DEMO] Stopping demo mode..."

# Kill Flask
if [ -f "$PID_DIR/flask.pid" ]; then
    kill "$(cat "$PID_DIR/flask.pid")" 2>/dev/null && echo "  Stopped Flask" || true
fi

# Stop hostapd
pkill hostapd 2>/dev/null && echo "  Stopped hostapd" || true

# Stop our dnsmasq instance
if [ -f "$PID_DIR/dnsmasq.pid" ]; then
    kill "$(cat "$PID_DIR/dnsmasq.pid")" 2>/dev/null && echo "  Stopped dnsmasq" || true
fi

# Remove iptables redirect
iptables -t nat -D PREROUTING -i "$IFACE" -p tcp --dport 80 -j REDIRECT --to-port "$FLASK_PORT" 2>/dev/null || true

# Restore interface
ip addr flush dev "$IFACE" 2>/dev/null || true
ip link set "$IFACE" up 2>/dev/null || true

# Re-enable NetworkManager
nmcli device set "$IFACE" managed yes 2>/dev/null || true
systemctl restart NetworkManager 2>/dev/null || true
systemctl restart systemd-resolved 2>/dev/null || true

# Clean up
rm -rf "$PID_DIR"

echo "[DEMO] Demo mode stopped. Normal WiFi will reconnect shortly."
