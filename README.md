# BME688 Sniffer - Gas Detection System

A unified system for training and running real-time gas detection on Raspberry Pi 5 with BME688 sensor.

## Features

- **Automatic training mode** on first run (no model present)
- **Real-time prediction** with LED and servo feedback
- **Button-controlled** data collection and mode switching
- **Audio feedback** for user guidance

## Hardware Requirements

- Raspberry Pi 5
- BME688 gas sensor (I2C address 0x77)
- RGB LED (common cathode)
- Servo motor
- Push button
- Jumper wires

## GPIO Connections

| Component | GPIO Pin |
|-----------|----------|
| Servo PWM | 18 |
| Red LED   | 17 |
| Green LED | 27 |
| Blue LED  | 22 |
| Button    | 26 (with pull-up) |

## Installation

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Run setup
./setup.sh
```

## Usage

### First Run (Training Mode)

1. Run `python main.py`
2. System detects no model and enters training mode
3. **Blue LED (solid)** + plays "training-instruction-1"
4. **Hold button** to start collecting AIR samples
5. **Blue LED (blinking)** while collecting data
6. **Hold button** to stop collection and save as AIR
7. **Blue LED (solid)** + plays "training-instruction-2"
8. **Hold button** to start collecting COFFEE samples
9. **Blue LED (blinking)** while collecting data
10. **Hold button** to stop collection and save as COFFEE
11. **Yellow LED (blinking)** while training model
12. **Yellow LED (solid)** + plays "training-complete"
13. Automatically starts prediction mode

### Prediction Mode

- **Green LED** = AIR detected (servo neutral, plays "fresh-sigh")
- **Red LED** = COFFEE detected (servo moves, plays "sneeze")
- **Hold button** to exit prediction and enter training mode

## Directory Structure

```
bme688-sniffer/
├── main.py              # Main application
├── requirements.txt     # Python dependencies
├── setup.sh            # Setup script
├── config/             # Sensor configuration
│   └── default.bmeconfig
├── data/               # Collected training data
├── model/              # Trained model artifacts
└── audio/              # Audio feedback files
```

## Audio Files

Place these MP3 files in the `audio/` directory:
- `training-instruction-1.mp3`
- `training-instruction-2.mp3`
- `training-complete.mp3`
- `sneeze.mp3`
- `fresh-sigh.mp3`

## Re-Training

Hold the button during prediction mode to enter training mode. New training will overwrite the existing model.
