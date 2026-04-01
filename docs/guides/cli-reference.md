# CLI Reference

Complete documentation for all command line options.

## Synopsis

```bash
./run.sh [OPTIONS] "prompt"
./run.sh --interactive
./run.sh --list-music
./run.sh --help
```

## Description

The Trailer Editor Agent creates trailers from text prompts using AI-powered editing. The agent generates or analyzes music, plans visual content, and assembles the final trailer.

## Arguments

### prompt

**Required:** Yes (except for `--interactive` and `--list-music`)
**Type:** String

The trailer description that guides the agent's creative decisions.

```bash
./run.sh "A tense psychological thriller about a detective"
```

The prompt should describe:
- The genre/mood of the trailer
- Key themes or concepts
- Any specific style preferences

**Good prompts:**
```bash
"An epic fantasy adventure with dragons and magic"
"A noir detective story set in 1940s Los Angeles"
"A heartwarming family comedy about a dog"
```

**Less effective prompts:**
```bash
"trailer"          # Too vague
"30 seconds"       # Use --duration instead
```

---

## Options

### -h, --help

Show help message and exit.

```bash
./run.sh --help
```

---

### --interactive, -i

Run in interactive REPL mode for exploration and conversation with the agent.

```bash
./run.sh --interactive
```

In interactive mode:
- Chat with the agent about trailer editing
- Execute tools manually
- Explore the tool system
- Type `quit` or `exit` to leave

**Note:** Requires an LLM API key (Anthropic or Gemini).

---

### --mock

Use mock services instead of real APIs. For testing without API calls.

```bash
./run.sh --mock "Test trailer"
```

Mock mode:
- Skips music generation (uses placeholder audio)
- Skips real footage generation
- Allows testing the full pipeline without costs
- Useful for development and CI

---

### --preview

Use placeholder clips (colored rectangles with labels) instead of real footage.

```bash
./run.sh --preview "Action movie trailer"
```

Preview mode:
- Fast iteration without Content Agent
- Placeholder clips show shot descriptions
- Music and audio are still fully processed
- Final trailer plays but with colored rectangles instead of video

**Recommended** for initial testing and rapid prototyping.

---

### --json

Output result as JSON only. Suppresses human-readable output.

```bash
./run.sh --json "Thriller trailer" | jq .
```

JSON output includes:
```json
{
  "success": true,
  "output_path": "./output/trailer.mp4",
  "duration": 30.2,
  "music_path": "./output/music/track.wav",
  "scene_count": 12,
  "error": null,
  "messages": []
}
```

Useful for scripting and automation.

---

### --verbose, -v

Enable verbose logging. Shows the agent's tool calls and decisions.

```bash
./run.sh --verbose "Thriller trailer"
```

Verbose mode shows:
- Which tools are being called
- Tool parameters and results (truncated)
- Phase transitions
- Progress indicators

---

### --debug

Show full LLM thinking (no truncation) plus debug-level logs.

```bash
./run.sh --debug "Thriller trailer"
```

Debug mode:
- Full LLM reasoning visible
- Complete tool results (not truncated)
- Debug-level log messages
- Useful for troubleshooting unexpected behavior

**Note:** Produces very long output.

---

### --output-dir, -o

Directory for output files. Default: `./output`

```bash
./run.sh -o ~/my-trailers "Epic adventure"
```

The directory will be created if it doesn't exist.

Structure after running:
```
my-trailers/
├── trailer.mp4
├── music/
│   └── ...
└── project_*/
    └── clips/
```

---

### --duration, -d

Trailer duration in seconds. Default: 30

```bash
./run.sh --duration 60 "Feature-length trailer"
./run.sh -d 15 "Quick teaser"
```

**Valid range:** 3-600 seconds

Common durations:
- 15s: Teaser
- 30s: Standard trailer
- 60s: Full trailer
- 90-120s: Extended trailer

---

### --mood

Music mood preset. Affects the emotional tone of the generated music.

```bash
./run.sh --mood epic "Fantasy adventure"
./run.sh --mood tense "Horror movie"
```

**Available moods:**

| Mood | Description |
|------|-------------|
| `epic` | Grand, sweeping, heroic |
| `tense` | Suspenseful, anxious, uneasy |
| `melancholic` | Sad, reflective, bittersweet |
| `uplifting` | Positive, hopeful, inspiring |
| `mysterious` | Intriguing, curious, enigmatic |
| `action` | Fast, energetic, driving |
| `romantic` | Tender, emotional, intimate |
| `dark` | Ominous, foreboding, sinister |
| `hopeful` | Optimistic, warm, encouraging |
| `ethereal` | Dreamy, otherworldly, ambient |

---

### --genre

Music genre preset. Affects the instrumentation and style.

```bash
./run.sh --genre orchestral "Period drama"
./run.sh --genre electronic "Sci-fi thriller"
```

**Available genres:**

| Genre | Description |
|-------|-------------|
| `cinematic` | Full orchestra with modern production |
| `orchestral` | Traditional orchestral arrangement |
| `electronic` | Synths, beats, digital sounds |
| `ambient` | Atmospheric, textural, minimal |
| `rock` | Guitar-driven, drums, bass |
| `hip_hop` | Beats, samples, urban feel |
| `pop` | Contemporary, accessible |
| `classical` | Traditional classical style |
| `hybrid` | Mix of orchestral and electronic |

---

### --music

Use an existing music track instead of generating one.

```bash
# Sample name (from samples/music/)
./run.sh --music epic_theme "Action trailer"

# Local file path
./run.sh --music ./my-track.mp3 "Custom trailer"

# URL (will be downloaded)
./run.sh --music https://my-site.example.com/track.mp3 "Trailer"
```

The agent will:
1. Skip music generation
2. Analyze the provided track
3. Use it for the trailer

**Supported formats:** MP3, WAV, M4A, AAC, FLAC, OGG

---

### --list-music

List available sample music files and exit.

```bash
./run.sh --list-music
```

Output:
```
📁 Sample Music Directory:
   /path/to/video-editor/samples/music

🎵 Available samples:
   - epic_theme
   - dark_ambient
   - action_beat

Usage: ./run.sh --music epic_theme "Your trailer prompt"
```

Add your own music to `samples/music/` to make it available.

---

### --music-only

Only generate and edit music. Skip footage generation and video assembly.

```bash
./run.sh --music-only --duration 45 "Epic orchestral build"
```

Music-only mode:
- Creates and edits the soundtrack
- No video clips generated
- No final trailer assembled
- Output is the mixed audio file

Useful for:
- Testing music generation
- Creating soundtracks to use later
- Rapid music iteration

---

## Exit Codes

| Code | Meaning |
|------|---------|
| 0 | Success |
| 1 | Error (see error message) |

---

## Environment Variables

These can be set in `.env` or exported before running:

```bash
export LLM_PROVIDER=gemini
./run.sh "Trailer prompt"
```

See [Configuration](../getting-started/configuration.md) for details.

---

## Examples

### Basic Trailer

```bash
./run.sh "A sci-fi thriller about AI awakening"
```

### Preview with Custom Duration

```bash
./run.sh --preview --duration 45 "Epic fantasy adventure"
```

### Specific Mood and Genre

```bash
./run.sh --preview --mood tense --genre orchestral \
  "A psychological horror film about isolation"
```

### Using Existing Music

```bash
./run.sh --preview --music my_soundtrack \
  "Action movie with car chases"
```

### Debug Mode

```bash
./run.sh --preview --debug "Test trailer" 2>&1 | tee debug.log
```

### JSON Output for Scripting

```bash
result=$(./run.sh --json --preview "Quick test")
echo "$result" | jq '.output_path'
```

---

## Related

- [Quickstart](../getting-started/quickstart.md) - First steps
- [CLI Cheatsheet](../reference/cli-cheatsheet.md) - Quick reference
- [Configuration](../getting-started/configuration.md) - Environment variables
