#!/bin/bash
# Wait for Mullvad VPN to connect before proceeding
# This script will wait indefinitely until VPN connects

WAIT_INTERVAL=5

echo "Waiting for Mullvad VPN to connect (will wait indefinitely)..."

elapsed=0
while true; do
    # Get full status output
    full_status=$(mullvad status 2>&1)
    first_line=$(echo "$full_status" | head -1)

    # Check if connected (first word should be "Connected")
    if echo "$first_line" | grep -q "^Connected"; then
        echo "VPN connected after ${elapsed}s"
        echo "Status: $first_line"
        exit 0
    fi

    # Check if Mullvad daemon is even running
    if echo "$full_status" | grep -qi "daemon\|not running\|error"; then
        echo "WARNING: Mullvad daemon issue detected: $first_line"
    fi

    echo "VPN status: $first_line (waited ${elapsed}s)"
    sleep $WAIT_INTERVAL
    elapsed=$((elapsed + WAIT_INTERVAL))
done
