#!/usr/bin/env python3
"""
BME688 Sniffer - Unified Gas Detection System
Combines data collection, training, and real-time prediction
"""

import os
import sys
import json
import pickle
import time
import threading
from datetime import datetime

import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.ensemble import RandomForestClassifier

try:
    import bme680
except ImportError:
    print("Error: bme680 library not found. Install with: pip install bme680")
    sys.exit(1)

try:
    import lgpio
except ImportError:
    print("Error: lgpio library not found. Install with: pip install lgpio")
    sys.exit(1)

try:
    import pygame
except ImportError:
    print("Error: pygame library not found. Install with: pip install pygame")
    sys.exit(1)

# --- Configuration ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.join(BASE_DIR, "model")
DATA_DIR = os.path.join(BASE_DIR, "data")
AUDIO_DIR = os.path.join(BASE_DIR, "audio")
CONFIG_DIR = os.path.join(BASE_DIR, "config")

# GPIO Pin Configuration
SERVO_PIN = 18
RED_LED = 17
GREEN_LED = 27
BLUE_LED = 22
BUTTON_PIN = 26

# Audio file paths (placeholders - add your audio files here)
AUDIO_FILES = {
    "training_instruction_1": os.path.join(AUDIO_DIR, "training-instruction-1.mp3"),
    "training_instruction_2": os.path.join(AUDIO_DIR, "training-instruction-2.mp3"),
    "training_complete": os.path.join(AUDIO_DIR, "training-complete.mp3"),
    "sneeze": os.path.join(AUDIO_DIR, "sneeze.mp3"),
    "fresh_sigh": os.path.join(AUDIO_DIR, "fresh-sigh.mp3"),
}

# Global state
gpio_handle = None
button_held = False
button_hold_start = None
BUTTON_HOLD_THRESHOLD = 1.0  # seconds to count as "hold"
stop_blink = False
blink_thread = None


# --- GPIO Functions ---
def init_gpio():
    """Initialize GPIO pins for LEDs, button, and servo"""
    global gpio_handle
    try:
        pygame.mixer.init()
        gpio_handle = lgpio.gpiochip_open(0)

        lgpio.gpio_claim_output(gpio_handle, SERVO_PIN, 1)
        # Initial value 1 = off for common anode RGB LED
        lgpio.gpio_claim_output(gpio_handle, RED_LED, 1)
        lgpio.gpio_claim_output(gpio_handle, GREEN_LED, 1)
        lgpio.gpio_claim_output(gpio_handle, BLUE_LED, 1)
        lgpio.gpio_claim_input(gpio_handle, BUTTON_PIN, lgpio.SET_PULL_UP)

        set_color(0, 0, 0)  # All off
        set_servo(5.0)
        print("[GPIO] Initialized successfully")
        return True
    except Exception as e:
        print(f"[GPIO] Error initializing: {e}")
        return False


def cleanup_gpio():
    """Clean up GPIO resources"""
    global gpio_handle, stop_blink
    stop_blink = True
    if blink_thread and blink_thread.is_alive():
        blink_thread.join(timeout=1)

    if gpio_handle is not None:
        set_color(0, 0, 0)
        set_servo(5.0)
        lgpio.gpiochip_close(gpio_handle)
        gpio_handle = None
    print("[GPIO] Cleanup complete")


def set_color(r, g, b):
    """Set RGB LED color (1=on, 0=off for user, inverted for common anode LED)"""
    if gpio_handle is not None:
        # Invert logic for common anode RGB LED (0=ON, 1=OFF at hardware level)
        lgpio.gpio_write(gpio_handle, RED_LED, 1 - r)
        lgpio.gpio_write(gpio_handle, GREEN_LED, 1 - g)
        lgpio.gpio_write(gpio_handle, BLUE_LED, 1 - b)


def set_servo(percent):
    """Set servo position using PWM percentage"""
    if gpio_handle is not None:
        lgpio.tx_pwm(gpio_handle, SERVO_PIN, 50, percent)
        time.sleep(0.5)
        lgpio.tx_pwm(gpio_handle, SERVO_PIN, 50, 0)


def play_audio(audio_key):
    """Play audio file by key"""
    path = AUDIO_FILES.get(audio_key, audio_key)
    if os.path.exists(path):
        print(f"[AUDIO] Playing: {path}")
        pygame.mixer.music.load(path)
        pygame.mixer.music.play()
    else:
        print(f"[AUDIO] File not found: {path}")


def check_button_hold():
    """Check if button is being held. Returns True when button is released after being held."""
    global button_held, button_hold_start

    if gpio_handle is None:
        return False

    state = lgpio.gpio_read(gpio_handle, BUTTON_PIN)

    # Button pressed (active low)
    if state == 0:
        if not button_held:
            button_held = True
            button_hold_start = time.time()
    else:
        # Button released
        if button_held:
            button_held = False
            hold_duration = time.time() - button_hold_start
            if hold_duration >= BUTTON_HOLD_THRESHOLD:
                print(f"[BUTTON] Held for {hold_duration:.2f}s")
                return True
    return False


def blink_led(color, interval=0.5):
    """Blink LED in a separate thread. Color is (r, g, b) tuple."""
    global stop_blink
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

    global blink_thread
    blink_thread = threading.Thread(target=_blink, daemon=True)
    blink_thread.start()


def stop_blinking():
    """Stop LED blinking"""
    global stop_blink
    stop_blink = True
    if blink_thread and blink_thread.is_alive():
        blink_thread.join(timeout=1)


# --- Sensor Functions ---
def init_sensor():
    """Initialize BME688 sensor"""
    try:
        sensor = bme680.BME680(bme680.I2C_ADDR_SECONDARY)
        sensor.set_humidity_oversample(bme680.OS_2X)
        sensor.set_pressure_oversample(bme680.OS_4X)
        sensor.set_temperature_oversample(bme680.OS_8X)
        sensor.set_filter(bme680.FILTER_SIZE_3)
        sensor.set_gas_status(bme680.ENABLE_GAS_MEAS)

        # Load heater config
        config_path = os.path.join(CONFIG_DIR, "default.bmeconfig")
        with open(config_path, 'r') as f:
            config = json.load(f)

        heater_profile = config["configBody"]["heaterProfiles"][0]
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
        return sensor, config
    except Exception as e:
        print(f"[SENSOR] Error initializing: {e}")
        return None, None


def burn_in_sensor(sensor, duration=30):
    """Perform sensor burn-in"""
    print(f"[SENSOR] Performing burn-in for {duration} seconds...")
    start_time = time.time()
    while time.time() - start_time < duration:
        if sensor.get_sensor_data() and sensor.data.heat_stable:
            gas = sensor.data.gas_resistance
            print(f"  Burn-in... {gas:.2f} Ohms", end='\r')
        time.sleep(1)
    print("\n[SENSOR] Burn-in complete")


# --- Data Collection ---
def collect_data(sensor, config):
    """
    Collect data until button is held again.
    Returns data in bmerawdata format.
    """
    print("[COLLECT] Starting data collection...")
    print("[COLLECT] Hold button again to stop collection")

    data_block = []
    sensor_index = 0
    sensor_id = 0  # Simplified - could read from sensor
    start_time = time.time()
    gas_index = 0

    while True:
        # Check for button hold to stop
        if check_button_hold():
            print("\n[COLLECT] Button held - stopping collection")
            break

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
                sensor.data.gas_resistance * 1000,  # Convert to Ohms
                gas_index % 10,  # Heater profile step index (0-9)
                1,  # Scanning enabled
                0,  # Label tag
                0   # Error code
            ]
            data_block.append(row)
            gas_index += 1

            print(f"  Samples: {len(data_block)} | Gas: {sensor.data.gas_resistance:.2f} Ohms", end='\r')

        time.sleep(1)

    print(f"\n[COLLECT] Collected {len(data_block)} samples")
    return data_block


def save_data(data_block, label, config):
    """Save collected data to a .bmerawdata file"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{timestamp}_{label}.bmerawdata"
    filepath = os.path.join(DATA_DIR, filename)

    # Build complete bmerawdata structure
    bmerawdata = {
        "configHeader": config["configHeader"],
        "configBody": config["configBody"],
        "rawDataHeader": {
            **config["rawDataHeader"],
            "dateCreated": str(int(time.time())),
            "dateCreated_ISO": datetime.now().isoformat()
        },
        "rawDataBody": {
            "dataColumns": config["rawDataBody"]["dataColumns"],
            "dataBlock": data_block
        }
    }

    with open(filepath, 'w') as f:
        json.dump(bmerawdata, f, indent=2)

    print(f"[DATA] Saved as {filename}")
    return filepath


# --- Training Pipeline ---
def create_feature_vectors(data_block):
    """Convert data block into feature vectors (10 resistance values + T/P/H averages)"""
    num_steps_per_cycle = 10
    feature_vectors = []

    if not data_block:
        return feature_vectors

    # Group by sensor index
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

        # Columns: 4=temp, 5=pressure, 6=humidity, 7=gas_resistance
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

    for file_path, label in file_paths_and_labels.items():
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
            all_labels.extend([label] * len(feature_vectors))

        except Exception as e:
            print(f"[TRAIN] Error loading {file_path}: {e}")

    return np.array(all_features), np.array(all_labels), heater_config


def train_model(air_file, coffee_file):
    """Train RandomForest model on AIR and COFFEE data"""
    print("[TRAIN] Starting model training...")

    # Create label mapping
    file_paths_and_labels = {
        air_file: 0,      # AIR = 0
        coffee_file: 1    # COFFEE = 1
    }

    X, y, heater_config = load_data_files(file_paths_and_labels)

    if X.shape[0] == 0:
        print("[TRAIN] No data loaded. Training failed.")
        return False

    print(f"[TRAIN] Loaded {X.shape[0]} samples, {X.shape[1]} features")

    # Preprocess
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # Split data
    X_train, X_val, y_train, y_val = train_test_split(
        X_scaled, y, test_size=0.2, random_state=42, stratify=y
    )

    # Train RandomForest
    print("[TRAIN] Training RandomForestClassifier...")
    model = RandomForestClassifier(n_estimators=100, random_state=42, n_jobs=-1)
    model.fit(X_train, y_train)

    train_acc = model.score(X_train, y_train)
    val_acc = model.score(X_val, y_val)
    print(f"[TRAIN] Training Accuracy: {train_acc:.4f}")
    print(f"[TRAIN] Validation Accuracy: {val_acc:.4f}")

    # Save artifacts to "manual" subdirectory to avoid overwriting web-created models
    manual_model_dir = os.path.join(MODEL_DIR, "manual")
    os.makedirs(manual_model_dir, exist_ok=True)

    with open(os.path.join(manual_model_dir, "bme688_model.pkl"), 'wb') as f:
        pickle.dump(model, f)

    labels_map = {0: "AIR", 1: "COFFEE"}
    with open(os.path.join(manual_model_dir, "labels.json"), 'w') as f:
        json.dump(labels_map, f)

    with open(os.path.join(manual_model_dir, "scaler.pkl"), 'wb') as f:
        pickle.dump(scaler, f)

    with open(os.path.join(manual_model_dir, "heater_config.json"), 'w') as f:
        json.dump(heater_config, f)

    # Save metadata for web interface compatibility
    metadata = {
        "name": "manual",
        "created": datetime.now().isoformat(),
        "labels": ["AIR", "COFFEE"],
        "num_samples": int(X.shape[0]),
        "train_accuracy": float(train_acc),
        "val_accuracy": float(val_acc)
    }
    with open(os.path.join(manual_model_dir, "metadata.json"), 'w') as f:
        json.dump(metadata, f, indent=2)

    print("[TRAIN] Model and artifacts saved successfully to 'manual' directory")
    return True


# --- Training Mode ---
def run_training_mode(sensor, config):
    """
    Complete training workflow:
    1. Blue LED + play instruction 1
    2. Button hold -> collect AIR data (blink blue)
    3. Button hold -> save as AIR, play instruction 2
    4. Button hold -> collect COFFEE data (blink blue)
    5. Button hold -> save as COFFEE
    6. Train model (blink yellow)
    7. Play complete, solid yellow
    """
    print("\n" + "="*50)
    print("ENTERING TRAINING MODE")
    print("="*50)

    # Step 1: Solid blue, play instruction 1
    set_color(0, 0, 1)  # Blue
    play_audio("training_instruction_1")
    print("\n[TRAINING] Ready to collect AIR sample")
    print("[TRAINING] Hold button to start collecting AIR data...")

    # Wait for button hold to start AIR collection
    while not check_button_hold():
        time.sleep(0.1)

    # Step 2: Blink blue, collect AIR data
    print("[TRAINING] Collecting AIR data...")
    blink_led((0, 0, 1), interval=0.3)  # Blink blue
    air_data = collect_data(sensor, config)
    stop_blinking()

    # Step 3: Save AIR data, solid blue, play instruction 2
    set_color(0, 0, 1)  # Solid blue
    air_file = save_data(air_data, "AIR", config)
    play_audio("training_instruction_2")
    print("\n[TRAINING] AIR data saved")
    print("[TRAINING] Hold button to start collecting COFFEE data...")

    # Wait for button hold to start COFFEE collection
    while not check_button_hold():
        time.sleep(0.1)

    # Step 4: Blink blue, collect COFFEE data
    print("[TRAINING] Collecting COFFEE data...")
    blink_led((0, 0, 1), interval=0.3)  # Blink blue
    coffee_data = collect_data(sensor, config)
    stop_blinking()

    # Step 5: Save COFFEE data
    coffee_file = save_data(coffee_data, "COFFEE", config)
    print("\n[TRAINING] COFFEE data saved")

    # Step 6: Train model (blink yellow)
    print("[TRAINING] Training model...")
    blink_led((1, 1, 0), interval=0.5)  # Blink yellow (red + green)
    success = train_model(air_file, coffee_file)
    stop_blinking()

    if success:
        # Step 7: Training complete - solid yellow, play audio
        set_color(1, 1, 0)  # Solid yellow
        play_audio("training_complete")
        print("\n[TRAINING] Training complete!")
        time.sleep(3)
    else:
        set_color(1, 0, 0)  # Red for error
        print("\n[TRAINING] Training failed!")
        time.sleep(3)

    set_color(0, 0, 0)  # Turn off LED
    return success


# --- Prediction Mode ---
def run_prediction_mode(sensor):
    """
    Real-time prediction mode.
    Hold button to exit and enter training mode.
    """
    print("\n" + "="*50)
    print("ENTERING PREDICTION MODE")
    print("="*50)
    print("Hold button to enter training mode")

    # Load model artifacts from "manual" subdirectory
    manual_model_dir = os.path.join(MODEL_DIR, "manual")
    try:
        with open(os.path.join(manual_model_dir, "bme688_model.pkl"), 'rb') as f:
            model = pickle.load(f)
        with open(os.path.join(manual_model_dir, "labels.json"), 'r') as f:
            labels_map = json.load(f)
            labels_map = {int(k): v for k, v in labels_map.items()}
        with open(os.path.join(manual_model_dir, "scaler.pkl"), 'rb') as f:
            scaler = pickle.load(f)
    except Exception as e:
        print(f"[PREDICT] Error loading model: {e}")
        return False

    print("[PREDICT] Model loaded successfully")

    # Buffer for resistance readings
    resistance_buffer = []
    previous_prediction = None

    while True:
        # Check for button hold to exit
        if check_button_hold():
            print("\n[PREDICT] Button held - exiting prediction mode")
            return True  # Signal to run training

        if sensor.get_sensor_data() and sensor.data.heat_stable:
            resistance_buffer.append(sensor.data.gas_resistance)

            # Keep only last 10 readings
            if len(resistance_buffer) > 10:
                resistance_buffer = resistance_buffer[-10:]

            if len(resistance_buffer) >= 10:
                # Create feature vector
                feature_resistances = resistance_buffer[-10:]
                feature_vector = feature_resistances + [
                    sensor.data.temperature,
                    sensor.data.pressure,
                    sensor.data.humidity
                ]

                # Predict
                feature_np = np.array([feature_vector], dtype=np.float32)
                scaled_features = scaler.transform(feature_np)
                prediction_proba = model.predict_proba(scaled_features)[0]
                predicted_id = np.argmax(prediction_proba)
                confidence = prediction_proba[predicted_id]
                predicted_label = labels_map.get(predicted_id, "Unknown")

                # Handle mode changes
                if predicted_label != previous_prediction:
                    print(f"\n{'='*50}")
                    print(f"MODE CHANGE: {previous_prediction or 'NONE'} -> {predicted_label}")
                    print(f"{'='*50}")

                    if predicted_label.upper() == "AIR":
                        set_color(0, 1, 0)  # Green
                        set_servo(5.0)
                        play_audio("fresh_sigh")
                    elif predicted_label.upper() == "COFFEE":
                        set_color(1, 0, 0)  # Red
                        set_servo(7.5)
                        play_audio("sneeze")
                    else:
                        set_color(0, 0, 0)
                        set_servo(5.0)

                    previous_prediction = predicted_label

                print(f"Prediction: {predicted_label} ({confidence:.2%})", end='\r')
            else:
                print(f"Collecting... {len(resistance_buffer)}/10", end='\r')

        time.sleep(1)


# --- Main Application ---
def has_trained_model():
    """Check if a trained model exists in the manual directory"""
    manual_model_path = os.path.join(MODEL_DIR, "manual", "bme688_model.pkl")
    return os.path.exists(manual_model_path)


def main():
    """Main entry point"""
    print("="*50)
    print("BME688 SNIFFER - Gas Detection System")
    print("="*50)

    # Initialize GPIO
    if not init_gpio():
        print("Failed to initialize GPIO. Exiting.")
        return

    # Initialize sensor
    sensor, config = init_sensor()
    if sensor is None:
        cleanup_gpio()
        print("Failed to initialize sensor. Exiting.")
        return

    # Burn-in sensor
    burn_in_sensor(sensor)

    try:
        # Check for existing model
        if has_trained_model():
            print("[MAIN] Trained model found - starting prediction mode")
            # Start in prediction mode
            while True:
                should_train = run_prediction_mode(sensor)
                if should_train:
                    run_training_mode(sensor, config)
                else:
                    break
        else:
            print("[MAIN] No trained model found - starting training mode")
            # First time setup - run training first
            if run_training_mode(sensor, config):
                # After training, automatically start prediction
                while True:
                    should_train = run_prediction_mode(sensor)
                    if should_train:
                        run_training_mode(sensor, config)
                    else:
                        break
            else:
                print("[MAIN] Training failed. Please check your setup.")

    except KeyboardInterrupt:
        print("\n\n[MAIN] Interrupted by user")
    finally:
        cleanup_gpio()
        print("[MAIN] Shutdown complete")


if __name__ == "__main__":
    main()
