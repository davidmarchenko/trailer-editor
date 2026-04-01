# Command Line Interface

The Video Editor Agent provides a full-featured CLI for trailer creation.

## Quick Start

```bash
# Using the convenience script (recommended)
./run.sh "A sci-fi thriller about AI awakening"

# Direct Python invocation
python -m video_editor "A sci-fi thriller about AI awakening"
```

The `run.sh` script automatically:
- Creates and activates a virtual environment
- Installs dependencies (including Essentia if possible)
- Loads environment variables from `.env`
- Runs the agent with your prompt

---

## Basic Usage

### Create a Trailer

```bash
# Simple prompt
./run.sh "Epic fantasy adventure"

# With mood and genre hints
./run.sh --mood epic --genre orchestral "Fantasy adventure"

# Specify duration
./run.sh --duration 60 "One minute trailer"
```

### Preview Mode

Generate trailers with placeholder clips (fast, no footage generation):

```bash
./run.sh --preview "Action movie trailer"
```

This creates colored rectangles with labels instead of real footage, perfect for:
- Testing structure and timing
- Quick iterations
- Client previews

### Music Only

Generate and edit music without video assembly:

```bash
./run.sh --music-only "Tense electronic soundtrack"
```

### Use Existing Music

Skip music generation and work with an existing track:

```bash
# From samples folder
./run.sh --music sample_track "Visuals for this track"

# From local file
./run.sh --music ./my_music.mp3 "Sync to this song"

# List available samples
./run.sh --list-music
```

---

## All Options

| Option | Short | Description |
|--------|-------|-------------|
| `--preview` | | Use placeholder clips instead of real footage |
| `--music-only` | | Generate/edit music only, skip video |
| `--music <path>` | | Use existing music (path, URL, or sample name) |
| `--list-music` | | List available sample music files |
| `--mood <mood>` | | Music mood (epic, tense, etc.) |
| `--genre <genre>` | | Music genre (orchestral, electronic, etc.) |
| `--duration <secs>` | `-d` | Target duration (default: 30) |
| `--output-dir <path>` | `-o` | Output directory (default: ./output) |
| `--interactive` | `-i` | Interactive REPL mode |
| `--verbose` | `-v` | Show agent thinking and tool calls |
| `--debug` | | Full debug output, no truncation |
| `--json` | | Output result as JSON only |
| `--mock` | | Use mock services (no API calls) |

---

## Mood Options

| Mood | Description |
|------|-------------|
| `epic` | Grand, heroic, triumphant |
| `tense` | Suspenseful, anxious |
| `melancholic` | Sad, reflective |
| `uplifting` | Hopeful, inspiring |
| `mysterious` | Enigmatic, curious |
| `action` | High-energy, driving |
| `romantic` | Emotional, tender |
| `dark` | Ominous, foreboding |
| `hopeful` | Optimistic, bright |
| `ethereal` | Dreamy, otherworldly |

## Genre Options

| Genre | Description |
|-------|-------------|
| `cinematic` | Classic film score style |
| `orchestral` | Full orchestra |
| `electronic` | Synths, modern |
| `ambient` | Atmospheric, textural |
| `rock` | Guitar-driven |
| `hip_hop` | Beat-focused |
| `pop` | Contemporary |
| `classical` | Traditional orchestral |
| `hybrid` | Orchestral + electronic |

---

## Interactive Mode

Enter an interactive REPL with LLM reasoning:

```bash
./run.sh --interactive
```

This opens a conversation where you can:
- Ask questions about trailer creation
- Execute tools step by step
- Explore the music and video
- Get feedback on your approach

---

## Output

### Success Output

```
============================================================
TRAILER CREATED SUCCESSFULLY
============================================================

Output: ./output/trailer.mp4
Duration: 60.0s
Music: ./output/music/edited_track.mp3
Scenes: 15

============================================================
```

### JSON Output

Use `--json` for machine-readable output:

```bash
./run.sh --json "Action trailer" > result.json
```

```json
{
  "success": true,
  "output_path": "./output/trailer.mp4",
  "duration": 60.0,
  "music_path": "./output/music/edited_track.mp3",
  "scene_count": 15,
  "error": null,
  "messages": []
}
```

---

## Progress Display

The agent shows real-time progress with spinners and color-coded output:

```
⏺ Music Generation
│ mood: epic
│ genre: orchestral
│ duration_seconds: 90
└ ✓ → ./output/music/track.mp3 → 90.0s

⏺ Music Analysis
│ audio_path: ./output/music/track.mp3
└ ✓ → 120 BPM → 45 beats

⏺ Thinking
│ I'll select sections that build energy...
│ The climax at 45s would work well...

⏺ Splice Sections
└ ✓ → ./output/music/spliced.mp3 → 60.0s
```

Use `--verbose` to see more detail, or `--debug` for full LLM thinking.

---

## Environment Setup

### Required in `.env`

```bash
# LLM Provider (choose one)
LLM_PROVIDER=gemini  # or "anthropic"

# API Keys
GEMINI_API_KEY=your-key    # if using gemini
ANTHROPIC_API_KEY=sk-ant-  # if using anthropic

# Music Generation
FAL_API_KEY=your-fal-key
```

### run.sh Script

The convenience script handles:
1. Virtual environment creation/activation
2. Dependency installation
3. Essentia installation (if possible)
4. Environment variable loading
5. Running the agent

You can also run directly:

```bash
source .venv/bin/activate
export $(grep -v '^#' .env | xargs)
python -m video_editor "Your prompt"
```

---

## Troubleshooting

### "No .env file found"

```bash
cp .env.example .env
nano .env  # Add your API keys
```

### "ANTHROPIC_API_KEY is required"

Either:
1. Add your Anthropic key to `.env`
2. Switch to Gemini: `LLM_PROVIDER=gemini`
3. Use `--mock` for testing without APIs

### "FFmpeg not found"

Install FFmpeg:
```bash
# macOS
brew install ffmpeg

# Ubuntu/Debian
sudo apt install ffmpeg

# Windows
choco install ffmpeg
```

### Rate Limit Errors

Add backup API keys to `.env`:
```bash
GEMINI_API_KEY_BACKUP=backup-key
ANTHROPIC_API_KEY_BACKUP=backup-key
```

The agent will automatically switch to backup keys on rate limits.
