# NoseKnows Instruction Manual

A complete guide to using the NoseKnows gas detection system.

---

## Getting Started

When you power on the NoseKnows device, it will automatically:

1. Initialize the BME688 gas sensor and LED hardware
2. Start detecting with all trained models (if any exist)
3. Show a green LED when detection is active

Open the dashboard by visiting the URL shown on the device or navigating to `http://noseknows.local:5000` from a browser on the same network.

---

## Home Screen

The home screen shows:

- **System status** — Whether the sensor and GPIO/LED hardware are initialized
- **Live Detection** — A real-time readout of what the nose is currently detecting, including the label, confidence percentage, and which model made the detection. If a behavior is assigned, it is shown here too.
- **Navigation cards** — Tap any card to go to that section

### Stopping Detection

While the nose is actively detecting, you can stop it two ways:

1. **Stop button** — Tap the red "Stop" button on the Live Detection panel
2. **Navigate away** — Tap any card and a popup will ask if you want to stop detection and continue. Tap "Stop & Continue" to stop and navigate, or "Cancel" to keep detecting.

Detection will automatically restart after training completes or is cancelled.

---

## Train

Train a new model to recognize different gases or odors.

1. Tap **Train** on the home screen
2. Enter a label name (e.g., "Coffee", "Air", "Banana")
3. Tap **Collect** to start gathering sensor data for that label
4. Hold the item near the sensor while collecting (the LED blinks blue)
5. Repeat for each label you want the model to learn
6. Optionally assign a **behavior** to each label (what the nose does when it detects that label)
7. Give your model a name and tap **Train Model**

The LED blinks yellow while training. When complete, the LED turns solid yellow briefly and plays a confirmation sound. Detection automatically resumes with the new model included.

---

## Models

View and manage all trained models.

- See each model's name, labels, creation date, and accuracy
- **Delete** a model you no longer need

---

## Behaviors

Create and manage behaviors — coordinated actions the nose performs when it detects something.

Each behavior can include:

- **LED color** — Set a specific RGB color
- **Servo position** — Move the servo to a position
- **Audio** — Play a sound file

Behaviors are assigned to labels during training. When the nose detects a label, it runs the assigned behavior.

---

## Manual Controls

Directly test the hardware components:

- **LED** — Set any color, use presets, or start blinking patterns
- **Servo** — Move the servo motor to any position
- **Audio** — Play any available sound file

---

## Settings

Settings are password-protected.

**Password: `gettingNosy`**

Once unlocked (stays unlocked for the browser session), Settings has two tabs:

### General

- **Volume** — Adjust the speaker volume (0–100%)
- **Auto-Predict on Boot** — Toggle whether detection starts automatically when the device powers on. Detection is always-on by default.
- **Server URL** — Shows the current URL to access the dashboard

### Dev Features

- **Claude AI Terminal** — Opens an interactive Claude Code terminal for directly modifying the project's source code. This is intended for developers only.

---

## LED Status Guide

| LED Color | Meaning |
|-----------|---------|
| Solid green | Actively detecting |
| Blinking blue | Collecting a training sample |
| Blinking yellow | Training a model |
| Solid yellow | Training just completed |
| Solid blue | System ready, no models / waiting for auto-predict |
| Blinking blue (slow) | AP mode — no WiFi configured |
| Red | Detection triggered (depends on behavior config) |
| Off | Idle / prediction stopped |

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| "Not Initialized" on home screen | Tap "Initialize System" button |
| No Live Detection showing | Check that at least one trained model exists |
| Sensor reads seem wrong | Allow 15–30 seconds after boot for sensor burn-in |
| Can't access dashboard | Make sure your phone/computer is on the same WiFi network as the device |
| Audio not playing | Check volume in Settings and make sure audio files exist in the `audio/` folder |
