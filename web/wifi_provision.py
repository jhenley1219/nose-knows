"""
WiFi provisioning module for NoseKnows.
Scans networks, connects to selected WiFi, and tears down AP mode.
Uses nmcli (NetworkManager) for all WiFi operations.
"""

import subprocess
import re
import time
import threading
import os


def scan_networks():
    """Scan for available WiFi networks. Returns list of dicts.
    Uses nmcli when available, falls back to iw scan (works in AP mode)."""
    networks = _scan_nmcli()
    if not networks:
        networks = _scan_iw()
    return networks


def _scan_nmcli():
    """Scan using nmcli (only works when NetworkManager controls wlan0)."""
    try:
        subprocess.run(
            ["nmcli", "dev", "wifi", "rescan"],
            capture_output=True, timeout=10
        )
        time.sleep(2)

        result = subprocess.run(
            ["nmcli", "-t", "-f", "SSID,SIGNAL,SECURITY,FREQ", "dev", "wifi", "list"],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode != 0:
            return []

        networks = {}
        for line in result.stdout.strip().split("\n"):
            if not line.strip():
                continue
            parts = line.split(":")
            if len(parts) < 3:
                continue
            ssid = parts[0].strip()
            if not ssid or ssid == "--":
                continue
            signal = int(parts[1]) if parts[1].isdigit() else 0
            security = parts[2].strip() if len(parts) > 2 else ""
            if ssid not in networks or signal > networks[ssid]["signal"]:
                networks[ssid] = {
                    "ssid": ssid,
                    "signal": signal,
                    "security": security,
                    "open": security == "" or security == "--"
                }

        return sorted(networks.values(), key=lambda x: x["signal"], reverse=True)

    except Exception:
        return []


def _scan_iw():
    """Scan using iw (works even in AP mode when nmcli can't scan)."""
    try:
        result = subprocess.run(
            ["sudo", "iw", "dev", "wlan0", "scan"],
            capture_output=True, text=True, timeout=15
        )
        if result.returncode != 0:
            return []

        networks = {}
        current_ssid = None
        current_signal = 0
        current_security = ""

        for line in result.stdout.split("\n"):
            line = line.strip()

            if line.startswith("BSS "):
                # Save previous entry
                if current_ssid and current_ssid != "":
                    if current_ssid not in networks or current_signal > networks[current_ssid]["signal"]:
                        networks[current_ssid] = {
                            "ssid": current_ssid,
                            "signal": current_signal,
                            "security": current_security,
                            "open": current_security == ""
                        }
                current_ssid = None
                current_signal = 0
                current_security = ""

            elif line.startswith("SSID:"):
                current_ssid = line.split(":", 1)[1].strip()

            elif line.startswith("signal:"):
                # iw reports signal in dBm (e.g. -45.00 dBm), convert to percentage
                try:
                    dbm = float(line.split(":")[1].strip().split()[0])
                    # Rough conversion: -30 dBm = 100%, -90 dBm = 0%
                    current_signal = max(0, min(100, int((dbm + 90) * 100 / 60)))
                except (ValueError, IndexError):
                    current_signal = 0

            elif "WPA" in line or "RSN" in line:
                current_security = "WPA2" if "RSN" in line else "WPA"

        # Don't forget the last entry
        if current_ssid and current_ssid != "":
            if current_ssid not in networks or current_signal > networks[current_ssid]["signal"]:
                networks[current_ssid] = {
                    "ssid": current_ssid,
                    "signal": current_signal,
                    "security": current_security,
                    "open": current_security == ""
                }

        return sorted(networks.values(), key=lambda x: x["signal"], reverse=True)

    except Exception as e:
        print(f"[WIFI] iw scan error: {e}")
        return []


def get_wifi_status():
    """Get current WiFi connection status."""
    try:
        result = subprocess.run(
            ["nmcli", "-t", "-f", "GENERAL.STATE,GENERAL.CONNECTION,IP4.ADDRESS",
             "dev", "show", "wlan0"],
            capture_output=True, text=True, timeout=5
        )
        connected = False
        connection_name = ""
        ip_address = ""

        for line in result.stdout.strip().split("\n"):
            if "GENERAL.STATE" in line and "connected" in line.lower():
                connected = "(connected)" in line.lower()
            if "GENERAL.CONNECTION" in line:
                connection_name = line.split(":", 1)[-1].strip()
            if "IP4.ADDRESS" in line:
                ip_address = line.split(":", 1)[-1].strip().split("/")[0]

        return {
            "connected": connected,
            "ssid": connection_name if connected else "",
            "ip": ip_address if connected else "",
            "hostname": "noseknows.local"
        }
    except Exception:
        return {"connected": False, "ssid": "", "ip": "", "hostname": "noseknows.local"}


def connect_to_network(ssid, password=None):
    """
    Connect to a WiFi network. Tears down AP mode in the background
    after saving the connection.
    Returns dict with success status.
    """
    try:
        # First, save the connection profile with nmcli
        cmd = ["nmcli", "dev", "wifi", "connect", ssid]
        if password:
            cmd += ["password", password]
        cmd += ["ifname", "wlan0"]

        # We can't connect while in AP mode — we need to tear down AP first.
        # Do this in a background thread so we can respond to the phone.
        def _do_connect():
            time.sleep(2)  # Give the HTTP response time to reach the phone
            _teardown_ap()
            time.sleep(3)  # Let NetworkManager settle

            # Now connect
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            if result.returncode == 0:
                print(f"[WIFI] Connected to {ssid}")
                # Write connection status for the boot script
                _save_provisioned_network(ssid)
            else:
                print(f"[WIFI] Connection failed: {result.stderr}")
                # If connection failed, restart AP mode
                print("[WIFI] Restarting AP mode...")
                _restart_ap()

        thread = threading.Thread(target=_do_connect, daemon=True)
        thread.start()

        return {"success": True, "message": f"Connecting to {ssid}..."}

    except Exception as e:
        return {"success": False, "message": str(e)}


def _teardown_ap():
    """Stop hostapd and dnsmasq, return wlan0 to NetworkManager."""
    print("[WIFI] Tearing down AP mode...")
    pid_dir = "/tmp/noseknows-demo"

    # Kill hostapd
    subprocess.run(["pkill", "-f", "hostapd.*noseknows"], capture_output=True)
    if os.path.exists(f"{pid_dir}/hostapd.pid"):
        try:
            with open(f"{pid_dir}/hostapd.pid") as f:
                pid = f.read().strip()
            subprocess.run(["kill", pid], capture_output=True)
        except Exception:
            pass

    # Kill dnsmasq
    if os.path.exists(f"{pid_dir}/dnsmasq.pid"):
        try:
            with open(f"{pid_dir}/dnsmasq.pid") as f:
                pid = f.read().strip()
            subprocess.run(["kill", pid], capture_output=True)
        except Exception:
            pass

    # Remove iptables rule
    subprocess.run(
        ["iptables", "-t", "nat", "-D", "PREROUTING", "-i", "wlan0",
         "-p", "tcp", "--dport", "80", "-j", "REDIRECT", "--to-port", "5000"],
        capture_output=True
    )

    # Return interface to NetworkManager
    subprocess.run(["ip", "addr", "flush", "dev", "wlan0"], capture_output=True)
    subprocess.run(["ip", "link", "set", "wlan0", "up"], capture_output=True)
    subprocess.run(["nmcli", "device", "set", "wlan0", "managed", "yes"], capture_output=True)
    subprocess.run(["systemctl", "restart", "NetworkManager"], capture_output=True)

    # Clear the demo mode env flag
    os.environ.pop("NOSEKNOWS_DEMO_MODE", None)

    print("[WIFI] AP mode torn down.")


def _restart_ap():
    """Restart AP mode if WiFi connection fails."""
    script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    subprocess.Popen(
        [os.path.join(script_dir, "start-demo.sh")],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )


def _save_provisioned_network(ssid):
    """Save provisioned network name so boot script knows to skip AP mode."""
    config_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config")
    os.makedirs(config_dir, exist_ok=True)
    filepath = os.path.join(config_dir, "wifi_provisioned.txt")
    with open(filepath, "w") as f:
        f.write(ssid)
    print(f"[WIFI] Saved provisioned network: {ssid}")


def is_provisioned():
    """Check if a WiFi network has been provisioned."""
    config_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config")
    filepath = os.path.join(config_dir, "wifi_provisioned.txt")
    return os.path.exists(filepath)


def get_provisioned_network():
    """Get the name of the provisioned network."""
    config_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config")
    filepath = os.path.join(config_dir, "wifi_provisioned.txt")
    try:
        with open(filepath) as f:
            return f.read().strip()
    except Exception:
        return None


def clear_provisioning():
    """Clear provisioned network — Pi will start in AP mode on next boot."""
    config_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config")
    filepath = os.path.join(config_dir, "wifi_provisioned.txt")
    try:
        os.remove(filepath)
        print("[WIFI] Provisioning cleared. Will start in AP mode on next boot.")
    except FileNotFoundError:
        pass
