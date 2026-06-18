#!/bin/bash
# BME688 Sniffer Boot Monitor
# Shows status of VPN, tunnel, and web server

clear
echo "=========================================="
echo "    BME688 Sniffer - Boot Monitor"
echo "=========================================="
echo ""

# Wait for services to start
sleep 3

# Monitor VPN connection
echo "[1/3] Waiting for Mullvad VPN..."
while true; do
    vpn_status=$(mullvad status 2>&1 | head -1)
    if echo "$vpn_status" | grep -q "Connected"; then
        echo "✓ VPN: $vpn_status"
        break
    fi
    echo "  VPN: $vpn_status"
    sleep 2
done
echo ""

# Monitor tunnel service
echo "[2/3] Waiting for Cloudflare tunnel..."
max_wait=60
waited=0
tunnel_url=""
while [ $waited -lt $max_wait ]; do
    if systemctl is-active --quiet bme688-tunnel; then
        tunnel_url=$(sudo journalctl -u bme688-tunnel --no-pager -n 50 2>/dev/null | grep -oE 'https://[a-z-]+\.trycloudflare\.com' | tail -1)
        if [ -n "$tunnel_url" ]; then
            # Check if tunnel actually connected
            if sudo journalctl -u bme688-tunnel --no-pager -n 20 2>/dev/null | grep -q "Registered tunnel connection"; then
                echo "✓ Tunnel connected"
                break
            fi
        fi
    fi
    echo "  Tunnel: starting... (${waited}s)"
    sleep 3
    waited=$((waited + 3))
done

if [ -z "$tunnel_url" ]; then
    echo "✗ Tunnel: failed to get URL"
else
    echo ""
    echo "=========================================="
    echo "PUBLIC URL: $tunnel_url"
    echo "=========================================="
fi
echo ""

# Check web server
echo "[3/3] Checking web server..."
if systemctl is-active --quiet bme688-web; then
    local_ip=$(hostname -I | awk '{print $1}')
    echo "✓ Web server running"
    echo "  Local: http://${local_ip}:5000"
else
    echo "✗ Web server not running"
fi

echo ""
echo "=========================================="
echo "All services started. Monitoring logs..."
echo "Press Ctrl+C to close this window"
echo "=========================================="
echo ""

# Follow tunnel logs
sudo journalctl -u bme688-tunnel -u bme688-web -f --no-pager
