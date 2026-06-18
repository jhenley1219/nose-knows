#!/bin/bash
# BME688 Sniffer Setup Script
# Run this after creating and activating your venv

set -e

echo "========================================"
echo "BME688 Sniffer - Setup Script"
echo "========================================"

# Check if running in a virtual environment
if [ -z "$VIRTUAL_ENV" ]; then
    echo "Warning: No virtual environment detected."
    echo "It's recommended to create and activate a venv first:"
    echo "  python3 -m venv venv"
    echo "  source venv/bin/activate"
    echo ""
    read -p "Continue anyway? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Install system dependencies for pygame (SDL)
echo "[1/5] Installing system dependencies for audio..."
sudo apt-get update
sudo apt-get install -y libsdl2-mixer-2.0-0 libsdl2-2.0-0 libsdl2-image-2.0-0

# Install dependencies
echo "[2/5] Installing Python dependencies..."
pip install -r requirements.txt

# Enable I2C if not already enabled
echo "[3/5] Checking I2C configuration..."
if ! grep -q "^dtparam=i2c_arm=on" /boot/firmware/config.txt 2>/dev/null; then
    echo "I2C may not be enabled. Please run 'sudo raspi-config' and enable I2C under Interface Options."
fi

# Create placeholder audio files info
echo "[4/5] Setting up audio placeholders..."
AUDIO_DIR="audio"
cat > "$AUDIO_DIR/README.txt" << 'EOF'
Audio Files Required:
- training-instruction-1.mp3  (Instructions for collecting AIR sample)
- training-instruction-2.mp3  (Instructions for collecting COFFEE sample)
- training-complete.mp3       (Training complete notification)
- sneeze.mp3                  (Played when COFFEE detected)
- fresh-sigh.mp3              (Played when AIR detected)

Place your audio files in this directory.
EOF

# Make main.py executable
echo "[5/5] Making main.py executable..."
chmod +x main.py

echo ""
echo "========================================"
echo "Setup Complete!"
echo "========================================"
echo ""
echo "Next steps:"
echo "1. Add your audio files to the 'audio/' directory"
echo "2. Ensure BME688 sensor is connected via I2C"
echo "3. Connect GPIO components:"
echo "   - Servo: GPIO 18"
echo "   - Red LED: GPIO 17"
echo "   - Green LED: GPIO 27"
echo "   - Blue LED: GPIO 22"
echo "   - Button: GPIO 26 (with pull-up)"
echo ""
echo "To run the sniffer:"
echo "  python main.py"
echo ""
echo "First run will automatically start training mode."
echo "Subsequent runs will start prediction mode."
echo "Hold button during prediction to re-train."
