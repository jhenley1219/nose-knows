#!/bin/bash
# Start cloudflared tunnel and capture URL

URL_FILE="/home/jhenley/bme688-sniffer/tunnel-url.txt"
LOG_FILE="/home/jhenley/bme688-sniffer/tunnel.log"

echo "Starting Cloudflare tunnel..."

# Wait for VPN to be fully connected (important at boot)
echo "Waiting for VPN connectivity..."
for i in {1..30}; do
    if mullvad status 2>/dev/null | grep -q "Connected"; then
        # VPN is connected, wait a bit more for routes to stabilize
        sleep 5
        echo "VPN connected, starting tunnel..."
        break
    fi
    echo "Waiting for VPN... ($i/30)"
    sleep 2
done

# Test internet connectivity before starting
echo "Testing internet connectivity..."
for i in {1..10}; do
    if curl -s --max-time 5 https://api.trycloudflare.com > /dev/null 2>&1; then
        echo "Internet connectivity confirmed"
        break
    fi
    echo "Waiting for internet... ($i/10)"
    sleep 3
done

# Run cloudflared and capture output
# Use --no-autoupdate and explicitly avoid loading config to use quick tunnel
# Force HTTP/2 protocol instead of QUIC for better VPN compatibility
/usr/local/bin/cloudflared tunnel --url http://localhost:5000 2>&1 | tee "$LOG_FILE" | while IFS= read -r line; do
    echo "$line"
    # Extract and save the trycloudflare URL
    if echo "$line" | grep -q "trycloudflare.com"; then
        URL=$(echo "$line" | grep -oE 'https://[a-z-]+\.trycloudflare\.com')
        if [ -n "$URL" ]; then
            echo "$URL" > "$URL_FILE"
            echo ""
            echo "========================================="
            echo "TUNNEL URL: $URL"
            echo "========================================="
            echo ""
            echo "URL saved to: $URL_FILE"
        fi
    fi
done
