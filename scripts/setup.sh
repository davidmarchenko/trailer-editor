#!/bin/bash
# Video Editor Agent - Setup Script
# Creates virtual environment and installs all dependencies

set -e  # Exit on error

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
VENV_DIR="$PROJECT_DIR/.venv"

echo "=================================="
echo "Video Editor Agent - Setup"
echo "=================================="

# Check for Python 3.11+
PYTHON_CMD=""
for cmd in python3.14 python3.13 python3.12 python3.11 python3; do
    if command -v $cmd &> /dev/null; then
        version=$($cmd -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
        major=$(echo $version | cut -d. -f1)
        minor=$(echo $version | cut -d. -f2)
        if [ "$major" -ge 3 ] && [ "$minor" -ge 11 ]; then
            PYTHON_CMD=$cmd
            break
        fi
    fi
done

if [ -z "$PYTHON_CMD" ]; then
    echo "Error: Python 3.11+ is required"
    echo "Install with: brew install python@3.12"
    exit 1
fi

echo "Using Python: $PYTHON_CMD ($($PYTHON_CMD --version))"

# Create virtual environment if it doesn't exist
if [ ! -d "$VENV_DIR" ]; then
    echo ""
    echo "Creating virtual environment..."
    $PYTHON_CMD -m venv "$VENV_DIR"
fi

# Activate virtual environment
echo "Activating virtual environment..."
source "$VENV_DIR/bin/activate"

# Upgrade pip
echo ""
echo "Upgrading pip..."
pip install --upgrade pip --quiet

# Install the package with all dependencies
echo ""
echo "Installing video-editor-agent with dependencies..."
pip install -e "$PROJECT_DIR[librosa,dev]" --quiet

# Check for FFmpeg
echo ""
echo "Checking system dependencies..."
if command -v ffmpeg &> /dev/null; then
    echo "✓ FFmpeg found: $(ffmpeg -version 2>&1 | head -1)"
else
    echo "✗ FFmpeg not found"
    echo "  Install with: brew install ffmpeg (macOS)"
    echo "               apt-get install ffmpeg (Ubuntu)"
fi

# Check for .env file
echo ""
if [ -f "$PROJECT_DIR/.env" ]; then
    echo "✓ .env file found"
    if grep -q "ELEVENLABS_API_KEY=sk_" "$PROJECT_DIR/.env"; then
        echo "✓ ElevenLabs API key configured"
    else
        echo "✗ ElevenLabs API key not set in .env"
        echo "  Get your key from: https://elevenlabs.io"
    fi
else
    echo "✗ .env file not found"
    echo "  Run: cp .env.example .env"
    echo "  Then add your ElevenLabs API key"
fi

echo ""
echo "=================================="
echo "Setup complete!"
echo "=================================="
echo ""
echo "To activate the environment:"
echo "  source .venv/bin/activate"
echo ""
echo "To run the prototype trailer:"
echo "  ./scripts/run_prototype.sh --idea \"Your movie idea\""
echo ""
