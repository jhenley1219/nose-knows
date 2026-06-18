#!/usr/bin/env python3
"""
Production server for BME688 Sniffer Web Interface
Serves React frontend and Flask API on the same port
"""

import os
import sys
from flask import Flask, send_from_directory, jsonify, request, redirect, Response
from flask_cors import CORS

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import API module
from web.api import (
    init_gpio, init_sensor_device, burn_in_sensor,
    get_status, initialize, start_collection, stop_collection,
    get_training_status, clear_session, submit_training,
    list_models, delete_model, stop_prediction, auto_start_prediction,
    get_prediction_status, control_led, control_servo,
    get_led_status, set_led_preset, start_led_blink, stop_led_blink,
    get_settings, update_settings, get_contacts, add_contact, delete_contact,
    get_server_url, send_startup_notification, test_notification,
    get_behaviors, create_behavior, delete_behavior, run_behavior, list_audio_files,
    get_auto_predict_settings, update_auto_predict_settings, auto_start_prediction,
    run_audio,
    set_color, blink_led, stop_blinking, MODEL_DIR
)
import web.api as api_module
from web.wifi_provision import scan_networks, connect_to_network, get_wifi_status, clear_provisioning
from web.claude_terminal import register_claude_terminal

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_BUILD_DIR = os.path.join(BASE_DIR, "frontend", "build")

app = Flask(__name__, static_folder=FRONTEND_BUILD_DIR, static_url_path='')
CORS(app)
register_claude_terminal(app)

# --- API Routes ---
app.add_url_rule('/api/status', 'get_status', get_status, methods=['GET'])
app.add_url_rule('/api/init', 'initialize', initialize, methods=['POST'])
app.add_url_rule('/api/train/collect', 'start_collection', start_collection, methods=['POST'])
app.add_url_rule('/api/train/stop', 'stop_collection', stop_collection, methods=['POST'])
app.add_url_rule('/api/train/status', 'get_training_status', get_training_status, methods=['GET'])
app.add_url_rule('/api/train/clear', 'clear_session', clear_session, methods=['POST'])
app.add_url_rule('/api/train/submit', 'submit_training', submit_training, methods=['POST'])
app.add_url_rule('/api/models', 'list_models', list_models, methods=['GET'])
app.add_url_rule('/api/models/<model_name>', 'delete_model', delete_model, methods=['DELETE'])
app.add_url_rule('/api/predict/stop', 'stop_prediction', stop_prediction, methods=['POST'])
app.add_url_rule('/api/predict/status', 'get_prediction_status', get_prediction_status, methods=['GET'])

@app.route('/api/predict/restart', methods=['POST'])
def restart_prediction():
    """Restart prediction with all models."""
    auto_start_prediction()
    return jsonify({"success": True})
app.add_url_rule('/api/led', 'control_led', control_led, methods=['POST'])
app.add_url_rule('/api/led', 'get_led_status', get_led_status, methods=['GET'])
app.add_url_rule('/api/led/preset', 'set_led_preset', set_led_preset, methods=['POST'])
app.add_url_rule('/api/led/blink', 'start_led_blink', start_led_blink, methods=['POST'])
app.add_url_rule('/api/led/blink/stop', 'stop_led_blink', stop_led_blink, methods=['POST'])
app.add_url_rule('/api/servo', 'control_servo', control_servo, methods=['POST'])
# Settings routes
app.add_url_rule('/api/settings', 'get_settings', get_settings, methods=['GET'])
app.add_url_rule('/api/settings', 'update_settings', update_settings, methods=['POST'])
app.add_url_rule('/api/settings/contacts', 'get_contacts', get_contacts, methods=['GET'])
app.add_url_rule('/api/settings/contacts', 'add_contact', add_contact, methods=['POST'])
app.add_url_rule('/api/settings/contacts/<path:identifier>', 'delete_contact', delete_contact, methods=['DELETE'])
app.add_url_rule('/api/settings/test-notification', 'test_notification', test_notification, methods=['POST'])
app.add_url_rule('/api/server-url', 'get_server_url', get_server_url, methods=['GET'])
# Behaviors routes
app.add_url_rule('/api/behaviors', 'get_behaviors', get_behaviors, methods=['GET'])
app.add_url_rule('/api/behaviors', 'create_behavior', create_behavior, methods=['POST'])
app.add_url_rule('/api/behaviors/<behavior_id>', 'delete_behavior', delete_behavior, methods=['DELETE'])
app.add_url_rule('/api/behaviors/run', 'run_behavior', run_behavior, methods=['POST'])
# Audio routes
app.add_url_rule('/api/audio', 'list_audio_files', list_audio_files, methods=['GET'])
app.add_url_rule('/api/behaviors/run-audio', 'run_audio', run_audio, methods=['POST'])
# Auto-predict routes
app.add_url_rule('/api/settings/auto-predict', 'get_auto_predict_settings', get_auto_predict_settings, methods=['GET'])
app.add_url_rule('/api/settings/auto-predict', 'update_auto_predict_settings', update_auto_predict_settings, methods=['POST'])


# --- WiFi Provisioning API ---

@app.route('/api/wifi/scan')
def wifi_scan():
    """Scan for available WiFi networks."""
    networks = scan_networks()
    return jsonify({"networks": networks})


@app.route('/api/wifi/connect', methods=['POST'])
def wifi_connect():
    """Connect to a WiFi network (tears down AP mode in background)."""
    data = request.get_json()
    ssid = data.get("ssid")
    password = data.get("password", "")
    if not ssid:
        return jsonify({"success": False, "message": "SSID required"}), 400
    result = connect_to_network(ssid, password if password else None)
    return jsonify(result)


@app.route('/api/wifi/status')
def wifi_status():
    """Get current WiFi connection status."""
    return jsonify(get_wifi_status())


@app.route('/api/wifi/reset', methods=['POST'])
def wifi_reset():
    """Clear provisioned network — Pi will start in AP mode on next boot."""
    clear_provisioning()
    return jsonify({"success": True, "message": "Provisioning cleared. Reboot to enter AP mode."})


# --- Volume Control API ---

@app.route('/api/volume', methods=['GET'])
def get_volume():
    """Get current system volume (0-100)."""
    import subprocess
    try:
        result = subprocess.run(
            ["amixer", "sget", "PCM"],
            capture_output=True, text=True, timeout=5
        )
        import re
        match = re.search(r'\[(\d+)%\]', result.stdout)
        volume = int(match.group(1)) if match else 100
        return jsonify({"volume": volume})
    except Exception as e:
        return jsonify({"volume": 100, "error": str(e)})


@app.route('/api/volume', methods=['POST'])
def set_volume():
    """Set system volume (0-100)."""
    import subprocess
    data = request.get_json()
    volume = data.get("volume", 100)
    volume = max(0, min(100, int(volume)))
    try:
        subprocess.run(
            ["amixer", "sset", "PCM", f"{volume}%"],
            capture_output=True, text=True, timeout=5
        )
        return jsonify({"volume": volume})
    except Exception as e:
        return jsonify({"volume": volume, "error": str(e)}), 500


# --- Captive Portal Routes (for demo AP mode) ---
# When a phone connects to the Pi's WiFi AP, it checks these URLs to detect
# internet connectivity. By returning our landing page instead of the expected
# response, the phone shows a "Sign in to network" popup with our dashboard.

CAPTIVE_PORTAL_HTML = """<!DOCTYPE html>
<html><head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>NoseKnows Setup</title>
    <style>
        * {{ box-sizing: border-box; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, sans-serif;
               padding: 20px; background: #1a1a2e; color: #fff; margin: 0; }}
        h1 {{ font-size: 1.8em; margin-bottom: 0.1em; text-align: center; }}
        .sub {{ color: #aaa; font-size: 1em; text-align: center; margin-bottom: 24px; }}
        .card {{ background: #16213e; border-radius: 12px; padding: 20px; margin-bottom: 16px; }}
        .card h2 {{ margin: 0 0 12px 0; font-size: 1.1em; color: #4CAF50; }}
        .network {{ display: flex; align-items: center; justify-content: space-between;
                    padding: 14px 16px; background: #0f3460; border-radius: 8px;
                    margin-bottom: 8px; cursor: pointer; border: 2px solid transparent; }}
        .network:hover, .network.selected {{ border-color: #4CAF50; }}
        .network .name {{ font-weight: 600; font-size: 1.05em; }}
        .network .meta {{ font-size: 0.85em; color: #aaa; }}
        .signal {{ font-size: 1.2em; }}
        input[type=password] {{ width: 100%; padding: 14px; border-radius: 8px; border: none;
                                background: #0f3460; color: #fff; font-size: 1em;
                                margin-top: 10px; }}
        .btn {{ display: block; width: 100%; padding: 16px; border: none; border-radius: 8px;
                font-size: 1.1em; font-weight: 600; cursor: pointer; text-align: center;
                text-decoration: none; margin-top: 12px; }}
        .btn-primary {{ background: #4CAF50; color: #fff; }}
        .btn-secondary {{ background: #0f3460; color: #fff; }}
        .btn:disabled {{ opacity: 0.5; cursor: not-allowed; }}
        .status {{ text-align: center; padding: 20px; }}
        .spinner {{ display: inline-block; width: 30px; height: 30px; border: 3px solid #333;
                    border-top-color: #4CAF50; border-radius: 50%;
                    animation: spin 0.8s linear infinite; }}
        @keyframes spin {{ to {{ transform: rotate(360deg); }} }}
        .success {{ background: #1b5e20; border-radius: 12px; padding: 24px; text-align: center;
                    margin-top: 20px; }}
        .success h2 {{ color: #4CAF50; margin-bottom: 12px; }}
        .success .url {{ font-family: monospace; background: #333; padding: 10px 16px;
                         border-radius: 6px; color: #4CAF50; font-size: 1.1em;
                         display: inline-block; margin: 8px 0; }}
        .hidden {{ display: none; }}
        .refresh {{ color: #4CAF50; background: none; border: none; cursor: pointer;
                    font-size: 0.9em; text-decoration: underline; }}
        .error {{ color: #ff5252; font-size: 0.9em; margin-top: 8px; }}
    </style>
</head><body>
    <h1>NoseKnows</h1>
    <p class="sub">Gas Detection System</p>

    <div id="setup-view">
        <div class="card">
            <h2>Connect to WiFi <button class="refresh" onclick="scanNetworks()">Refresh</button></h2>
            <div id="network-list"><div class="status"><div class="spinner"></div><p>Scanning...</p></div></div>
            <div id="password-section" class="hidden">
                <input type="password" id="wifi-password" placeholder="Enter WiFi password">
            </div>
            <button class="btn btn-primary" id="connect-btn" onclick="connectWifi()" disabled>
                Connect
            </button>
            <div id="connect-error" class="error hidden"></div>
        </div>

        <div class="card">
            <h2>Or use without WiFi</h2>
            <p style="color:#aaa;font-size:0.9em;margin:0 0 12px 0;">
                Skip WiFi setup and use the dashboard directly over this connection.
            </p>
            <a class="btn btn-secondary" href="http://{ap_ip}/">Open Dashboard</a>
        </div>
    </div>

    <div id="connecting-view" class="hidden">
        <div class="status">
            <div class="spinner"></div>
            <p id="connecting-msg">Connecting...</p>
        </div>
    </div>

    <div id="success-view" class="hidden">
        <div class="success">
            <h2>Connected!</h2>
            <p>NoseKnows is joining the WiFi network.</p>
            <p>Reconnect your phone to the same WiFi, then open:</p>
            <div class="url">http://noseknows.local:5000</div>
            <p style="color:#aaa;font-size:0.85em;margin-top:16px;">
                Bookmark this link — it never changes.
            </p>
        </div>
    </div>

<script>
    let selectedSSID = null;
    let selectedOpen = false;

    function signalIcon(strength) {{
        if (strength >= 70) return '\\u2587\\u2587\\u2587';
        if (strength >= 40) return '\\u2585\\u2585\\u2582';
        return '\\u2583\\u2581\\u2581';
    }}

    function scanNetworks() {{
        document.getElementById('network-list').innerHTML =
            '<div class="status"><div class="spinner"></div><p>Scanning...</p></div>';
        selectedSSID = null;
        document.getElementById('connect-btn').disabled = true;
        document.getElementById('password-section').classList.add('hidden');

        fetch('/api/wifi/scan')
            .then(r => r.json())
            .then(data => {{
                const list = document.getElementById('network-list');
                if (!data.networks || data.networks.length === 0) {{
                    list.innerHTML = '<p style="color:#aaa;text-align:center;">No networks found. Try refreshing.</p>';
                    return;
                }}
                list.innerHTML = data.networks.map(n =>
                    '<div class="network" onclick="selectNetwork(this, \\'' +
                    n.ssid.replace(/'/g, "\\\\'") + '\\', ' + n.open + ')">' +
                    '<div><div class="name">' + n.ssid + '</div>' +
                    '<div class="meta">' + (n.open ? 'Open' : 'Secured') + '</div></div>' +
                    '<div class="signal">' + signalIcon(n.signal) + '</div></div>'
                ).join('');
            }})
            .catch(() => {{
                document.getElementById('network-list').innerHTML =
                    '<p style="color:#ff5252;text-align:center;">Scan failed. Try refreshing.</p>';
            }});
    }}

    function selectNetwork(el, ssid, isOpen) {{
        document.querySelectorAll('.network').forEach(n => n.classList.remove('selected'));
        el.classList.add('selected');
        selectedSSID = ssid;
        selectedOpen = isOpen;
        document.getElementById('connect-btn').disabled = false;
        if (isOpen) {{
            document.getElementById('password-section').classList.add('hidden');
        }} else {{
            document.getElementById('password-section').classList.remove('hidden');
            document.getElementById('wifi-password').focus();
        }}
    }}

    function connectWifi() {{
        if (!selectedSSID) return;
        const password = selectedOpen ? '' : document.getElementById('wifi-password').value;
        if (!selectedOpen && !password) {{
            document.getElementById('connect-error').textContent = 'Password required.';
            document.getElementById('connect-error').classList.remove('hidden');
            return;
        }}
        document.getElementById('connect-error').classList.add('hidden');
        document.getElementById('setup-view').classList.add('hidden');
        document.getElementById('connecting-view').classList.remove('hidden');
        document.getElementById('connecting-msg').textContent = 'Connecting to ' + selectedSSID + '...';

        fetch('/api/wifi/connect', {{
            method: 'POST',
            headers: {{ 'Content-Type': 'application/json' }},
            body: JSON.stringify({{ ssid: selectedSSID, password: password }})
        }})
        .then(r => r.json())
        .then(data => {{
            if (data.success) {{
                document.getElementById('connecting-view').classList.add('hidden');
                document.getElementById('success-view').classList.remove('hidden');
            }} else {{
                document.getElementById('connecting-view').classList.add('hidden');
                document.getElementById('setup-view').classList.remove('hidden');
                document.getElementById('connect-error').textContent = data.message || 'Connection failed.';
                document.getElementById('connect-error').classList.remove('hidden');
            }}
        }})
        .catch(() => {{
            // Connection will drop when AP tears down — that's expected success
            document.getElementById('connecting-view').classList.add('hidden');
            document.getElementById('success-view').classList.remove('hidden');
        }});
    }}

    // Auto-scan on load
    scanNetworks();
</script>
</body></html>"""


def _get_ap_ip():
    return os.environ.get('NOSEKNOWS_AP_IP', '192.168.4.1')


@app.route('/hotspot-detect.html')
def captive_apple():
    """iOS captive portal detection - return our page instead of 'Success'"""
    return CAPTIVE_PORTAL_HTML.format(ap_ip=_get_ap_ip())


@app.route('/generate_204')
def captive_android():
    """Android captive portal detection - return 302 instead of 204"""
    return redirect(f'http://{_get_ap_ip()}/')


@app.route('/connecttest.txt')
def captive_windows():
    """Windows captive portal detection"""
    return redirect(f'http://{_get_ap_ip()}/')


@app.route('/redirect')
def captive_generic_redirect():
    """Generic captive portal redirect"""
    return redirect(f'http://{_get_ap_ip()}/')


@app.route('/canonical.html')
def captive_firefox():
    """Firefox captive portal detection"""
    return redirect(f'http://{_get_ap_ip()}/')


# --- Serve React Frontend ---
@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve_react(path):
    """Serve React app for all non-API routes"""
    if path and os.path.exists(os.path.join(FRONTEND_BUILD_DIR, path)):
        return send_from_directory(FRONTEND_BUILD_DIR, path)
    else:
        return send_from_directory(FRONTEND_BUILD_DIR, 'index.html')


@app.errorhandler(404)
def not_found(e):
    """Return React app for client-side routing"""
    return send_from_directory(FRONTEND_BUILD_DIR, 'index.html')


def get_local_ip():
    """Get the local IP address of this machine"""
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "localhost"


def detect_server_url():
    """Detect the best URL for the server"""
    # Try to detect Cloudflare tunnel URL from journalctl
    try:
        import subprocess
        import re
        # Use sudo to read the journalctl logs for the bme688-tunnel service.
        # This is necessary because the service runs as root.
        result = subprocess.run(
            ["sudo", "journalctl", "-u", "bme688-tunnel", "--no-pager", "-n", "20"],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0:
            matches = re.findall(r"https://[a-z-]+\.trycloudflare\.com", result.stdout)
            if matches:
                return matches[-1]
    except Exception:
        pass

    # Fall back to local IP
    local_ip = get_local_ip()
    return f"http://{local_ip}:5000"


if __name__ == '__main__':
    print("="*50)
    print("BME688 Sniffer Web Server (Production)")
    print("="*50)

    # Check if frontend build exists
    if not os.path.exists(os.path.join(FRONTEND_BUILD_DIR, 'index.html')):
        print("[ERROR] Frontend build not found!")
        print("Run: cd web/frontend && npm run build")
        sys.exit(1)

    # Register cleanup on exit
    import atexit
    import signal

    def shutdown_handler(signum=None, frame=None):
        print("\n[SERVER] Shutting down...")
        api_module.cleanup_gpio()
        sys.exit(0)

    atexit.register(api_module.cleanup_gpio)
    signal.signal(signal.SIGTERM, shutdown_handler)
    signal.signal(signal.SIGINT, shutdown_handler)

    # Initialize hardware
    init_gpio()
    init_sensor_device()

    # --- Boot LED indicator ---
    is_ap_mode = os.environ.get('NOSEKNOWS_DEMO_MODE') == '1'
    has_models = os.path.exists(MODEL_DIR) and any(
        os.path.isdir(os.path.join(MODEL_DIR, d)) for d in os.listdir(MODEL_DIR)
    ) if os.path.exists(MODEL_DIR) else False

    if is_ap_mode:
        # No WiFi provisioned — blink blue
        print("[LED] AP mode (no WiFi) — blinking blue")
        blink_led((0, 0, 1), interval=0.5)
    elif not has_models:
        # WiFi connected but no trained models — solid blue
        print("[LED] WiFi connected, no models — solid blue")
        set_color(0, 0, 1)
    else:
        # WiFi connected + models exist — solid blue until auto-predict starts
        # (auto-predict thread will switch to green if it starts successfully)
        print("[LED] WiFi connected, models found — solid blue (waiting for auto-predict)")
        set_color(0, 0, 1)

    # Detect and set server URL
    detected_url = detect_server_url()
    print(f"[SERVER] Detected URL: {detected_url}")

    # Save URL to file for other components to access
    url_file_path = os.path.join(os.path.dirname(BASE_DIR), 'tunnel-url.txt')
    try:
        with open(url_file_path, 'w') as f:
            f.write(detected_url)
        print(f"[SERVER] Saved URL to {url_file_path}")
    except Exception as e:
        print(f"[SERVER] Error saving URL to file: {e}")


    # Start production server
    local_ip = get_local_ip()
    print(f"[SERVER] Starting on http://0.0.0.0:5000")
    print(f"[SERVER] Local access: http://{local_ip}:5000")
    print(f"[SERVER] Serving frontend from {FRONTEND_BUILD_DIR}")

    # Send startup notification in background thread
    import threading
    def send_notification():
        import time
        time.sleep(10)  # Wait for server and tunnel to fully start
        # Re-detect URL in case tunnel is now available
        updated_url = detect_server_url()
        if updated_url != detected_url:
            print(f"[SERVER] Updated URL: {updated_url}")
            try:
                with open(url_file_path, 'w') as f:
                    f.write(updated_url)
                print(f"[SERVER] Saved updated URL to {url_file_path}")
            except Exception as e:
                print(f"[SERVER] Error saving updated URL: {e}")
        send_startup_notification()

    notification_thread = threading.Thread(target=send_notification, daemon=True)
    notification_thread.start()

    # Auto-predict on boot: wait for sensor burn-in then start prediction if configured
    def delayed_auto_predict():
        import time
        time.sleep(15)  # Wait for sensor burn-in
        print("[SERVER] Checking auto-predict settings...")
        auto_start_prediction()

    auto_predict_thread = threading.Thread(target=delayed_auto_predict, daemon=True)
    auto_predict_thread.start()

    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)
