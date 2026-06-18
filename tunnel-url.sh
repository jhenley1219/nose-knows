#!/bin/bash
# Show current tunnel URL

URL_FILE="/home/jhenley/bme688-sniffer/tunnel-url.txt"

if [ -f "$URL_FILE" ]; then
    echo "Current tunnel URL:"
    cat "$URL_FILE"
else
    echo "No URL found. Checking logs..."
    sudo journalctl -u bme688-tunnel --no-pager -n 50 | grep -oE 'https://[a-z-]+\.trycloudflare\.com' | tail -1
fi
