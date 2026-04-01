# Installation

This guide covers everything needed to get the Trailer Editor Agent running on your system.

## Prerequisites

### Python 3.11+

The agent requires Python 3.11 or newer. Python 3.12 is recommended for best compatibility with the Essentia music analysis library.

Check your Python version:

```bash
python3 --version
```

**Install Python:**

- **macOS**: `brew install python@3.12`
- **Ubuntu/Debian**: `sudo apt install python3.12 python3.12-venv`
- **Windows**: Download from [python.org](https://www.python.org/downloads/)

### FFmpeg

FFmpeg handles video encoding, audio mixing, and media manipulation.

Check if FFmpeg is installed:

```bash
ffmpeg -version
```

**Install FFmpeg:**

- **macOS**: `brew install ffmpeg`
- **Ubuntu/Debian**: `sudo apt install ffmpeg`
- **Windows**: Download from [ffmpeg.org](https://ffmpeg.org/download.html) and add to PATH

### Git

Required for cloning the repository:

```bash
git --version
```

**Install Git:**

- **macOS**: `xcode-select --install` or `brew install git`
- **Ubuntu/Debian**: `sudo apt install git`
- **Windows**: Download from [git-scm.com](https://git-scm.com/downloads)

## Installation

### 1. Clone the Repository

```bash
git clone https://github.com/user/trailer-editor.git
cd trailer-editor
```

### 2. Run the Setup Script

The `run.sh` script handles virtual environment creation and dependency installation automatically:

```bash
./run.sh --help
```

This will:
1. Create a Python virtual environment (`.venv/`)
2. Install all dependencies from `requirements.txt`
3. Attempt to install Essentia for better music analysis
4. Show the help message

### 3. Configure API Keys

Copy the example environment file:

```bash
cp .env.example .env
```

Edit `.env` with your API keys:

```bash
nano .env   # or your preferred editor
```

**Required keys:**

| Key | Purpose | Get it from |
|-----|---------|-------------|
| `ANTHROPIC_API_KEY` | LLM reasoning (if using Anthropic) | [console.anthropic.com](https://console.anthropic.com) |
| `GEMINI_API_KEY` | LLM reasoning (if using Gemini) | [aistudio.google.com/apikey](https://aistudio.google.com/apikey) |
| `FAL_API_KEY` | Music generation | [fal.ai](https://fal.ai) |

**See [Configuration](configuration.md) for all environment variables.**

### 4. Verify Installation

Run a test with mock services (no API calls):

```bash
./run.sh --mock "Test trailer"
```

You should see the agent initialize and show available tools.

Run with preview mode to test the full pipeline:

```bash
./run.sh --preview "A mysterious thriller" --duration 15
```

This creates a 15-second trailer using placeholder clips instead of real footage.

## Optional: Better Music Analysis

The agent can use either Essentia or Librosa for music analysis. Both work, but Essentia provides more accurate:

- Downbeat detection (finding beat 1 of each measure)
- Structural segmentation
- Key and tempo detection

The `run.sh` script attempts to install Essentia automatically. If it fails:

```bash
# Activate the virtual environment
source .venv/bin/activate

# Try installing Essentia
pip install essentia

# If Essentia fails, Librosa is already installed as a fallback
pip install librosa  # Usually already installed
```

**Note:** Essentia has C++ dependencies that may not compile on all systems. The agent works fine with Librosa alone.

## Optional: Content Agent Integration

For generating real video footage instead of placeholder clips, you need the Content Agent:

1. Clone the Content Agent repository alongside this one:
   ```bash
   cd ..
   git clone https://github.com/user/content-agent.git "Content Agent"
   ```

2. Set the path in `.env`:
   ```bash
   CONTENT_AGENT_PATH=../Content Agent
   ```

Without Content Agent, use `--preview` mode for placeholder clips.

## Directory Structure After Installation

```
trailer-editor/
├── .env                    # Your configuration (create from .env.example)
├── .venv/                  # Virtual environment (created by run.sh)
├── run.sh                  # Main entry point
├── requirements.txt        # Python dependencies
├── video_editor/           # Source code
│   ├── agent/              # Agent core logic
│   ├── llm/                # LLM client implementations
│   ├── models/             # Data models
│   ├── services/           # Backend services
│   └── tools/              # Tool definitions
├── output/                 # Generated trailers (created on first run)
└── samples/                # Sample music files (optional)
    └── music/              # Place .mp3/.wav files here for --music flag
```

## Troubleshooting

### "No .env file found"

Create the file from the example:

```bash
cp .env.example .env
```

Then edit it with your API keys.

### "ANTHROPIC_API_KEY is required"

Either:
- Add your Anthropic API key to `.env`
- Use `--mock` flag for testing without API calls
- Switch to Gemini by setting `LLM_PROVIDER=gemini` in `.env`

### "FFmpeg not found"

Install FFmpeg using the commands in the Prerequisites section.

### Python version errors

Ensure Python 3.11+ is installed. The `run.sh` script will try to find Python 3.12 first, then 3.11, then 3.13.

### Essentia installation fails

This is fine - the agent falls back to Librosa automatically. You'll see:

```
Essentia not available - using Librosa (works fine)
```

See [Troubleshooting](troubleshooting.md) for more solutions.

## Next Steps

- [Quickstart](quickstart.md) - Create your first trailer
- [Configuration](configuration.md) - Customize settings
- [CLI Reference](../guides/cli-reference.md) - All command options
