# Quickstart

Create your first trailer in under 5 minutes.

## Before You Start

Make sure you have:
- Completed [Installation](installation.md)
- Added at least one LLM API key to `.env` (Anthropic or Gemini)
- Added a FAL API key for music generation (or use `--mock`)

## Your First Trailer

### Step 1: Run with Preview Mode

Preview mode uses colored placeholder clips instead of real footage. This is the fastest way to test the full pipeline:

```bash
./run.sh --preview "A tense psychological thriller about a detective"
```

The agent will:
1. Generate music matching the mood
2. Analyze the music for beats and structure
3. Plan visual shots based on the music's energy
4. Create placeholder clips (colored rectangles with labels)
5. Assemble everything into a trailer

### Step 2: Watch the Progress

The agent shows its thinking and progress:

```
┌─────────────────────────────────────────────────────────┐
│ Phase 1: Music Generation                               │
└─────────────────────────────────────────────────────────┘

🎵 Generating music...
   Mood: tense
   Genre: cinematic
   Duration: 30s

🔍 Analyzing music...
   Tempo: 95 BPM
   Beats: 48
   Sections: INTRO → BUILD → CLIMAX → OUTRO

🎬 Planning shots...
   Cut points: 12 (narrative strategy)
   ...
```

### Step 3: Find the Output

When complete, you'll see:

```
════════════════════════════════════════════════════════════
TRAILER CREATED SUCCESSFULLY
════════════════════════════════════════════════════════════

Output: ./output/trailer.mp4
Duration: 30.2s
Music: ./output/music/generated_track.wav
Scenes: 12
```

Open the trailer:

```bash
# macOS
open ./output/trailer.mp4

# Linux
xdg-open ./output/trailer.mp4

# Windows
start ./output/trailer.mp4
```

## Customizing Your Trailer

### Set the Duration

```bash
# 15-second trailer
./run.sh --preview --duration 15 "Quick action teaser"

# 60-second full trailer
./run.sh --preview --duration 60 "Epic fantasy adventure"
```

### Specify Mood and Genre

```bash
# Specific mood
./run.sh --preview --mood epic "Fantasy adventure"

# Specific genre
./run.sh --preview --genre orchestral "Period drama"

# Both
./run.sh --preview --mood tense --genre electronic "Sci-fi thriller"
```

**Available moods:** epic, tense, melancholic, uplifting, mysterious, action, romantic, dark, hopeful, ethereal

**Available genres:** cinematic, orchestral, electronic, ambient, rock, hip_hop, pop, classical, hybrid

### Use Your Own Music

```bash
# From samples folder
./run.sh --preview --music "my_track" "Action trailer"

# From file path
./run.sh --preview --music ./path/to/song.mp3 "Drama trailer"
```

First, add music files to `samples/music/`:

```bash
mkdir -p samples/music
cp ~/Downloads/epic_track.mp3 samples/music/
```

List available samples:

```bash
./run.sh --list-music
```

### Music-Only Mode

Skip video assembly entirely and just create an edited soundtrack:

```bash
./run.sh --music-only --duration 45 "Epic orchestral build"
```

This is useful for:
- Testing music generation
- Creating soundtracks to use later
- Rapid music iteration

## Understanding the Output

After running, check the `output/` directory:

```
output/
├── trailer.mp4          # The final trailer
├── music/
│   ├── generated_track.wav    # Original generated music
│   ├── spliced.wav           # Edited/spliced music (if any)
│   └── mixed_final.wav       # Final audio mix
└── project_*/
    └── clips/               # Placeholder clips (deleted after success)
```

## Verbose and Debug Modes

### Verbose Mode

See the agent's tool calls without full LLM thinking:

```bash
./run.sh --preview --verbose "Thriller trailer"
```

### Debug Mode

See complete LLM reasoning (untruncated) plus debug logs:

```bash
./run.sh --preview --debug "Thriller trailer"
```

Use debug mode when troubleshooting unexpected behavior.

## Example Prompts

Here are some prompts that work well:

```bash
# Action
./run.sh --preview "A high-octane action movie with car chases and explosions"

# Horror
./run.sh --preview --mood dark "A supernatural horror film in an abandoned asylum"

# Romance
./run.sh --preview --mood romantic --genre orchestral "A sweeping romance set in 1920s Paris"

# Sci-Fi
./run.sh --preview --mood tense "A dystopian sci-fi thriller about AI uprising"

# Comedy
./run.sh --preview --mood uplifting "A buddy comedy about two unlikely friends"

# Documentary
./run.sh --preview --mood mysterious "A true crime documentary about an unsolved case"
```

## Common Issues

### "No music analysis backend available"

Install a music analysis library:

```bash
source .venv/bin/activate
pip install librosa
```

### Trailer is silent

Check that FFmpeg is installed and in your PATH:

```bash
ffmpeg -version
```

### Agent gets stuck

Use Ctrl+C to cancel, then try with `--debug` to see what's happening:

```bash
./run.sh --preview --debug "Your prompt"
```

See [Troubleshooting](troubleshooting.md) for more solutions.

## Next Steps

- [Configuration](configuration.md) - Customize all settings
- [CLI Reference](../guides/cli-reference.md) - Complete command documentation
- [Preview Mode Guide](../guides/preview-mode.md) - Getting the most from placeholders
- [Trailer from Scratch Tutorial](../tutorials/trailer-from-scratch.md) - Deep dive into the process
