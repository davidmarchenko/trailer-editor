#!/bin/bash
# Simple runner script - handles venv and .env automatically

set -e
cd "$(dirname "$0")"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[0;33m'
NC='\033[0m'

# Check for .env
if [ ! -f .env ]; then
    echo -e "${RED}No .env file found.${NC}"
    echo "Creating from template..."
    cp .env.example .env
    echo -e "${GREEN}Created .env${NC} - please edit it with your API keys:"
    echo "  nano .env"
    exit 1
fi

# Find best Python version (prefer 3.12 for Essentia compatibility)
find_python() {
    # Check for Python 3.12 first (best Essentia support)
    if command -v python3.12 &> /dev/null; then
        echo "python3.12"
        return
    fi

    # Then 3.11
    if command -v python3.11 &> /dev/null; then
        echo "python3.11"
        return
    fi

    # Then 3.13 (newer, may have issues)
    if command -v python3.13 &> /dev/null; then
        echo "python3.13"
        return
    fi

    # Fallback to default python3
    echo "python3"
}

PYTHON=$(find_python)

# Create venv if needed
if [ ! -d .venv ]; then
    echo -e "Creating virtual environment with ${GREEN}$PYTHON${NC}..."
    $PYTHON -m venv .venv
    source .venv/bin/activate

    echo "Installing dependencies..."
    pip install -q -r requirements.txt

    # Try to install Essentia (better music analysis)
    echo "Attempting to install Essentia..."
    if pip install essentia 2>/dev/null; then
        echo -e "${GREEN}Essentia installed!${NC} (better beat/downbeat detection)"
    else
        echo -e "${YELLOW}Essentia not available${NC} - using Librosa (works fine)"
    fi

    touch .venv/.requirements_installed
    echo -e "${GREEN}Setup complete!${NC}"
else
    source .venv/bin/activate

    # Check if requirements.txt is newer than last install
    if [ requirements.txt -nt .venv/.requirements_installed ] 2>/dev/null; then
        echo "Requirements updated, installing new dependencies..."
        pip install -q -r requirements.txt
        touch .venv/.requirements_installed
        echo -e "${GREEN}Dependencies updated!${NC}"
    fi
fi

# Load .env
export $(grep -v '^#' .env | xargs)

# Run
python -m video_editor "$@"
