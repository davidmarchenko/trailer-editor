# Music Generation Tools

Music generation tools create original soundtracks for trailers using one of three backends: **ElevenLabs** (via FAL), **FAL** (direct), or **ACE-Step** (self-hosted).

## Overview

| Tool | Purpose | When to Use |
|------|---------|-------------|
| `music_generate` | Create music track | Starting a new trailer |
| `music_list_options` | See available options | Exploring moods/genres |
| `music_check_available` | Check service health | Before generating (cold-start backends) |

## music_generate

Generates instrumental music using AI.

### Parameters

```json
{
  "mood": "epic",
  "genre": "orchestral",
  "duration_seconds": 30,
  "prompt": null,
  "structure": "build_to_climax"
}
```

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `mood` | string | No | `"epic"` | Emotional tone |
| `genre` | string | No | `"cinematic"` | Musical style |
| `duration_seconds` | integer | No | `30` | Length (3-600; ACE-Step minimum 10) |
| `prompt` | string | No | - | Text description (alternative to mood/genre) |
| `structure` | string | No | `"build_to_climax"` | Energy structure |

### ACE-Step Parameters

These parameters only apply when the ACE-Step backend is active. They are ignored by ElevenLabs and FAL.

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `bpm` | integer | No | `120` | Beats per minute (40-300) |
| `key_scale` | string | No | - | Musical key and scale (e.g. `"C major"`, `"A minor"`) |
| `inference_steps` | integer | No | `60` | Number of denoising steps (higher = better quality, slower) |
| `seed` | integer | No | `-1` | Random seed for reproducibility (-1 for random) |

> **Note:** ACE-Step enforces a minimum duration of 10 seconds. Requests for shorter durations will be automatically raised to 10s.

### Mood Options

| Mood | Description | Best For |
|------|-------------|----------|
| `epic` | Grand, sweeping, heroic | Action, fantasy, adventure |
| `tense` | Suspenseful, anxious | Thriller, horror |
| `melancholic` | Sad, reflective | Drama, tragedy |
| `uplifting` | Positive, hopeful | Comedy, family |
| `mysterious` | Intriguing, curious | Mystery, sci-fi |
| `action` | Fast, energetic | Action, sports |
| `romantic` | Tender, emotional | Romance, drama |
| `dark` | Ominous, foreboding | Horror, thriller |
| `hopeful` | Optimistic, warm | Drama, inspiration |
| `ethereal` | Dreamy, otherworldly | Fantasy, art film |

### Genre Options

| Genre | Description | Instruments |
|-------|-------------|-------------|
| `cinematic` | Full production | Orchestra + modern |
| `orchestral` | Traditional orchestra | Strings, brass, woodwinds |
| `electronic` | Digital, synthetic | Synths, beats, bass |
| `ambient` | Atmospheric, textural | Pads, drones, textures |
| `rock` | Guitar-driven | Guitars, drums, bass |
| `hip_hop` | Beat-focused | Drums, samples, bass |
| `pop` | Contemporary | Mixed, accessible |
| `classical` | Traditional | Pure orchestral |
| `hybrid` | Mixed styles | Orchestra + electronic |

### Structure Options

| Structure | Description | Best For |
|-----------|-------------|----------|
| `build_to_climax` | Starts quiet, builds to peak | Most trailers |
| `constant_energy` | Steady intensity throughout | Music videos, montages |
| `bookend` | Strong start, quiet middle, strong end | Two-peak trailers |
| `custom` | Follows prompt description | Specific requirements |

### Output

```json
{
  "success": true,
  "track_id": "track_abc123",
  "file_path": "output/music/generated_track.wav",
  "duration": 30.2,
  "mood": "epic",
  "genre": "orchestral"
}
```

### Examples

#### Basic Generation

```json
{
  "tool": "music_generate",
  "mood": "tense",
  "genre": "orchestral",
  "duration_seconds": 30
}
```

#### Using Prompt

```json
{
  "tool": "music_generate",
  "prompt": "A dark, brooding piece with low strings and ominous brass, building to a powerful climax with percussion",
  "duration_seconds": 45
}
```

#### Hybrid Genre

```json
{
  "tool": "music_generate",
  "mood": "epic",
  "genre": "hybrid",
  "duration_seconds": 60,
  "structure": "build_to_climax"
}
```

#### ACE-Step with Custom Parameters

```json
{
  "tool": "music_generate",
  "prompt": "Epic orchestral trailer music with rising tension",
  "duration_seconds": 30,
  "bpm": 140,
  "key_scale": "D minor",
  "inference_steps": 100,
  "seed": 42
}
```

---

## music_check_available

Checks whether the music generation service is reachable and ready to handle requests. Useful for cold-start backends like ACE-Step that may need time to spin up.

### Parameters

None required.

```json
{
  "tool": "music_check_available"
}
```

### Output

```json
{
  "success": true,
  "available": true,
  "backend": "ace_step",
  "message": "Music generation service is available"
}
```

### Use Cases

- Checking service health before starting a generation workflow
- Detecting cold-start delays on self-hosted backends
- Verifying API key configuration is correct

> **Tip:** For self-hosted ACE-Step, the first call after a period of inactivity may take longer while the model loads into GPU memory. Use `music_check_available` to warm up the service before generating.

---

## music_list_options

Lists all available moods and genres.

### Parameters

None required.

```json
{
  "tool": "music_list_options"
}
```

### Output

```json
{
  "success": true,
  "moods": [
    {"value": "epic", "description": "Grand, sweeping, heroic"},
    {"value": "tense", "description": "Suspenseful, anxious"},
    {"value": "melancholic", "description": "Sad, reflective"},
    // ... all moods
  ],
  "genres": [
    {"value": "cinematic", "description": "Full production"},
    {"value": "orchestral", "description": "Traditional orchestra"},
    // ... all genres
  ],
  "structures": [
    {"value": "build_to_climax", "description": "Starts quiet, builds to peak"},
    {"value": "constant_energy", "description": "Steady intensity"},
    // ... all structures
  ]
}
```

### Use Cases

- Discovering available options
- Building user interfaces
- Programmatic option selection

---

## Generation Workflow

### Basic Workflow

```
1. music_generate     → Create track
2. music_analyze      → Understand structure
3. (optional editing) → Splice, add silence
4. Add SFX           → Hits, whooshes, risers
5. music_mix_sfx     → Combine everything
```

### With AI Review (Gemini)

```
1. music_generate     → Create track
2. audio_listen       → AI describes the music
3. (If not right)     → Regenerate with different params
4. music_analyze      → Understand structure
5. Continue workflow...
```

---

## Choosing Parameters

### By Film Genre

| Film Genre | Mood | Music Genre |
|------------|------|-------------|
| Action | `epic` or `action` | `hybrid`, `orchestral` |
| Horror | `dark` or `tense` | `orchestral`, `ambient` |
| Thriller | `tense` | `orchestral`, `electronic` |
| Drama | `melancholic` or `hopeful` | `orchestral`, `classical` |
| Comedy | `uplifting` | `pop`, `orchestral` |
| Sci-Fi | `mysterious` or `epic` | `electronic`, `hybrid` |
| Fantasy | `epic` or `ethereal` | `orchestral`, `ambient` |
| Romance | `romantic` | `orchestral`, `classical` |

### By Trailer Length

| Duration | Structure | Notes |
|----------|-----------|-------|
| 15s (teaser) | `build_to_climax` | Fast build, single peak |
| 30s (standard) | `build_to_climax` | Classic trailer structure |
| 60s (full) | `build_to_climax` | Room for multiple sections |
| 90s+ (extended) | `bookend` | Two peaks possible |

---

## Tips

### Start with Defaults

The defaults (`epic`, `cinematic`, `build_to_climax`) work well for most trailers. Only customize if needed.

### Match Mood to Story

The mood should reflect the film's emotional tone, not just "be exciting":
- A quiet drama needs `melancholic` not `epic`
- A horror film needs `dark` not `action`

### Preview Before Committing

Use `--preview` mode to test music before generating footage:

```bash
./run.sh --preview --mood tense --genre ambient "Horror trailer"
```

### Consider the Climax

Most trailer music should build to a climax. Use `build_to_climax` unless you have a specific reason not to.

### Duration Padding

Generated music may be slightly longer or shorter than requested. The agent handles trimming automatically.

---

## Service Details

Music generation supports three backends, selected automatically based on which credentials are configured:

### Backend Selection Priority

Backends are tried in this order:

1. **FAL** — Used when `FAL_API_KEY` is set.
2. **ElevenLabs** — Used when `ELEVENLABS_API_KEY` or `ELEVENLABS_MUSIC_API_KEY` is set.
3. **ACE-Step** — Used when `ACE_STEP_SERVICE_URL` is set. Self-hosted, no per-request cost.

When multiple backends are configured, the agent automatically falls back to the next backend if the primary one fails at runtime. For example, if ACE-Step and FAL are both configured and ACE-Step returns an error, the request is retried on FAL without manual intervention.

### ACE-Step (Self-Hosted)

- Runs on your own GPU infrastructure
- Supports fine-grained control (BPM, key/scale, seed)
- Minimum duration: 10 seconds
- Cold-start: first request may be slow while model loads into memory
- Use `music_check_available` to warm up the service

### FAL

- Cloud-hosted via FAL API
- Routes to ElevenLabs music generation
- Result downloaded as WAV and saved to `output/music/`
- Generous rate limits; long tracks may be queued during busy periods

### ElevenLabs (Direct)

- Direct API access to ElevenLabs music generation
- Requires a dedicated music API key or general ElevenLabs key

### Timeout

Generation can take 30-120 seconds depending on duration and backend. The default timeout is configurable:

```bash
MUSIC_GENERATION_TIMEOUT=180  # 3 minutes
```

---

## Related

- [Music Analysis](music-analysis.md) - Analyzing generated music
- [Music Editing](music-editing.md) - Editing the track
- [Configuration](../getting-started/configuration.md) - API key setup
