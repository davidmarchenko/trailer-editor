# Audio Mixing Tools

Audio mixing tools combine multiple audio sources (music, effects, dialogue) into a final mix.

## Overview

| Tool | Purpose | When to Use |
|------|---------|-------------|
| `music_mix_sfx` | Combine music + effects | Final audio preparation |
| `music_duck_at` | Lower volume at points | Make room for dialogue |
| `music_layer_tracks` | Blend multiple tracks | Complex arrangements |

## music_mix_sfx

Combines the main music track with sound effects files.

### Use Cases

- Final audio preparation before video assembly
- Combining music with additional audio effect files
- Creating the master audio track

### Parameters

```json
{
  "music_path": "output/music/edited_track.wav",
  "sfx_paths": [
    {"path": "output/sfx/impact.wav", "time": 15.0, "volume": 1.0},
    {"path": "output/sfx/transition.wav", "time": 8.0, "volume": 0.8}
  ],
  "output_path": "output/music/mixed_final.wav"
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `music_path` | string | Yes | Main music track |
| `sfx_paths` | array | No | SFX files with timing |
| `output_path` | string | No | Output file (default: `mixed_final.wav`) |
| `music_volume` | number | No | Music volume 0-1 (default: 1.0) |

### SFX Entry Format

Each entry in `sfx_paths`:

```json
{
  "path": "output/sfx/effect.wav",  // Path to SFX file
  "time": 15.0,                     // Start time in seconds
  "volume": 0.8                     // Volume 0-1 (optional)
}
```

### Output

```json
{
  "success": true,
  "output_path": "output/music/mixed_final.wav",
  "duration": 30.2,
  "sfx_count": 2,
  "clipping_detected": false
}
```

### Example

```json
// Mix music with additional audio effect files
{
  "music_path": "output/music/spliced.wav",
  "sfx_paths": [
    {"path": "output/sfx/effect1.wav", "time": 20.0, "volume": 0.7},
    {"path": "output/sfx/effect2.wav", "time": 25.0, "volume": 1.0}
  ]
}
```

### Note on Output Filename

The tool always outputs to `mixed_final.wav` by default. This predictable name makes it easy for subsequent tools to find the file.

---

## music_duck_at

Reduces music volume at specific times, typically to make room for dialogue or important SFX.

### Use Cases

- Dialogue moments
- Voiceover narration
- Emphasizing specific effects
- Quiet dramatic moments

### Parameters

```json
{
  "audio_path": "output/music/track.wav",
  "duck_points": [
    {"time": 5.0, "duration": 3.0, "level": 0.3},
    {"time": 20.0, "duration": 2.0, "level": 0.5}
  ],
  "fade_time": 0.2,
  "output_path": "output/music/ducked.wav"
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `audio_path` | string | Yes | Input audio file |
| `duck_points` | array | Yes | Where to reduce volume |
| `fade_time` | number | No | Fade in/out time (default: 0.2s) |
| `output_path` | string | No | Output file path |

### Duck Point Format

```json
{
  "time": 5.0,      // Start of duck (seconds)
  "duration": 3.0,  // How long to duck
  "level": 0.3      // Target volume (0-1, where 0.3 = 30%)
}
```

### Example

```json
// Duck music for dialogue at 5s and 20s
{
  "audio_path": "output/music/mixed_final.wav",
  "duck_points": [
    {"time": 5.0, "duration": 4.0, "level": 0.2},
    {"time": 20.0, "duration": 3.0, "level": 0.3}
  ],
  "fade_time": 0.3
}
```

### Tips

- Use short fade times (0.1-0.3s) for snappy ducking
- Use longer fades (0.5-1.0s) for smooth transitions
- Level of 0.2-0.3 works well for dialogue
- Level of 0.5 keeps music present but subordinate

---

## music_layer_tracks

Blends multiple audio tracks together with volume control.

### Use Cases

- Combining multiple music elements
- Layering atmosphere with music
- Creating complex soundscapes
- Adding ambient beds

### Parameters

```json
{
  "tracks": [
    {"path": "output/music/main.wav", "volume": 1.0},
    {"path": "output/music/ambient.wav", "volume": 0.3, "start": 0.0},
    {"path": "output/sfx/drone.wav", "volume": 0.2, "start": 10.0}
  ],
  "output_path": "output/music/layered.wav"
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `tracks` | array | Yes | Tracks to layer |
| `output_path` | string | No | Output file path |
| `normalize` | boolean | No | Prevent clipping (default: true) |

### Track Entry Format

```json
{
  "path": "output/music/track.wav",  // Path to audio file
  "volume": 0.8,                     // Volume 0-1
  "start": 0.0,                      // Start time offset (optional)
  "end": null                        // End time (optional, uses full track)
}
```

### Example

```json
// Layer main music with ambient atmosphere
{
  "tracks": [
    {"path": "output/music/main_theme.wav", "volume": 1.0},
    {"path": "output/music/rain_ambience.wav", "volume": 0.15},
    {"path": "output/music/tension_layer.wav", "volume": 0.2, "start": 15.0}
  ],
  "normalize": true
}
```

### Normalization

When `normalize: true` (default), the tool prevents clipping by reducing overall volume if the combined tracks exceed maximum levels.

---

## Mixing Workflow

### Basic Workflow

```
1. Edit music (splice, extract)
2. Mix with additional effects (music_mix_sfx)
3. Duck if needed (music_duck_at)
4. Assemble video
```

### Complex Workflow

```
1. Generate/select main music
2. Create ambient layer
3. Layer main + ambient (music_layer_tracks)
4. Add final effects (music_mix_sfx)
5. Duck for dialogue (music_duck_at)
6. Assemble video
```

### Example: Full Mix

```json
// Step 1: Layer with atmosphere
{
  "tool": "music_layer_tracks",
  "tracks": [
    {"path": "output/music/main_track.wav", "volume": 1.0},
    {"path": "output/music/dark_ambient.wav", "volume": 0.2}
  ]
}

// Step 2: Final mix with any additional effects
{
  "tool": "music_mix_sfx",
  "music_path": "output/music/layered.wav",
  "sfx_paths": [
    {"path": "output/sfx/final_impact.wav", "time": 28.0}
  ]
}

// Step 3: Duck for dialogue
{
  "tool": "music_duck_at",
  "audio_path": "output/music/mixed_final.wav",
  "duck_points": [
    {"time": 10.0, "duration": 5.0, "level": 0.3}
  ]
}
```

---

## Tips

### Prevent Clipping

Clipping (audio distortion from exceeding maximum volume) is the enemy:
- Use `normalize: true` when layering
- Keep individual track volumes reasonable (0.7-0.8 for main, 0.2-0.4 for layers)
- Check the `clipping_detected` field in output

### Volume Balance

Typical volume levels:
- Main music: 1.0 (reference level)
- Ambient layers: 0.1-0.3 (subtle support)
- Impact effects: 0.8-1.0 (prominent but not overpowering)
- Transitional effects: 0.5-0.7 (builds without dominating)
- Background layers: 0.1-0.3 (felt more than heard)

### Ducking for Dialogue

When mixing with dialogue:
- Duck to 0.2-0.3 (music barely audible)
- Use 0.2-0.3s fade times
- Start duck slightly before dialogue begins
- End duck slightly after dialogue ends

### File Management

Keep track of your mixing chain:
```
track.wav → spliced.wav → layered.wav → mixed_final.wav
```

Use descriptive names or the default predictable names (`mixed_final.wav`).

---

## Related

- [Music Editing](music-editing.md) - Preparing audio for mixing
- [Glossary](../concepts/glossary.md) - Audio terminology
