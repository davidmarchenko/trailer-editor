# Video Editor Agent

AI-powered trailer creation agent that orchestrates music generation, analysis, editing, and video assembly.

## Quick Start

```bash
# 1. Clone and enter directory
git clone https://github.com/davidmarchenko/trailer-editor.git
cd trailer-editor

# 2. Setup environment variables
cp .env.example .env
# Edit .env with your API keys

# 3. Run with the convenience script
./run.sh "Create an epic sci-fi trailer"

# Or with options
./run.sh --preview "Horror movie trailer"  # Uses placeholder clips
./run.sh --mood tense --genre electronic "Thriller trailer"
```

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         VIDEO EDITOR AGENT                               │
│    Powered by Anthropic Claude or Google Gemini                         │
├─────────────────────────────────────────────────────────────────────────┤
│  1. Music Generation  →  FAL/ElevenLabs API (instrumental tracks)       │
│  2. Music Analysis    →  Essentia/Librosa (beats, segments, energy)     │
│  3. Music Editing     →  Extract, splice, time-stretch                   │
│  4. Shot Planning     →  Sync shots to music beats and energy curve     │
│  5. Clip Generation   →  Content Agent or placeholder clips             │
│  6. Audio Mixing      →  Layer tracks, mix and duck audio               │
│  7. Assembly          →  FFmpeg: clips + music → final trailer          │
└─────────────────────────────────────────────────────────────────────────┘
```

## Installation

```bash
cd trailer-editor

# Create virtual environment
python -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Install music analysis (choose one)
pip install essentia      # Recommended: better accuracy
# OR
pip install librosa       # Easier install, pure Python

# Optional: Install Content Agent for real footage generation
# See https://github.com/davidmarchenko/content-agent for storyboard integration
pip install git+https://github.com/davidmarchenko/content-agent.git
```

## Configuration

### Environment Variables

Copy `.env.example` to `.env` and configure:

```bash
# LLM Provider (choose one)
LLM_PROVIDER=gemini          # or "anthropic"

# If using Gemini:
GEMINI_API_KEY=your-key-here
GEMINI_MODEL=gemini-3-pro-preview

# If using Anthropic:
ANTHROPIC_API_KEY=sk-ant-...

# Music generation (required)
FAL_API_KEY=your-fal-key

# Optional: backup API keys for automatic failover
GEMINI_API_KEY_BACKUP=backup-key
ANTHROPIC_API_KEY_BACKUP=sk-ant-backup
```

### API Keys Required

| Provider | Purpose | Get Key From |
|----------|---------|--------------|
| Gemini or Anthropic | LLM reasoning | [AI Studio](https://aistudio.google.com/apikey) or [Anthropic Console](https://console.anthropic.com) |
| FAL | Music generation | [fal.ai](https://fal.ai) |

## CLI Usage

### Basic Commands

```bash
# Create a trailer
./run.sh "A sci-fi thriller about AI awakening"

# Preview mode (placeholder clips instead of real footage)
./run.sh --preview "Action movie trailer"

# Music only (skip footage and assembly)
./run.sh --music-only "Epic orchestral piece"

# Use existing music
./run.sh --music sample_track "Create visuals for this track"
./run.sh --music ./my_music.mp3 "Sync to this song"

# Specify mood and genre
./run.sh --mood epic --genre orchestral "Fantasy adventure"

# Interactive mode (REPL with LLM)
./run.sh --interactive

# Verbose output
./run.sh --verbose "Debug trailer creation"

# Full debug mode (shows LLM thinking)
./run.sh --debug "Detailed output"
```

### Options Reference

| Option | Description |
|--------|-------------|
| `--preview` | Use colored placeholders instead of real footage |
| `--music-only` | Generate and edit music only (no video) |
| `--music <path>` | Use existing music file or sample name |
| `--mood <mood>` | Music mood: epic, tense, melancholic, uplifting, mysterious, etc. |
| `--genre <genre>` | Music genre: cinematic, orchestral, electronic, ambient, rock, etc. |
| `--duration <secs>` | Target trailer duration (default: 30) |
| `--output-dir <path>` | Output directory (default: ./output) |
| `--interactive`, `-i` | Interactive REPL mode |
| `--verbose`, `-v` | Show agent's thinking and tool calls |
| `--debug` | Full debug output with no truncation |
| `--json` | Output result as JSON |
| `--list-music` | List available sample music files |
| `--mock` | Use mock services (no API calls) |

## Features

### LLM Providers

| Provider | Model | Features |
|----------|-------|----------|
| **Gemini** | gemini-3-pro-preview | Multimodal tools (listen to audio, watch video) |
| **Anthropic** | claude-sonnet-4-20250514 | Excellent reasoning, reliable tool use |

Both providers support automatic fallback to backup API keys on rate limits.

### Music Tools (25+)

| Category | Tools |
|----------|-------|
| **Generation** | `music_generate`, `music_list_moods` |
| **Analysis** | `music_analyze`, `music_get_beats`, `music_get_phrases`, `music_get_dynamics` |
| **Detection** | `music_detect_vocals`, `music_detect_impacts`, `music_detect_builds`, `music_detect_onsets` |
| **Editing** | `music_extract_section`, `music_splice`, `music_time_stretch`, `music_insert_silence` |
| **Cut Points** | `music_get_cuts`, `music_get_safe_cuts`, `music_get_dynamic_cuts`, `music_get_cut_pattern` |
| **Mixing** | `music_mix_sfx`, `music_duck_at`, `music_layer_tracks` |

### Video/Assembly Tools

| Tool | Description |
|------|-------------|
| `video_assemble` | Combine clips + music into final trailer |
| `video_get_duration` | Get video file duration |
| `video_get_info` | Get resolution, fps, codec info |
| `video_trim` | Trim video to specific timing |
| `placeholder_generate` | Create colored placeholder clip |
| `placeholder_generate_batch` | Create multiple placeholders |

### Meta Tools

| Tool | Description |
|------|-------------|
| `search_tools` | Find tools by capability/category |
| `validate_plan` | Verify trailer plan before execution |

### Multimodal Tools (Gemini only)

| Tool | Description |
|------|-------------|
| `audio_listen` | AI listens to music and describes mood/structure |
| `video_analyze_clip` | AI watches video and describes content |
| `trailer_review` | AI reviews assembled trailer with feedback |
| `trailer_quality_check` | Pass/fail quality gate |

### Content Agent Tools

| Tool | Description |
|------|-------------|
| `footage_generate` | Generate footage for a scene |
| `footage_generate_batch` | Generate multiple scenes in parallel |
| `footage_check` | Check if Content Agent is available |

## Project Structure

```
trailer-editor/
├── video_editor/
│   ├── agent/
│   │   ├── core.py              # VideoEditorAgent
│   │   ├── prompts.py           # System prompts
│   │   ├── progress.py          # Terminal UI with spinners
│   │   └── genre_templates.py   # Genre conventions
│   ├── config/
│   │   └── settings.py          # Environment configuration
│   ├── llm/
│   │   ├── __init__.py
│   │   └── clients.py           # Anthropic & Gemini clients
│   ├── models/
│   │   ├── music.py             # Music data models
│   │   └── assembly.py          # Assembly data models
│   ├── services/
│   │   ├── music_generation_service.py
│   │   ├── music_analysis_service.py
│   │   ├── music_editor.py
│   │   ├── audio_mixer.py
│   │   ├── color_clip_generator.py
│   │   ├── assembly_service.py
│   │   ├── multimodal_service.py
│   │   ├── content_agent_manager.py
│   │   └── observability.py
│   ├── tools/
│   │   ├── music_tools.py
│   │   ├── assembly_tools.py
│   │   ├── content_agent_tools.py
│   │   ├── meta_tools.py
│   │   ├── placeholder_tools.py
│   │   └── multimodal_tools.py
│   └── main.py                  # CLI entry point
├── .docs/
│   ├── tools/                   # Tool documentation
│   └── workflows/               # End-to-end examples
├── samples/
│   └── music/                   # Sample music files
├── tests/                       # Test suite
├── Reference Examples/          # Trailer breakdown analysis
├── run.sh                       # Convenience runner script
├── requirements.txt
└── .env.example
```

## Trailer Creation Workflow

```
1. UNDERSTAND  →  Parse brief, determine genre/mood
2. GENERATE    →  Create 90-120s of music (more than needed)
3. ANALYZE     →  Find beats, segments, energy peaks
4. SELECT      →  Choose best sections for story arc
5. EDIT        →  Splice sections with crossfades
6. PLAN        →  Map shots to beats/energy, validate plan
7. GENERATE    →  Create clips (real or placeholder)
8. MIX         →  Add SFX, layer tracks, volume automation
9. ASSEMBLE    →  Combine clips + music into final video
```

### Genre Conventions

The agent understands genre-specific trailer conventions:

| Genre | Pacing | Key Elements |
|-------|--------|--------------|
| **Action** | Fast cuts, building acceleration | Hits, whooshes, explosive finale |
| **Horror** | Slow burn, tension | Silence, dread, jump scare placement |
| **Comedy** | Upbeat, rhythmic | Light music, end on laugh |
| **Drama** | Emotional build | Character focus, sweeping music |
| **Sci-Fi** | Wonder and scale | Epic reveals, electronic textures |

## Services Overview

### MusicGenerationService

Generate instrumental tracks via FAL/ElevenLabs API.

```python
from video_editor.services import FalMusicGenerationService
from video_editor.models import MusicGenerationRequest, MusicMood, MusicGenre

service = FalMusicGenerationService(api_key="...", output_dir="./output")
await service.connect()

track = await service.generate(MusicGenerationRequest(
    prompt="epic cinematic orchestral, building tension",
    duration_ms=90000,
    mood=MusicMood.EPIC,
    genre=MusicGenre.ORCHESTRAL,
))
```

### MusicAnalysisService

Analyze audio for beats, tempo, segments, and energy.

```python
from video_editor.services import MusicAnalysisService

analyzer = MusicAnalysisService()
await analyzer.connect()

analysis = await analyzer.analyze("track.mp3")
print(f"Tempo: {analysis.tempo} BPM")
print(f"Beats: {len(analysis.beats)}")
print(f"Segments: {len(analysis.segments)}")
```

### MusicEditor

Creative audio editing: extract, splice, stretch.

```python
from video_editor.services import MusicEditor

editor = MusicEditor(output_dir="./output")

# Extract a section
section = await editor.extract_section("track.mp3", 30.0, 60.0)

# Splice multiple sections with crossfades
spliced = await editor.splice([
    {"path": "track.mp3", "start": 0, "end": 15},
    {"path": "track.mp3", "start": 45, "end": 75},
], crossfade_ms=500)
```

### AudioMixer

Professional audio processing and SFX.

```python
from video_editor.services import AudioMixer, SoundEffect

mixer = AudioMixer(output_dir="./output")

# Add a hit at a timestamp
hit_path = await mixer.add_hit(10.5, intensity="heavy", tone="dark")

# Mix SFX into a track
mixed = await mixer.mix_sfx("track.mp3", [
    {"type": "hit", "time": 10.5},
    {"type": "whoosh", "time": 15.0},
    {"type": "suckback", "time": 29.0},
])
```

### ColorClipGenerator

Generate placeholder video clips for preview/animatic mode.

```python
from video_editor.services import ColorClipGenerator, ColorClip

generator = ColorClipGenerator(output_dir="./output")

clip = await generator.generate(ColorClip(
    color="#1a1a2e",
    duration=3.0,
    label="WIDE: City skyline at night",
))
```

## Dependencies

### Python Packages

- **httpx** - Async HTTP client
- **structlog** - Structured logging
- **numpy** - Array operations
- **anthropic** - Anthropic Claude API
- **google-genai** - Google Gemini API
- **essentia** or **librosa** - Music analysis
- **pydub** - Audio processing
- **soundfile** - Audio file I/O

### System Requirements

- Python 3.11+
- FFmpeg installed and in PATH
- API keys for LLM and music generation

## Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=video_editor

# Run specific test file
pytest tests/test_tools/test_music_tools.py
```

## Documentation

Detailed documentation is available in `.docs/`:

- [Tool Documentation](.docs/tools/) - Detailed specs for each service
- [Workflows](.docs/workflows/) - End-to-end examples
- [AGENTS.md](AGENTS.md) - Agent guidance for tool usage

## License

MIT
