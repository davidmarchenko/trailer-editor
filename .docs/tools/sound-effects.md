# Sound Effects Tools

Professional trailer sound design: hits, whooshes, risers, drones, and suckbacks.

## Overview

Sound effects are crucial to trailer impact. These tools generate and mix professional-quality SFX:

| Tool | Purpose |
|------|---------|
| `sfx_add_hit` | Impact/boom sounds for title reveals and action |
| `sfx_add_whoosh` | Transition sounds for fast cuts |
| `sfx_add_suckback` | Reverse suction before big moments |
| `sfx_add_drone` | Sustained tension tones |
| `sfx_add_riser` | Building frequency sweeps |
| `music_mix_sfx` | Mix multiple SFX into a track |
| `music_create_sfx_bed` | Create complete SFX layer |

---

## sfx_add_hit

Generate an impact/boom sound effect.

### Use Cases

- Title reveal impacts
- Action beat punctuation
- Scene transition emphasis
- Climax moments

### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `time` | number | Yes | Timestamp to place hit (seconds) |
| `intensity` | string | No | `light`, `medium`, `heavy` (default: medium) |
| `tone` | string | No | `bright`, `dark`, `neutral` (default: neutral) |
| `duration_ms` | number | No | Hit duration (default: auto) |

### Examples

```python
# Heavy hit for title reveal
await sfx_add_hit(time=55.0, intensity="heavy", tone="dark")

# Light hit for action beat
await sfx_add_hit(time=15.3, intensity="light", tone="bright")

# Standard hit
await sfx_add_hit(time=30.0)
```

### Response Format

```python
{
    "success": True,
    "file_path": "./output/sfx/hit_001.wav",
    "time": 55.0,
    "intensity": "heavy",
    "tone": "dark",
    "duration": 0.8
}
```

---

## sfx_add_whoosh

Generate a transition whoosh sound.

### Use Cases

- Fast cut transitions
- Camera movement emphasis
- Speed/motion feeling
- Scene changes

### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `time` | number | Yes | Timestamp for whoosh center |
| `direction` | string | No | `forward`, `backward`, `both` (default: forward) |
| `speed` | string | No | `slow`, `medium`, `fast` (default: medium) |
| `tone` | string | No | `high`, `low`, `full` (default: full) |

### Examples

```python
# Fast whoosh for quick cut
await sfx_add_whoosh(time=12.5, speed="fast")

# Slow whoosh building to moment
await sfx_add_whoosh(time=25.0, direction="forward", speed="slow")

# Bidirectional whoosh
await sfx_add_whoosh(time=40.0, direction="both")
```

### Response Format

```python
{
    "success": True,
    "file_path": "./output/sfx/whoosh_001.wav",
    "time": 12.5,
    "direction": "forward",
    "speed": "fast",
    "duration": 0.3
}
```

---

## sfx_add_suckback

Generate a reverse suction/vacuum effect.

### Use Cases

- Before title reveal (classic combo: suckback → hit)
- Before big moments
- Energy pull before explosion
- Tension building

### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `end_time` | number | Yes | When suckback peaks (before the hit) |
| `duration_ms` | number | No | Duration in milliseconds (default: 500) |
| `intensity` | string | No | `light`, `medium`, `heavy` (default: medium) |

### Examples

```python
# Suckback before title hit at 55.0s
await sfx_add_suckback(end_time=55.0, duration_ms=800, intensity="heavy")

# Quick suckback before action beat
await sfx_add_suckback(end_time=30.5, duration_ms=300)
```

### Classic Combo

```python
# The classic trailer title reveal:
# 1. Suckback pulling energy in
await sfx_add_suckback(end_time=55.0, duration_ms=800, intensity="heavy")

# 2. Heavy hit releasing that energy
await sfx_add_hit(time=55.0, intensity="heavy", tone="dark")

# Result: That satisfying "whoooosh... BOOM" sound
```

### Response Format

```python
{
    "success": True,
    "file_path": "./output/sfx/suckback_001.wav",
    "end_time": 55.0,
    "start_time": 54.2,  # Calculated from duration
    "intensity": "heavy",
    "duration": 0.8
}
```

---

## sfx_add_drone

Generate a sustained tension drone.

### Use Cases

- Atmospheric tension
- Underlying unease
- Horror/thriller mood
- Scene bridges

### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `start_time` | number | Yes | When drone starts |
| `end_time` | number | Yes | When drone ends |
| `tone` | string | No | `dark`, `bright`, `neutral` (default: dark) |
| `intensity` | string | No | `subtle`, `medium`, `heavy` (default: medium) |
| `fade_in_ms` | number | No | Fade in duration (default: 500) |
| `fade_out_ms` | number | No | Fade out duration (default: 500) |

### Examples

```python
# Dark drone under tense section
await sfx_add_drone(
    start_time=20.0,
    end_time=45.0,
    tone="dark",
    intensity="medium"
)

# Subtle atmospheric drone
await sfx_add_drone(
    start_time=0.0,
    end_time=15.0,
    tone="neutral",
    intensity="subtle",
    fade_in_ms=2000
)
```

### Response Format

```python
{
    "success": True,
    "file_path": "./output/sfx/drone_001.wav",
    "start_time": 20.0,
    "end_time": 45.0,
    "duration": 25.0,
    "tone": "dark"
}
```

---

## sfx_add_riser

Generate a rising tension sweep.

### Use Cases

- Building to climax
- Pre-drop energy
- Anticipation/suspense
- Transition build

### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `start_time` | number | Yes | When riser starts |
| `end_time` | number | Yes | When riser peaks |
| `type` | string | No | `frequency`, `noise`, `tonal` (default: frequency) |
| `intensity` | string | No | `subtle`, `medium`, `intense` (default: medium) |

### Examples

```python
# Building riser to climax
await sfx_add_riser(
    start_time=40.0,
    end_time=50.0,
    type="frequency",
    intensity="intense"
)

# Subtle noise riser
await sfx_add_riser(
    start_time=25.0,
    end_time=30.0,
    type="noise",
    intensity="subtle"
)
```

### Response Format

```python
{
    "success": True,
    "file_path": "./output/sfx/riser_001.wav",
    "start_time": 40.0,
    "end_time": 50.0,
    "duration": 10.0,
    "type": "frequency"
}
```

---

## music_mix_sfx

Mix multiple sound effects into a music track.

### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `audio_path` | string | Yes | Path to music track |
| `effects` | array | Yes | List of effects to mix in |

### Effect Format

```python
{
    "type": "hit" | "whoosh" | "suckback" | "drone" | "riser",
    "time": 55.0,  # or start_time/end_time for ranges
    # Plus type-specific parameters (intensity, tone, etc.)
}
```

### Example

```python
result = await music_mix_sfx(
    audio_path="./output/music/edited_track.mp3",
    effects=[
        # Atmospheric drone in intro
        {"type": "drone", "start_time": 0, "end_time": 15, "intensity": "subtle"},

        # Whooshes on fast cuts
        {"type": "whoosh", "time": 12.5, "speed": "fast"},
        {"type": "whoosh", "time": 18.3, "speed": "fast"},

        # Building riser
        {"type": "riser", "start_time": 45, "end_time": 54.5, "intensity": "intense"},

        # Title reveal combo
        {"type": "suckback", "end_time": 55.0, "intensity": "heavy"},
        {"type": "hit", "time": 55.0, "intensity": "heavy", "tone": "dark"},
    ]
)

print(f"Mixed audio: {result['output_path']}")
```

### Response Format

```python
{
    "success": True,
    "output_path": "./output/music/edited_track_sfx.mp3",
    "effects_applied": 6,
    "duration": 60.0
}
```

---

## music_create_sfx_bed

Create a complete sound effects layer for a trailer.

### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `duration` | number | Yes | Total duration in seconds |
| `events` | array | Yes | List of SFX events with times |
| `output_path` | string | No | Output file path |

### Example

```python
# Create SFX bed matching your shot plan
sfx_bed = await music_create_sfx_bed(
    duration=60.0,
    events=[
        {"type": "drone", "start": 0, "end": 15, "tone": "dark"},
        {"type": "hit", "time": 15.5, "intensity": "light"},
        {"type": "whoosh", "time": 20.3},
        {"type": "whoosh", "time": 25.7},
        {"type": "hit", "time": 30.0, "intensity": "medium"},
        {"type": "riser", "start": 45, "end": 54.5},
        {"type": "suckback", "end": 55.0},
        {"type": "hit", "time": 55.0, "intensity": "heavy"},
    ]
)

# Then layer with music
final_audio = await music_layer_tracks(
    tracks=[
        {"path": music_path, "volume": 1.0},
        {"path": sfx_bed["output_path"], "volume": 0.8},
    ]
)
```

---

## Genre-Specific SFX Guidelines

### Action/Thriller

```python
# Heavy use of hits and whooshes
[
    {"type": "hit", "time": t, "intensity": "medium"} for t in action_beats
] + [
    {"type": "whoosh", "time": t, "speed": "fast"} for t in fast_cuts
] + [
    {"type": "suckback", "end_time": title_time, "intensity": "heavy"},
    {"type": "hit", "time": title_time, "intensity": "heavy", "tone": "dark"},
]
```

### Horror

```python
# Minimal hits, heavy drones, strategic silence
[
    {"type": "drone", "start_time": 0, "end_time": 45, "tone": "dark", "intensity": "subtle"},
    {"type": "riser", "start_time": 50, "end_time": 55, "intensity": "medium"},
    # Single hit for jump scare
    {"type": "hit", "time": 55.0, "intensity": "heavy"},
]
```

### Drama

```python
# Subtle, emotional
[
    {"type": "drone", "start_time": 20, "end_time": 40, "tone": "neutral", "intensity": "subtle"},
    {"type": "riser", "start_time": 50, "end_time": 58, "type": "tonal", "intensity": "medium"},
    {"type": "hit", "time": 58.0, "intensity": "medium", "tone": "bright"},
]
```

---

## Best Practices

### Timing

- Place hits exactly on beat/downbeat
- Whooshes should center on the cut point
- Suckbacks end exactly when the hit lands
- Risers build to (not through) the climax

### Layering

- Don't over-layer - 2-3 simultaneous elements max
- Drones are background, hits are foreground
- Balance SFX volume against music (typically 60-80%)

### The Title Reveal

The classic formula:
1. **Riser** building 5-10s before title
2. **Suckback** 0.5-1s before title
3. **Heavy hit** exactly on title appearance
4. **Brief silence** or decay

```python
title_time = 55.0

await music_mix_sfx(
    audio_path=music,
    effects=[
        {"type": "riser", "start_time": 45, "end_time": title_time - 0.5},
        {"type": "suckback", "end_time": title_time, "duration_ms": 800},
        {"type": "hit", "time": title_time, "intensity": "heavy", "tone": "dark"},
    ]
)
```
