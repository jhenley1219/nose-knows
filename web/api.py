#!/usr/bin/env python3
"""
Flask API for BME688 Sniffer Web Interface
"""

import os
import sys
import json
import pickle
import time
import threading
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from flask import Flask, jsonify, request
from flask_cors import CORS
from twilio.rest import Client
from twilio.base.exceptions import TwilioRestException

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier, IsolationForest

try:
    import bme680
    HAS_SENSOR = True
except ImportError:
    HAS_SENSOR = False
    print("[WARNING] bme680 not available - running in simulation mode")

try:
    import lgpio
    HAS_GPIO = True
except ImportError:
    HAS_GPIO = False
    print("[WARNING] lgpio not available - running in simulation mode")

try:
    import pygame
    pygame.mixer.init()
    HAS_PYGAME = True
except ImportError:
    HAS_PYGAME = False
    print("[WARNING] pygame not available - audio disabled")
except pygame.error as e:
    HAS_PYGAME = False
    print(f"[WARNING] pygame mixer initialization failed: {e} - audio disabled")

# --- Configuration ---
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR = os.path.join(BASE_DIR, "model")
DATA_DIR = os.path.join(BASE_DIR, "data")
AUDIO_DIR = os.path.join(BASE_DIR, "audio")
CONFIG_DIR = os.path.join(BASE_DIR, "config")
SETTINGS_FILE = os.path.join(CONFIG_DIR, "settings.json")
BEHAVIORS_FILE = os.path.join(CONFIG_DIR, "behaviors.json")

# GPIO Pin Configuration
SERVO_PIN = 18
RED_LED = 17
GREEN_LED = 27
BLUE_LED = 22
BUTTON_PIN = 26

app = Flask(__name__)
CORS(app)

# Global state
sensor = None
sensor_config = None
gpio_handle = None
collecting = False
collection_thread = None
collected_samples = []
current_session_samples = []
prediction_thread = None
prediction_active = False
prediction_results = {"label": None, "confidence": 0, "timestamp": 0}
_prediction_was_running = False
stop_blink = False
blink_thread = None
current_led_color = {"r": 0, "g": 0, "b": 0}
active_behavior_id = "base"
current_reading_count = 0


def get_persistent_server_url():
    """Read server URL from file"""
    url_file_path = os.path.join(BASE_DIR, 'tunnel-url.txt')
    if os.path.exists(url_file_path):
        with open(url_file_path, 'r') as f:
            return f.read().strip()
    return "http://localhost:5000"



def cleanup_gpio():
    """Clean up GPIO resources"""
    global gpio_handle
    if gpio_handle is not None and HAS_GPIO:
        try:
            # Turn off all LEDs (0 = off)
            lgpio.gpio_write(gpio_handle, RED_LED, 0)
            lgpio.gpio_write(gpio_handle, GREEN_LED, 0)
            lgpio.gpio_write(gpio_handle, BLUE_LED, 0)
            # Free the GPIO pins
            lgpio.gpio_free(gpio_handle, RED_LED)
            lgpio.gpio_free(gpio_handle, GREEN_LED)
            lgpio.gpio_free(gpio_handle, BLUE_LED)
            lgpio.gpio_free(gpio_handle, SERVO_PIN)
            lgpio.gpio_free(gpio_handle, BUTTON_PIN)
            lgpio.gpiochip_close(gpio_handle)
            gpio_handle = None
            print("[GPIO] Cleaned up successfully")
        except Exception as e:
            print(f"[GPIO] Error during cleanup: {e}")
            gpio_handle = None


def init_gpio():
    """Initialize GPIO pins for LEDs, button, and servo"""
    global gpio_handle
    if not HAS_GPIO:
        print("[GPIO] lgpio library not available - GPIO disabled")
        return False  # Return False when library not available

    # Clean up any existing GPIO handle first
    if gpio_handle is not None:
        cleanup_gpio()

    try:
        if HAS_PYGAME:
            try:
                pygame.mixer.init()
                print("[GPIO] Audio initialized")
            except Exception as audio_err:
                print(f"[GPIO] Audio init failed (non-critical): {audio_err}")

        gpio_handle = lgpio.gpiochip_open(0)
        print(f"[GPIO] Opened gpiochip0, handle={gpio_handle}")

        # Claim output pins for LEDs (initial value 0 = off)
        lgpio.gpio_claim_output(gpio_handle, RED_LED, 0)
        print(f"[GPIO] Claimed RED_LED pin {RED_LED}")

        lgpio.gpio_claim_output(gpio_handle, GREEN_LED, 0)
        print(f"[GPIO] Claimed GREEN_LED pin {GREEN_LED}")

        lgpio.gpio_claim_output(gpio_handle, BLUE_LED, 0)
        print(f"[GPIO] Claimed BLUE_LED pin {BLUE_LED}")

        lgpio.gpio_claim_output(gpio_handle, SERVO_PIN, 0)
        print(f"[GPIO] Claimed SERVO_PIN pin {SERVO_PIN}")

        lgpio.gpio_claim_input(gpio_handle, BUTTON_PIN, lgpio.SET_PULL_UP)
        print(f"[GPIO] Claimed BUTTON_PIN pin {BUTTON_PIN}")

        # Test LED by flashing briefly (direct logic: 1=ON, 0=OFF)
        print("[GPIO] Testing LED (direct logic: 1=ON, 0=OFF)...")
        lgpio.gpio_write(gpio_handle, RED_LED, 1)  # RED on
        time.sleep(0.1)
        lgpio.gpio_write(gpio_handle, RED_LED, 0)  # RED off
        lgpio.gpio_write(gpio_handle, GREEN_LED, 1)  # GREEN on
        time.sleep(0.1)
        lgpio.gpio_write(gpio_handle, GREEN_LED, 0)  # GREEN off
        lgpio.gpio_write(gpio_handle, BLUE_LED, 1)  # BLUE on
        time.sleep(0.1)
        lgpio.gpio_write(gpio_handle, BLUE_LED, 0)  # BLUE off

        set_color(0, 0, 0)  # All off
        print("[GPIO] Initialized successfully - LEDs tested")
        return True
    except Exception as e:
        print(f"[GPIO] Error initializing: {e}")
        import traceback
        traceback.print_exc()
        gpio_handle = None
        return False


def set_color(r, g, b):
    """Set RGB LED color (1=on, 0=off)"""
    global current_led_color
    current_led_color = {"r": r, "g": g, "b": b}
    if gpio_handle is not None and HAS_GPIO:
        # Direct logic: 1=ON, 0=OFF
        lgpio.gpio_write(gpio_handle, RED_LED, r)
        lgpio.gpio_write(gpio_handle, GREEN_LED, g)
        lgpio.gpio_write(gpio_handle, BLUE_LED, b)


def set_servo(percent):
    """Set servo position using PWM percentage"""
    if gpio_handle is not None and HAS_GPIO:
        lgpio.tx_pwm(gpio_handle, SERVO_PIN, 50, percent)
        time.sleep(0.5)
        lgpio.tx_pwm(gpio_handle, SERVO_PIN, 50, 0)


_audio_process = None

def play_audio(audio_key):
    """Play audio file by key using ffplay (subprocess)"""
    global _audio_process
    import subprocess

    print(f"[AUDIO] play_audio called with: '{audio_key}'", flush=True)

    audio_files = {
        "training_instruction_1": os.path.join(AUDIO_DIR, "training-instruction-1.mp3"),
        "training_instruction_2": os.path.join(AUDIO_DIR, "training-instruction-2.mp3"),
        "training_complete": os.path.join(AUDIO_DIR, "training-complete.mp3"),
        "sneeze": os.path.join(AUDIO_DIR, "sneeze.mp3"),
        "fresh_sigh": os.path.join(AUDIO_DIR, "fresh-sigh.mp3"),
    }

    path = audio_files.get(audio_key, audio_key)
    if os.path.exists(path):
        try:
            # Kill any currently playing audio
            if _audio_process and _audio_process.poll() is None:
                _audio_process.terminate()

            print(f"[AUDIO] Playing: {path}", flush=True)
            print(f"[AUDIO] PULSE_SERVER={os.environ.get('PULSE_SERVER', 'NOT SET')}", flush=True)
            print(f"[AUDIO] XDG_RUNTIME_DIR={os.environ.get('XDG_RUNTIME_DIR', 'NOT SET')}", flush=True)
            _audio_process = subprocess.Popen(
                ["ffplay", "-nodisp", "-autoexit", "-loglevel", "error", path],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            # Log errors in background thread so we don't block
            def _log_audio_output(proc):
                stdout, stderr = proc.communicate()
                if stderr:
                    print(f"[AUDIO] ffplay stderr: {stderr.decode(errors='replace')}", flush=True)
                print(f"[AUDIO] ffplay exited with code {proc.returncode}", flush=True)
            threading.Thread(target=_log_audio_output, args=(_audio_process,), daemon=True).start()
            print(f"[AUDIO] ffplay started (pid {_audio_process.pid})", flush=True)
        except FileNotFoundError:
            print("[AUDIO] ffplay not found - trying aplay", flush=True)
            try:
                _audio_process = subprocess.Popen(
                    ["aplay", path],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL
                )
            except Exception as e:
                print(f"[AUDIO] No audio player available: {e}", flush=True)
        except Exception as e:
            print(f"[AUDIO] Error playing audio: {e}", flush=True)
    else:
        print(f"[AUDIO] File not found: {path}", flush=True)


def blink_led(color, interval=0.5):
    """Blink LED in a separate thread"""
    global stop_blink, blink_thread
    stop_blink = False

    def _blink():
        on_state = True
        while not stop_blink:
            if on_state:
                set_color(*color)
            else:
                set_color(0, 0, 0)
            on_state = not on_state
            time.sleep(interval)
        set_color(0, 0, 0)

    blink_thread = threading.Thread(target=_blink, daemon=True)
    blink_thread.start()


def stop_blinking():
    """Stop LED blinking"""
    global stop_blink
    stop_blink = True
    if blink_thread and blink_thread.is_alive():
        blink_thread.join(timeout=1)


def load_settings():
    """Load settings from JSON file"""
    default_settings = {
        "contacts": [],
        "email_config": {
            "smtp_server": "smtp.gmail.com",
            "smtp_port": 587,
            "sender_email": "",
            "sender_password": "",
            "enabled": False
        },
        "twilio_config": {
            "account_sid": "",
            "auth_token": "",
            "from_number": "",
            "enabled": False
        },
        "notification_triggers": {
            "on_startup": True,
            "on_prediction": False
        },
        "auto_predict": {
            "enabled": False
        }
    }

    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, 'r') as f:
                settings = json.load(f)
                # Merge with defaults to handle missing keys
                for key in default_settings:
                    if key not in settings:
                        settings[key] = default_settings[key]
                    elif isinstance(default_settings[key], dict):
                        for sub_key in default_settings[key]:
                            if sub_key not in settings[key]:
                                settings[key][sub_key] = default_settings[key][sub_key]
                return settings
        except Exception as e:
            print(f"[SETTINGS] Error loading settings: {e}")

    return default_settings


def save_settings(settings):
    """Save settings to JSON file"""
    os.makedirs(CONFIG_DIR, exist_ok=True)
    try:
        with open(SETTINGS_FILE, 'w') as f:
            json.dump(settings, f, indent=2)
        print(f"[SETTINGS] Saved to {SETTINGS_FILE}")
        return True
    except Exception as e:
        print(f"[SETTINGS] Error saving settings: {e}")
        return False


def load_behaviors():
    """Load behaviors from JSON file"""
    default_behaviors = [
        {
            "id": "base",
            "name": "Base (Default)",
            "audio": "",
            "led": {"r": 0, "g": 0, "b": 0},
            "servo": 0,
            "created": "2024-01-01T00:00:00"
        }
    ]

    if os.path.exists(BEHAVIORS_FILE):
        try:
            with open(BEHAVIORS_FILE, 'r') as f:
                data = json.load(f)
                behaviors = data.get("behaviors", default_behaviors)
                # Ensure base behavior exists
                if not any(b["id"] == "base" for b in behaviors):
                    behaviors.insert(0, default_behaviors[0])
                return behaviors
        except Exception as e:
            print(f"[BEHAVIORS] Error loading behaviors: {e}")

    return default_behaviors


def save_behaviors(behaviors):
    """Save behaviors to JSON file"""
    os.makedirs(CONFIG_DIR, exist_ok=True)
    try:
        with open(BEHAVIORS_FILE, 'w') as f:
            json.dump({"behaviors": behaviors}, f, indent=2)
        print(f"[BEHAVIORS] Saved to {BEHAVIORS_FILE}")
        return True
    except Exception as e:
        print(f"[BEHAVIORS] Error saving behaviors: {e}")
        return False


def execute_behavior(behavior):
    """Execute a behavior - set LED, servo, and play audio"""
    global active_behavior_id

    # Stop any current blinking
    stop_blinking()

    # Set LED color
    led = behavior.get("led", {"r": 0, "g": 0, "b": 0})
    set_color(led.get("r", 0), led.get("g", 0), led.get("b", 0))

    # Set servo position - convert 0-100 to appropriate PWM value
    # Servo typically uses 2.5% (0 degrees) to 12.5% (180 degrees)
    servo_percent = behavior.get("servo", 0)
    print(f"[BEHAVIOR] Servo percent from behavior: {servo_percent}")
    if servo_percent > 0:
        pwm_value = 2.5 + (servo_percent / 100.0) * 10.0  # Maps 0-100 to 2.5-12.5
        print(f"[BEHAVIOR] Setting servo PWM to: {pwm_value}")
        set_servo(pwm_value)
    else:
        print(f"[BEHAVIOR] Servo is 0%, skipping servo movement")

    # Play audio
    audio_file = behavior.get("audio", "")
    print(f"[BEHAVIOR] Audio file from behavior: '{audio_file}'", flush=True)
    if audio_file:
        audio_path = os.path.join(AUDIO_DIR, audio_file)
        print(f"[BEHAVIOR] Full audio path: {audio_path}", flush=True)
        print(f"[BEHAVIOR] File exists: {os.path.exists(audio_path)}", flush=True)
        print(f"[BEHAVIOR] HAS_PYGAME: {HAS_PYGAME}", flush=True)
        if os.path.exists(audio_path):
            play_audio(audio_path)
        else:
            print(f"[BEHAVIOR] Audio file not found: {audio_path}", flush=True)
    else:
        print(f"[BEHAVIOR] No audio file configured for this behavior", flush=True)

    active_behavior_id = behavior.get("id", "base")
    print(f"[BEHAVIOR] Executed: {behavior.get('name', 'Unknown')}", flush=True)


def send_notification_sms(message_body):
    """Send SMS notification to all contacts"""
    settings = load_settings()
    twilio_config = settings.get("twilio_config", {})
    contacts = settings.get("contacts", [])

    if not twilio_config.get("enabled", False):
        print("[SMS] Twilio notifications disabled")
        return False

    if not contacts:
        print("[SMS] No contacts configured")
        return False

    if not all([twilio_config.get("account_sid"), twilio_config.get("auth_token"), twilio_config.get("from_number")]):
        print("[SMS] Twilio credentials not fully configured")
        return False

    try:
        client = Client(twilio_config["account_sid"], twilio_config["auth_token"])
        sent_count = 0
        for contact in contacts:
            phone_number = contact.get("phone")
            if phone_number:
                try:
                    message = client.messages.create(
                        body=message_body,
                        from_=twilio_config["from_number"],
                        to=phone_number
                    )
                    print(f"[SMS] Sent to {phone_number} (SID: {message.sid})")
                    sent_count += 1
                except TwilioRestException as e:
                    print(f"[SMS] Error sending to {phone_number}: {e}")

        print(f"[SMS] Successfully sent {sent_count} messages")
        return True

    except Exception as e:
        print(f"[SMS] Error sending SMS: {e}")
        return False


def send_notification_email(subject, message_body):
    """Send email notification to all contacts with email addresses"""
    settings = load_settings()
    email_config = settings.get("email_config", {})
    contacts = settings.get("contacts", [])

    if not email_config.get("enabled", False):
        print("[EMAIL] Email notifications disabled")
        return False

    if not contacts:
        print("[EMAIL] No contacts configured")
        return False

    sender_email = email_config.get("sender_email", "")
    sender_password = email_config.get("sender_password", "")
    smtp_server = email_config.get("smtp_server", "smtp.gmail.com")
    smtp_port = email_config.get("smtp_port", 587)

    if not all([sender_email, sender_password]):
        print("[EMAIL] Email credentials not fully configured")
        return False

    try:
        # Connect to SMTP server
        server = smtplib.SMTP(smtp_server, smtp_port)
        server.starttls()
        server.login(sender_email, sender_password)

        sent_count = 0
        for contact in contacts:
            recipient_email = contact.get("email")
            if recipient_email:
                try:
                    msg = MIMEMultipart()
                    msg['From'] = sender_email
                    msg['To'] = recipient_email
                    msg['Subject'] = subject

                    msg.attach(MIMEText(message_body, 'plain'))
                    server.sendmail(sender_email, recipient_email, msg.as_string())
                    print(f"[EMAIL] Sent to {recipient_email}")
                    sent_count += 1
                except Exception as e:
                    print(f"[EMAIL] Error sending to {recipient_email}: {e}")

        server.quit()
        print(f"[EMAIL] Successfully sent {sent_count} emails")
        return sent_count > 0

    except Exception as e:
        print(f"[EMAIL] Error sending email: {e}")
        return False


def send_startup_notification():
    """Send notification when server starts"""
    server_url = get_persistent_server_url()
    settings = load_settings()

    if not settings.get("notification_triggers", {}).get("on_startup", True):
        return

    message = f"BME688 Sniffer is online. Access it at: {server_url}"
    send_notification_sms(message)
    send_notification_email("BME688 Sniffer Online", message)


def init_sensor_device():
    """Initialize BME688 sensor"""
    global sensor, sensor_config

    if not HAS_SENSOR:
        # Load config anyway for simulation
        config_path = os.path.join(CONFIG_DIR, "default.bmeconfig")
        try:
            with open(config_path, 'r') as f:
                sensor_config = json.load(f)
            print("[SENSOR] Running in simulation mode")
            return True
        except Exception as e:
            print(f"[SENSOR] Error loading config: {e}")
            return False

    try:
        sensor = bme680.BME680(bme680.I2C_ADDR_PRIMARY)
        sensor.set_humidity_oversample(bme680.OS_2X)
        sensor.set_pressure_oversample(bme680.OS_4X)
        sensor.set_temperature_oversample(bme680.OS_8X)
        sensor.set_filter(bme680.FILTER_SIZE_3)
        sensor.set_gas_status(bme680.ENABLE_GAS_MEAS)

        config_path = os.path.join(CONFIG_DIR, "default.bmeconfig")
        with open(config_path, 'r') as f:
            sensor_config = json.load(f)

        heater_profile = sensor_config["configBody"]["heaterProfiles"][0]
        temp_prof = [t[0] for t in heater_profile["temperatureTimeVectors"]]
        dur_prof = [t[1] for t in heater_profile["temperatureTimeVectors"]]

        for i in range(min(len(temp_prof), 10)):
            sensor.set_gas_heater_profile(
                temperature=temp_prof[i],
                duration=dur_prof[i] * heater_profile["timeBase"],
                nb_profile=i
            )
        sensor.select_gas_heater_profile(0)

        print("[SENSOR] BME688 initialized successfully")
        return True
    except Exception as e:
        print(f"[SENSOR] Error initializing: {e}")
        return False


def burn_in_sensor(duration=30):
    """Perform sensor burn-in"""
    global sensor
    if not HAS_SENSOR or sensor is None:
        print(f"[SENSOR] Simulating burn-in for {duration} seconds...")
        time.sleep(min(duration, 5))  # Short delay in simulation
        return

    print(f"[SENSOR] Performing burn-in for {duration} seconds...")
    start_time = time.time()
    while time.time() - start_time < duration:
        if sensor.get_sensor_data() and sensor.data.heat_stable:
            gas = sensor.data.gas_resistance
            print(f"  Burn-in... {gas:.2f} Ohms", end='\r')
        time.sleep(1)
    print("\n[SENSOR] Burn-in complete")


def collect_sample():
    """Collect sensor readings until user stops collection"""
    global sensor, sensor_config, collecting, current_reading_count

    data_block = []
    sensor_index = 0
    sensor_id = 0
    start_time = time.time()
    gas_index = 0
    current_reading_count = 0

    set_color(0, 0, 1)  # Blue LED while collecting

    while collecting:
        if HAS_SENSOR and sensor is not None:
            if sensor.get_sensor_data() and sensor.data.heat_stable:
                timestamp_ms = int((time.time() - start_time) * 1000)
                unix_time = int(time.time())

                row = [
                    sensor_index,
                    sensor_id,
                    timestamp_ms,
                    unix_time,
                    sensor.data.temperature,
                    sensor.data.pressure,
                    sensor.data.humidity,
                    sensor.data.gas_resistance * 1000,
                    gas_index % 10,
                    1,
                    0,
                    0
                ]
                data_block.append(row)
                gas_index += 1
                current_reading_count = len(data_block)
                num_vectors = len(data_block) // 10
                print(f"  Readings: {len(data_block)} ({num_vectors} feature vectors)", end='\r')
        else:
            # Simulation mode
            timestamp_ms = int((time.time() - start_time) * 1000)
            unix_time = int(time.time())

            row = [
                sensor_index,
                sensor_id,
                timestamp_ms,
                unix_time,
                25.0 + np.random.randn() * 2,  # temp
                1013.0 + np.random.randn() * 5,  # pressure
                50.0 + np.random.randn() * 10,  # humidity
                100000 + np.random.randn() * 10000,  # gas resistance
                gas_index % 10,
                1,
                0,
                0
            ]
            data_block.append(row)
            gas_index += 1
            current_reading_count = len(data_block)
            num_vectors = len(data_block) // 10
            print(f"  Readings: {len(data_block)} ({num_vectors} feature vectors)", end='\r')

        time.sleep(1)

    set_color(0, 0, 0)  # Turn off LED
    print(f"\n[COLLECT] Collected {len(data_block)} readings ({len(data_block) // 10} feature vectors)")
    current_reading_count = 0
    return data_block


def save_sample_data(data_block, label):
    """Save collected data to a .bmerawdata file"""
    global sensor_config

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{timestamp}_{label}.bmerawdata"
    filepath = os.path.join(DATA_DIR, filename)

    os.makedirs(DATA_DIR, exist_ok=True)

    bmerawdata = {
        "configHeader": sensor_config.get("configHeader", {}),
        "configBody": sensor_config.get("configBody", {}),
        "rawDataHeader": {
            **sensor_config.get("rawDataHeader", {}),
            "dateCreated": str(int(time.time())),
            "dateCreated_ISO": datetime.now().isoformat()
        },
        "rawDataBody": {
            "dataColumns": sensor_config.get("rawDataBody", {}).get("dataColumns", []),
            "dataBlock": data_block
        }
    }

    with open(filepath, 'w') as f:
        json.dump(bmerawdata, f, indent=2)

    print(f"[DATA] Saved as {filename}")
    return filepath


def create_feature_vectors(data_block):
    """Convert data block into feature vectors"""
    num_steps_per_cycle = 10
    feature_vectors = []

    if not data_block:
        return feature_vectors

    data_by_sensor = {}
    for row in data_block:
        sensor_idx = row[0]
        if sensor_idx not in data_by_sensor:
            data_by_sensor[sensor_idx] = []
        data_by_sensor[sensor_idx].append(row)

    first_sensor_idx = sorted(data_by_sensor.keys())[0]
    sensor_data = data_by_sensor[first_sensor_idx]

    num_cycles = len(sensor_data) // num_steps_per_cycle

    for i in range(num_cycles):
        start_idx = i * num_steps_per_cycle
        end_idx = start_idx + num_steps_per_cycle
        cycle_data = sensor_data[start_idx:end_idx]

        if len(cycle_data) < num_steps_per_cycle:
            continue

        resistances = [row[7] for row in cycle_data]
        avg_temp = np.mean([row[4] for row in cycle_data])
        avg_pressure = np.mean([row[5] for row in cycle_data])
        avg_humidity = np.mean([row[6] for row in cycle_data])

        feature_vector = resistances + [avg_temp, avg_pressure, avg_humidity]
        feature_vectors.append(feature_vector)

    return feature_vectors


def load_data_files(file_paths_and_labels):
    """Load multiple .bmerawdata files and create training dataset"""
    all_features = []
    all_labels = []
    heater_config = None

    for file_path, label_id in file_paths_and_labels.items():
        print(f"[TRAIN] Processing {os.path.basename(file_path)}...")
        try:
            with open(file_path, 'r') as f:
                data = json.load(f)

            if heater_config is None:
                heater_config = {
                    "heater_profiles": data.get("configBody", {}).get("heaterProfiles", []),
                    "sensor_configurations": data.get("configBody", {}).get("sensorConfigurations", [])
                }

            data_block = data.get("rawDataBody", {}).get("dataBlock", [])
            feature_vectors = create_feature_vectors(data_block)
            all_features.extend(feature_vectors)
            all_labels.extend([label_id] * len(feature_vectors))
        except Exception as e:
            print(f"[TRAIN] Error loading {file_path}: {e}")

    return np.array(all_features), np.array(all_labels), heater_config


def train_model_with_samples(samples, model_name, label_behaviors=None):
    """Train model with collected samples. Supports single-label (IsolationForest) and multi-label (RandomForest)."""
    print(f"[TRAIN] Training model '{model_name}' with {len(samples)} samples...")

    if label_behaviors is None:
        label_behaviors = {}

    # Group samples by label
    label_to_id = {}
    id_to_label = {}
    file_paths_and_labels = {}

    for sample in samples:
        label = sample["label"]
        file_path = sample["file_path"]

        if label not in label_to_id:
            label_id = len(label_to_id)
            label_to_id[label] = label_id
            id_to_label[label_id] = label

        file_paths_and_labels[file_path] = label_to_id[label]

    X, y, heater_config = load_data_files(file_paths_and_labels)

    if X.shape[0] == 0:
        print("[TRAIN] No data loaded. Training failed.")
        return False

    print(f"[TRAIN] Loaded {X.shape[0]} samples, {X.shape[1]} features")

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # Save model to named directory
    model_save_dir = os.path.join(MODEL_DIR, model_name)
    os.makedirs(model_save_dir, exist_ok=True)

    if len(label_to_id) == 1:
        # Single-label mode: IsolationForest (novelty detection)
        single_label = list(label_to_id.keys())[0]
        print(f"[TRAIN] Single-label mode: training IsolationForest for '{single_label}'")

        model = IsolationForest(n_estimators=100, contamination=0.1, random_state=42)
        model.fit(X_scaled)

        # Evaluate on training data
        train_predictions = model.predict(X_scaled)
        inlier_ratio = float(np.sum(train_predictions == 1)) / len(train_predictions)
        print(f"[TRAIN] Inlier ratio on training data: {inlier_ratio:.4f}")

        model_type = "isolation_forest"
        train_acc = inlier_ratio
        val_acc = inlier_ratio

        # For IsolationForest, labels_map maps inlier (1) to the trained label, outlier (-1) to UNKNOWN
        labels_map = {1: single_label, -1: "UNKNOWN"}
    else:
        # Multi-label mode: RandomForestClassifier
        print("[TRAIN] Multi-label mode: training RandomForestClassifier...")

        # Split data if enough samples
        if X.shape[0] >= 4:
            X_train, X_val, y_train, y_val = train_test_split(
                X_scaled, y, test_size=0.2, random_state=42, stratify=y
            )
        else:
            X_train, y_train = X_scaled, y
            X_val, y_val = X_scaled, y

        model = RandomForestClassifier(n_estimators=100, random_state=42, n_jobs=-1)
        model.fit(X_train, y_train)

        train_acc = model.score(X_train, y_train)
        val_acc = model.score(X_val, y_val)
        print(f"[TRAIN] Training Accuracy: {train_acc:.4f}")
        print(f"[TRAIN] Validation Accuracy: {val_acc:.4f}")

        model_type = "random_forest"
        labels_map = {int(k): v for k, v in id_to_label.items()}

    with open(os.path.join(model_save_dir, "bme688_model.pkl"), 'wb') as f:
        pickle.dump(model, f)

    with open(os.path.join(model_save_dir, "labels.json"), 'w') as f:
        json.dump({str(k): v for k, v in labels_map.items()}, f)

    with open(os.path.join(model_save_dir, "scaler.pkl"), 'wb') as f:
        pickle.dump(scaler, f)

    if heater_config:
        with open(os.path.join(model_save_dir, "heater_config.json"), 'w') as f:
            json.dump(heater_config, f)

    # Save metadata
    metadata = {
        "name": model_name,
        "created": datetime.now().isoformat(),
        "labels": list(label_to_id.keys()),
        "model_type": model_type,
        "num_samples": len(samples),
        "train_accuracy": float(train_acc),
        "val_accuracy": float(val_acc),
        "label_behaviors": label_behaviors
    }
    with open(os.path.join(model_save_dir, "metadata.json"), 'w') as f:
        json.dump(metadata, f, indent=2)

    print(f"[TRAIN] Model saved to {model_save_dir} (type: {model_type})")
    return True


def load_model(model_name):
    """Load a trained model by name, including metadata"""
    model_path = os.path.join(MODEL_DIR, model_name)

    try:
        with open(os.path.join(model_path, "bme688_model.pkl"), 'rb') as f:
            model = pickle.load(f)
        with open(os.path.join(model_path, "labels.json"), 'r') as f:
            labels_map = json.load(f)
            labels_map = {int(k): v for k, v in labels_map.items()}
        with open(os.path.join(model_path, "scaler.pkl"), 'rb') as f:
            scaler = pickle.load(f)

        # Load metadata for model_type and label_behaviors
        metadata = {}
        metadata_path = os.path.join(model_path, "metadata.json")
        if os.path.exists(metadata_path):
            with open(metadata_path, 'r') as f:
                metadata = json.load(f)

        return model, labels_map, scaler, metadata
    except Exception as e:
        print(f"[PREDICT] Error loading model: {e}")
        return None, None, None, None


def _predict_with_model(model, scaler, labels_map, metadata, feature_vector):
    """Run prediction on a single feature vector, handling both model types."""
    model_type = metadata.get("model_type", "random_forest")
    feature_np = np.array([feature_vector], dtype=np.float32)
    scaled_features = scaler.transform(feature_np)

    if model_type == "isolation_forest":
        prediction = model.predict(scaled_features)[0]  # 1 = inlier, -1 = outlier
        decision_score = model.decision_function(scaled_features)[0]
        # Map decision_function to 0-1 confidence (higher = more confident it's inlier)
        confidence = float(max(0.0, min(1.0, 0.5 + decision_score)))
        predicted_label = labels_map.get(prediction, "UNKNOWN")
    else:
        prediction_proba = model.predict_proba(scaled_features)[0]
        predicted_id = np.argmax(prediction_proba)
        confidence = float(prediction_proba[predicted_id])
        predicted_label = labels_map.get(predicted_id, "Unknown")

    return predicted_label, confidence


def _execute_label_behavior(predicted_label, metadata):
    """Execute the behavior assigned to a predicted label."""
    label_behaviors = metadata.get("label_behaviors", {})
    behavior_id = label_behaviors.get(predicted_label, "base")

    behaviors = load_behaviors()
    behavior = next((b for b in behaviors if b["id"] == behavior_id), None)

    if behavior is None:
        # Fallback to base behavior
        behavior = next((b for b in behaviors if b["id"] == "base"), None)

    if behavior:
        execute_behavior(behavior)
    else:
        print(f"[PREDICT] No behavior found for label '{predicted_label}', behavior_id '{behavior_id}'")


def prediction_loop(model_name):
    """Run predictions in a background thread"""
    global prediction_active, prediction_results, sensor

    model, labels_map, scaler, metadata = load_model(model_name)
    if model is None:
        prediction_active = False
        return

    has_label_behaviors = bool(metadata.get("label_behaviors"))

    resistance_buffer = []
    previous_prediction = None

    while prediction_active:
        if HAS_SENSOR and sensor is not None:
            if sensor.get_sensor_data() and sensor.data.heat_stable:
                resistance_buffer.append(sensor.data.gas_resistance)

                if len(resistance_buffer) > 10:
                    resistance_buffer = resistance_buffer[-10:]

                if len(resistance_buffer) >= 10:
                    feature_vector = resistance_buffer[-10:] + [
                        sensor.data.temperature,
                        sensor.data.pressure,
                        sensor.data.humidity
                    ]

                    predicted_label, confidence = _predict_with_model(
                        model, scaler, labels_map, metadata, feature_vector
                    )

                    prediction_results = {
                        "label": predicted_label,
                        "confidence": confidence,
                        "timestamp": time.time()
                    }

                    # Handle mode changes
                    if predicted_label != previous_prediction:
                        if has_label_behaviors:
                            _execute_label_behavior(predicted_label, metadata)
                        else:
                            # Legacy hardcoded behavior for old models
                            if predicted_label.upper() == "AIR":
                                set_color(0, 1, 0)  # Green
                                set_servo(5.0)
                                play_audio("fresh_sigh")
                            else:
                                set_color(1, 0, 0)  # Red
                                set_servo(7.5)
                                play_audio("sneeze")
                        previous_prediction = predicted_label
        else:
            # Simulation mode
            if len(resistance_buffer) < 10:
                resistance_buffer.append(100000 + np.random.randn() * 10000)
            else:
                resistance_buffer = resistance_buffer[-9:] + [100000 + np.random.randn() * 10000]

            if len(resistance_buffer) >= 10:
                feature_vector = resistance_buffer[-10:] + [25.0, 1013.0, 50.0]

                predicted_label, confidence = _predict_with_model(
                    model, scaler, labels_map, metadata, feature_vector
                )

                prediction_results = {
                    "label": predicted_label,
                    "confidence": confidence,
                    "timestamp": time.time()
                }

                if predicted_label != previous_prediction:
                    if has_label_behaviors:
                        _execute_label_behavior(predicted_label, metadata)
                    previous_prediction = predicted_label

        time.sleep(1)

    set_color(0, 0, 0)


# --- API Routes ---

@app.route('/api/status', methods=['GET'])
def get_status():
    """Get system status"""
    # Sensor is ready if:
    # 1. Real sensor object exists (hardware connected), OR
    # 2. In simulation mode AND config was loaded successfully
    sensor_is_ready = (sensor is not None) or (not HAS_SENSOR and sensor_config is not None)

    # GPIO is ready only if handle was successfully obtained
    gpio_is_ready = gpio_handle is not None

    # Simulation mode: library not available OR library available but hardware failed
    in_simulation = not HAS_SENSOR or (HAS_SENSOR and sensor is None and sensor_config is not None)

    return jsonify({
        "sensor_ready": sensor_is_ready,
        "gpio_ready": gpio_is_ready,
        "collecting": collecting,
        "prediction_active": prediction_active,
        "simulation_mode": in_simulation,
        "has_sensor_library": HAS_SENSOR,
        "has_gpio_library": HAS_GPIO,
        "sensor_hardware_connected": sensor is not None,
        "gpio_hardware_connected": gpio_handle is not None
    })


@app.route('/api/init', methods=['POST'])
def initialize():
    """Initialize sensor and GPIO"""
    global sensor, sensor_config

    errors = []
    warnings = []

    gpio_ok = init_gpio()
    if not gpio_ok:
        if not HAS_GPIO:
            errors.append("lgpio library not installed - LED control unavailable")
        else:
            errors.append("Failed to initialize GPIO - check hardware connections")

    sensor_ok = init_sensor_device()
    if not sensor_ok:
        if not HAS_SENSOR:
            warnings.append("bme680 library not installed - running in simulation mode")
        else:
            errors.append("Failed to initialize BME688 sensor - check I2C connection")
    elif not HAS_SENSOR:
        warnings.append("Running in simulation mode (sensor library not available)")
    elif sensor is None:
        warnings.append("Running in simulation mode (sensor hardware not connected)")

    if sensor_ok and (sensor is not None or not HAS_SENSOR):
        # Quick burn-in (5 seconds for web)
        threading.Thread(target=burn_in_sensor, args=(5,), daemon=True).start()

    # Consider success if at least config loaded (simulation mode works)
    overall_success = sensor_ok and (gpio_ok or not HAS_GPIO)

    return jsonify({
        "success": overall_success,
        "gpio_ready": gpio_ok,
        "sensor_ready": sensor_ok,
        "simulation_mode": not HAS_SENSOR or (HAS_SENSOR and sensor is None),
        "errors": errors,
        "warnings": warnings
    })


@app.route('/api/train/collect', methods=['POST'])
def start_collection():
    """Start collecting a sample"""
    global collecting, collection_thread, prediction_active, _prediction_was_running

    if collecting:
        return jsonify({"error": "Already collecting"}), 400

    # Stop prediction during training to avoid sensor contention
    if prediction_active:
        print("[TRAIN] Stopping prediction for training...")
        _prediction_was_running = True
        prediction_active = False
        time.sleep(2)  # Wait for prediction thread to exit
    else:
        _prediction_was_running = False

    data = request.json
    label = data.get("label", "UNKNOWN")

    collecting = True
    blink_led((0, 0, 1), interval=0.3)  # Blink blue

    def collect_worker():
        global collecting, current_session_samples
        data_block = collect_sample()
        stop_blinking()

        if len(data_block) < 10:
            print(f"[COLLECT] WARNING: Only {len(data_block)} readings collected. Need at least 10 for 1 feature vector.")

        if len(data_block) > 0:
            file_path = save_sample_data(data_block, label)
            current_session_samples.append({
                "label": label,
                "file_path": file_path,
                "timestamp": datetime.now().isoformat(),
                "num_readings": len(data_block)
            })

        collecting = False

    collection_thread = threading.Thread(target=collect_worker, daemon=True)
    collection_thread.start()

    return jsonify({"success": True, "message": f"Collecting sample for '{label}'"})


@app.route('/api/train/stop', methods=['POST'])
def stop_collection():
    """Stop collecting current sample"""
    global collecting
    collecting = False
    stop_blinking()
    set_color(0, 0, 0)
    return jsonify({"success": True})


@app.route('/api/train/status', methods=['GET'])
def get_training_status():
    """Get current training session status"""
    return jsonify({
        "collecting": collecting,
        "samples": current_session_samples,
        "sample_count": len(current_session_samples),
        "reading_count": current_reading_count,
        "feature_vector_count": current_reading_count // 10
    })


@app.route('/api/train/clear', methods=['POST'])
def clear_session():
    """Clear current training session"""
    global current_session_samples, _prediction_was_running
    current_session_samples = []

    # Restart prediction if it was running before training
    if _prediction_was_running:
        print("[TRAIN] Training cancelled, restarting prediction...")
        _prediction_was_running = False
        auto_start_prediction()

    return jsonify({"success": True})


@app.route('/api/train/submit', methods=['POST'])
def submit_training():
    """Submit all collected samples and train model"""
    global current_session_samples

    data = request.json
    model_name = data.get("model_name", "unnamed_model")

    if len(current_session_samples) == 0:
        return jsonify({"error": "No samples collected"}), 400

    labels = set(s["label"] for s in current_session_samples)

    # Accept label_behaviors mapping from frontend
    label_behaviors = data.get("label_behaviors", {})

    blink_led((1, 1, 0), interval=0.5)  # Blink yellow during training
    success = train_model_with_samples(current_session_samples, model_name, label_behaviors=label_behaviors)
    stop_blinking()

    if success:
        set_color(1, 1, 0)  # Solid yellow
        play_audio("training_complete")
        time.sleep(2)
        set_color(0, 0, 0)

        # Clear session after successful training
        trained_samples = current_session_samples.copy()
        current_session_samples = []

        # Restart prediction (including newly trained model)
        if _prediction_was_running:
            print("[TRAIN] Training complete, restarting prediction with new model...")
            _prediction_was_running = False
            auto_start_prediction()

        return jsonify({
            "success": True,
            "model_name": model_name,
            "samples_trained": len(trained_samples),
            "labels": list(labels)
        })
    else:
        set_color(1, 0, 0)  # Red for error
        time.sleep(2)
        set_color(0, 0, 0)

        # Restart prediction even on failure
        if _prediction_was_running:
            print("[TRAIN] Training failed, restarting prediction...")
            _prediction_was_running = False
            auto_start_prediction()

        return jsonify({"error": "Training failed"}), 500


@app.route('/api/models', methods=['GET'])
def list_models():
    """List all available models"""
    models = []

    if not os.path.exists(MODEL_DIR):
        return jsonify({"models": []})

    for item in os.listdir(MODEL_DIR):
        model_path = os.path.join(MODEL_DIR, item)
        if os.path.isdir(model_path):
            metadata_path = os.path.join(model_path, "metadata.json")
            if os.path.exists(metadata_path):
                with open(metadata_path, 'r') as f:
                    metadata = json.load(f)
                models.append(metadata)
            else:
                # Legacy model without metadata
                models.append({
                    "name": item,
                    "created": "Unknown",
                    "labels": ["AIR", "COFFEE"],
                    "num_samples": "Unknown"
                })

    # Sort by creation date (newest first)
    models.sort(key=lambda x: x.get("created", ""), reverse=True)

    return jsonify({"models": models})


@app.route('/api/models/<model_name>', methods=['DELETE'])
def delete_model(model_name):
    """Delete a model"""
    import shutil

    model_path = os.path.join(MODEL_DIR, model_name)
    if os.path.exists(model_path) and os.path.isdir(model_path):
        shutil.rmtree(model_path)
        return jsonify({"success": True})
    else:
        return jsonify({"error": "Model not found"}), 404


@app.route('/api/predict/start', methods=['POST'])
def start_prediction():
    """Start prediction mode with selected model"""
    global prediction_active, prediction_thread, prediction_results

    if prediction_active:
        return jsonify({"error": "Prediction already active"}), 400

    data = request.json
    model_name = data.get("model_name")

    if not model_name:
        return jsonify({"error": "Model name required"}), 400

    model_path = os.path.join(MODEL_DIR, model_name)
    if not os.path.exists(model_path):
        return jsonify({"error": "Model not found"}), 404

    stop_blinking()
    set_color(0, 1, 0)  # Green — actively detecting
    prediction_active = True
    prediction_results = {"label": None, "confidence": 0, "timestamp": 0}

    prediction_thread = threading.Thread(target=prediction_loop, args=(model_name,), daemon=True)
    prediction_thread.start()

    return jsonify({"success": True, "model_name": model_name})


@app.route('/api/predict/stop', methods=['POST'])
def stop_prediction():
    """Stop prediction mode"""
    global prediction_active
    prediction_active = False
    set_color(0, 0, 0)
    return jsonify({"success": True})


@app.route('/api/predict/status', methods=['GET'])
def get_prediction_status():
    """Get current prediction results"""
    return jsonify({
        "active": prediction_active,
        "prediction": prediction_results
    })


@app.route('/api/led', methods=['POST'])
def control_led():
    """Control LED color"""
    data = request.json
    r = data.get("r", 0)
    g = data.get("g", 0)
    b = data.get("b", 0)
    set_color(r, g, b)
    return jsonify({"success": True})


@app.route('/api/led', methods=['GET'])
def get_led_status():
    """Get current LED color"""
    return jsonify({
        "color": current_led_color,
        "gpio_ready": gpio_handle is not None or not HAS_GPIO
    })


@app.route('/api/led/preset', methods=['POST'])
def set_led_preset():
    """Set LED to a preset color"""
    data = request.json
    preset = data.get("preset", "off")

    presets = {
        "off": (0, 0, 0),
        "red": (1, 0, 0),
        "green": (0, 1, 0),
        "blue": (0, 0, 1),
        "yellow": (1, 1, 0),
        "cyan": (0, 1, 1),
        "magenta": (1, 0, 1),
        "white": (1, 1, 1)
    }

    if preset in presets:
        r, g, b = presets[preset]
        set_color(r, g, b)
        return jsonify({"success": True, "color": {"r": r, "g": g, "b": b}})
    else:
        return jsonify({"error": f"Unknown preset: {preset}"}), 400


@app.route('/api/led/blink', methods=['POST'])
def start_led_blink():
    """Start blinking LED with specified color"""
    data = request.json
    r = data.get("r", 0)
    g = data.get("g", 0)
    b = data.get("b", 0)
    interval = data.get("interval", 0.5)

    stop_blinking()
    blink_led((r, g, b), interval)
    return jsonify({"success": True})


@app.route('/api/led/blink/stop', methods=['POST'])
def stop_led_blink():
    """Stop LED blinking"""
    stop_blinking()
    set_color(0, 0, 0)
    return jsonify({"success": True})


@app.route('/api/servo', methods=['POST'])
def control_servo():
    """Control servo position"""
    data = request.json
    percent = data.get("percent", 5.0)
    set_servo(percent)
    return jsonify({"success": True})


# --- Settings API Routes ---

@app.route('/api/settings', methods=['GET'])
def get_settings():
    """Get all settings"""
    settings = load_settings()
    # Mask passwords for security
    if settings.get("email_config", {}).get("sender_password"):
        settings["email_config"]["sender_password"] = "********"
    if settings.get("twilio_config", {}).get("auth_token"):
        settings["twilio_config"]["auth_token"] = "********"
    return jsonify(settings)


@app.route('/api/settings', methods=['POST'])
def update_settings():
    """Update settings"""
    data = request.json

    # Load current settings
    current_settings = load_settings()

    # Update with new data
    if "contacts" in data:
        current_settings["contacts"] = data["contacts"]

    if "email_config" in data:
        for key in data["email_config"]:
            # Don't overwrite password if masked
            if key == "sender_password" and data["email_config"][key] == "********":
                continue
            current_settings["email_config"][key] = data["email_config"][key]

    if "twilio_config" in data:
        for key in data["twilio_config"]:
            # Don't overwrite auth token if masked
            if key == "auth_token" and data["twilio_config"][key] == "********":
                continue
            current_settings["twilio_config"][key] = data["twilio_config"][key]

    if "notification_triggers" in data:
        current_settings["notification_triggers"] = data["notification_triggers"]

    if save_settings(current_settings):
        return jsonify({"success": True})
    else:
        return jsonify({"error": "Failed to save settings"}), 500


@app.route('/api/settings/contacts', methods=['GET'])
def get_contacts():
    """Get all contacts"""
    settings = load_settings()
    return jsonify({"contacts": settings.get("contacts", [])})


@app.route('/api/settings/contacts', methods=['POST'])
def add_contact():
    """Add a new contact"""
    data = request.json
    name = data.get("name", "")
    phone = data.get("phone", "")
    email = data.get("email", "")

    if not phone and not email:
        return jsonify({"error": "Phone number or email is required"}), 400

    import re

    # Validate phone if provided
    if phone and not re.match(r"^\+[1-9]\d{1,14}$", phone):
        return jsonify({"error": "Invalid phone number format. Use E.164 format (e.g., +1234567890)"}), 400

    # Validate email if provided
    if email and not re.match(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$", email):
        return jsonify({"error": "Invalid email format"}), 400

    settings = load_settings()
    contacts = settings.get("contacts", [])

    # Check for duplicate phone or email
    for contact in contacts:
        if phone and contact.get("phone") == phone:
            return jsonify({"error": "Contact with this phone number already exists"}), 400
        if email and contact.get("email") == email:
            return jsonify({"error": "Contact with this email already exists"}), 400

    new_contact = {
        "name": name,
        "added": datetime.now().isoformat()
    }
    if phone:
        new_contact["phone"] = phone
    if email:
        new_contact["email"] = email

    contacts.append(new_contact)

    settings["contacts"] = contacts
    if save_settings(settings):
        return jsonify({"success": True, "contact": contacts[-1]})
    else:
        return jsonify({"error": "Failed to save contact"}), 500


@app.route('/api/settings/contacts/<path:identifier>', methods=['DELETE'])
def delete_contact(identifier):
    """Delete a contact by phone number or email"""
    settings = load_settings()
    contacts = settings.get("contacts", [])

    # Find and remove contact by phone or email
    new_contacts = [c for c in contacts if c.get("phone") != identifier and c.get("email") != identifier]

    if len(new_contacts) == len(contacts):
        return jsonify({"error": "Contact not found"}), 404

    settings["contacts"] = new_contacts
    if save_settings(settings):
        return jsonify({"success": True})
    else:
        return jsonify({"error": "Failed to save changes"}), 500


@app.route('/api/settings/test-notification', methods=['POST'])
def test_notification():
    """Send a test notification via SMS and/or email"""
    server_url = get_persistent_server_url()
    message = f"This is a test message from your BME688 Sniffer. Your web interface is at: {server_url}"

    sms_success = send_notification_sms(message)
    email_success = send_notification_email("BME688 Sniffer Test", message)

    if sms_success or email_success:
        results = []
        if sms_success:
            results.append("SMS")
        if email_success:
            results.append("Email")
        return jsonify({"success": True, "message": f"Test notification sent via: {', '.join(results)}"})
    else:
        return jsonify({"error": "Failed to send test notification. Check your email/Twilio configuration."}), 500


@app.route('/api/server-url', methods=['GET'])
def get_server_url():
    """Get the current server URL"""
    return jsonify({"url": get_persistent_server_url()})


# --- Auto-Predict API Routes ---

@app.route('/api/settings/auto-predict', methods=['GET'])
def get_auto_predict_settings():
    """Get auto-predict on boot settings"""
    settings = load_settings()
    return jsonify(settings.get("auto_predict", {"enabled": False}))


@app.route('/api/settings/auto-predict', methods=['POST'])
def update_auto_predict_settings():
    """Update auto-predict on boot settings"""
    data = request.json
    current_settings = load_settings()
    current_settings["auto_predict"] = {
        "enabled": data.get("enabled", False)
    }
    if save_settings(current_settings):
        return jsonify({"success": True})
    else:
        return jsonify({"error": "Failed to save settings"}), 500


def load_all_models():
    """Load all trained models from MODEL_DIR. Returns list of (model, labels_map, scaler, metadata) tuples."""
    loaded = []
    if not os.path.exists(MODEL_DIR):
        return loaded

    for item in os.listdir(MODEL_DIR):
        model_path = os.path.join(MODEL_DIR, item)
        if os.path.isdir(model_path) and os.path.exists(os.path.join(model_path, "bme688_model.pkl")):
            model, labels_map, scaler, metadata = load_model(item)
            if model is not None:
                print(f"[AUTO-PREDICT] Loaded model '{item}' (type: {metadata.get('model_type', 'random_forest')})")
                loaded.append((model, labels_map, scaler, metadata))
            else:
                print(f"[AUTO-PREDICT] Failed to load model '{item}'")

    return loaded


def prediction_loop_all_models():
    """Run predictions against ALL trained models in a background thread."""
    global prediction_active, prediction_results, sensor

    all_models = load_all_models()
    if not all_models:
        print("[AUTO-PREDICT] No models found, stopping")
        prediction_active = False
        return

    print(f"[AUTO-PREDICT] Running with {len(all_models)} models")

    resistance_buffer = []
    previous_predictions = {}  # model_name -> last predicted label

    while prediction_active:
        if HAS_SENSOR and sensor is not None:
            if sensor.get_sensor_data() and sensor.data.heat_stable:
                resistance_buffer.append(sensor.data.gas_resistance)
                if len(resistance_buffer) > 10:
                    resistance_buffer = resistance_buffer[-10:]

                if len(resistance_buffer) >= 10:
                    feature_vector = resistance_buffer[-10:] + [
                        sensor.data.temperature,
                        sensor.data.pressure,
                        sensor.data.humidity
                    ]
                    _run_all_model_predictions(all_models, feature_vector, previous_predictions)
        else:
            # Simulation mode
            if len(resistance_buffer) < 10:
                resistance_buffer.append(100000 + np.random.randn() * 10000)
            else:
                resistance_buffer = resistance_buffer[-9:] + [100000 + np.random.randn() * 10000]

            if len(resistance_buffer) >= 10:
                feature_vector = resistance_buffer[-10:] + [25.0, 1013.0, 50.0]
                _run_all_model_predictions(all_models, feature_vector, previous_predictions)

        time.sleep(1)

    set_color(0, 0, 0)


def _run_all_model_predictions(all_models, feature_vector, previous_predictions):
    """Run prediction on all models and execute behavior when a detection changes."""
    global prediction_results

    for model, labels_map, scaler, metadata in all_models:
        model_name = metadata.get("name", "unknown")
        predicted_label, confidence = _predict_with_model(model, scaler, labels_map, metadata, feature_vector)

        # Update prediction_results with most recent non-UNKNOWN detection
        if predicted_label.upper() != "UNKNOWN":
            prediction_results = {
                "label": predicted_label,
                "confidence": confidence,
                "model": model_name,
                "timestamp": time.time()
            }

        prev = previous_predictions.get(model_name)
        if predicted_label != prev:
            previous_predictions[model_name] = predicted_label
            has_label_behaviors = bool(metadata.get("label_behaviors"))
            if has_label_behaviors:
                _execute_label_behavior(predicted_label, metadata)
            else:
                # Legacy fallback for old models
                if predicted_label.upper() == "AIR":
                    set_color(0, 1, 0)
                    set_servo(5.0)
                    play_audio("fresh_sigh")
                elif predicted_label.upper() != "UNKNOWN":
                    set_color(1, 0, 0)
                    set_servo(7.5)
                    play_audio("sneeze")


def auto_start_prediction():
    """Auto-start prediction with ALL models. Always runs if models exist."""
    global prediction_active, prediction_thread, prediction_results

    if prediction_active:
        print("[AUTO-PREDICT] Prediction already active, skipping")
        return

    # Check that at least one model exists
    if not os.path.exists(MODEL_DIR) or not any(
        os.path.isdir(os.path.join(MODEL_DIR, d)) for d in os.listdir(MODEL_DIR)
    ):
        print("[AUTO-PREDICT] No trained models found")
        return

    print("[AUTO-PREDICT] Starting multi-model prediction with all trained models")
    stop_blinking()
    set_color(0, 1, 0)  # Green — actively detecting
    prediction_active = True
    prediction_results = {"label": None, "confidence": 0, "timestamp": 0}
    prediction_thread = threading.Thread(target=prediction_loop_all_models, daemon=True)
    prediction_thread.start()
    print("[AUTO-PREDICT] Multi-model prediction started successfully — LED green")


# --- Behaviors API Routes ---

@app.route('/api/behaviors', methods=['GET'])
def get_behaviors():
    """Get all behaviors and active behavior"""
    behaviors = load_behaviors()
    return jsonify({
        "behaviors": behaviors,
        "active_behavior": active_behavior_id
    })


@app.route('/api/behaviors', methods=['POST'])
def create_behavior():
    """Create a new behavior"""
    data = request.json
    name = data.get("name", "").strip()

    if not name:
        return jsonify({"error": "Behavior name is required"}), 400

    behaviors = load_behaviors()

    # Check for duplicate name
    if any(b["name"].lower() == name.lower() for b in behaviors):
        return jsonify({"error": "A behavior with this name already exists"}), 400

    # Generate unique ID
    import uuid
    behavior_id = str(uuid.uuid4())[:8]

    new_behavior = {
        "id": behavior_id,
        "name": name,
        "audio": data.get("audio", ""),
        "led": data.get("led", {"r": 0, "g": 0, "b": 0}),
        "servo": data.get("servo", 0),
        "created": datetime.now().isoformat()
    }

    behaviors.append(new_behavior)

    if save_behaviors(behaviors):
        return jsonify({"success": True, "behavior": new_behavior})
    else:
        return jsonify({"error": "Failed to save behavior"}), 500


@app.route('/api/behaviors/<behavior_id>', methods=['DELETE'])
def delete_behavior(behavior_id):
    """Delete a behavior"""
    global active_behavior_id

    if behavior_id == "base":
        return jsonify({"error": "Cannot delete the base behavior"}), 400

    behaviors = load_behaviors()
    original_length = len(behaviors)
    behaviors = [b for b in behaviors if b["id"] != behavior_id]

    if len(behaviors) == original_length:
        return jsonify({"error": "Behavior not found"}), 404

    # If deleted behavior was active, switch to base
    if active_behavior_id == behavior_id:
        active_behavior_id = "base"
        base_behavior = next((b for b in behaviors if b["id"] == "base"), None)
        if base_behavior:
            execute_behavior(base_behavior)

    if save_behaviors(behaviors):
        return jsonify({"success": True})
    else:
        return jsonify({"error": "Failed to save changes"}), 500


@app.route('/api/behaviors/run', methods=['POST'])
def run_behavior():
    """Execute a behavior"""
    print("[API] run_behavior endpoint called")
    data = request.json
    print(f"[API] Request data: {data}")
    behavior_id = data.get("id")

    if not behavior_id:
        return jsonify({"error": "Behavior ID is required"}), 400

    behaviors = load_behaviors()
    behavior = next((b for b in behaviors if b["id"] == behavior_id), None)
    print(f"[API] Found behavior: {behavior}")

    if not behavior:
        return jsonify({"error": "Behavior not found"}), 404

    execute_behavior(behavior)
    return jsonify({"success": True, "behavior": behavior})


@app.route('/api/behaviors/run-audio', methods=['POST'])
def run_audio():
    """Play an audio file directly"""
    data = request.json
    audio_file = data.get("file", "")
    if not audio_file:
        return jsonify({"error": "Audio file is required"}), 400

    audio_path = os.path.join(AUDIO_DIR, audio_file)
    if not os.path.exists(audio_path):
        return jsonify({"error": "Audio file not found"}), 404

    play_audio(audio_path)
    return jsonify({"success": True, "file": audio_file})


@app.route('/api/audio', methods=['GET'])
def list_audio_files():
    """List available audio files"""
    files = []
    if os.path.exists(AUDIO_DIR):
        for filename in os.listdir(AUDIO_DIR):
            if filename.lower().endswith(('.mp3', '.wav', '.ogg', '.m4a')):
                files.append(filename)
    files.sort()
    return jsonify({"files": files})


if __name__ == '__main__':
    print("="*50)
    print("BME688 Sniffer Web API")
    print("="*50)

    # Register cleanup on exit
    import atexit
    import signal

    def shutdown_handler(signum=None, frame=None):
        print("\n[SERVER] Shutting down...")
        cleanup_gpio()
        sys.exit(0)

    atexit.register(cleanup_gpio)
    signal.signal(signal.SIGTERM, shutdown_handler)
    signal.signal(signal.SIGINT, shutdown_handler)

    init_gpio()
    init_sensor_device()

    # Start Flask server
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)
