#!/bin/bash
# Video Editor Agent - Run Prototype Trailer Generator
# Automatically sets up environment if needed

set -e  # Exit on error

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
VENV_DIR="$PROJECT_DIR/.venv"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if setup is needed
if [ ! -d "$VENV_DIR" ]; then
    echo -e "${YELLOW}Virtual environment not found. Running setup...${NC}"
    "$SCRIPT_DIR/setup.sh"
fi

# Activate virtual environment
source "$VENV_DIR/bin/activate"

# Load environment variables from .env
if [ -f "$PROJECT_DIR/.env" ]; then
    # Export variables, handling spaces and comments
    set -a
    while IFS='=' read -r key value; do
        # Skip comments and empty lines
        [[ $key =~ ^#.*$ ]] && continue
        [[ -z $key ]] && continue
        # Remove leading/trailing whitespace and quotes
        key=$(echo "$key" | xargs)
        value=$(echo "$value" | xargs)
        # Only export if key doesn't contain spaces (valid var name)
        if [[ $key =~ ^[a-zA-Z_][a-zA-Z0-9_]*$ ]] && [[ -n $value ]]; then
            export "$key=$value"
        fi
    done < "$PROJECT_DIR/.env"
    set +a
else
    echo -e "${RED}Error: .env file not found${NC}"
    echo "Run: cp .env.example .env"
    echo "Then add your ElevenLabs API key"
    exit 1
fi

# Check for API key
if [ -z "$ELEVENLABS_API_KEY" ] || [ "$ELEVENLABS_API_KEY" = "..." ]; then
    echo -e "${RED}Error: ELEVENLABS_API_KEY not set in .env${NC}"
    echo "Get your API key from: https://elevenlabs.io"
    exit 1
fi

# Check for FFmpeg
if ! command -v ffmpeg &> /dev/null; then
    echo -e "${RED}Error: FFmpeg not found${NC}"
    echo "Install with: brew install ffmpeg (macOS)"
    exit 1
fi

# Run the prototype
echo -e "${GREEN}Running prototype trailer generator...${NC}"
echo ""
python "$PROJECT_DIR/examples/prototype_trailer.py" "$@"
