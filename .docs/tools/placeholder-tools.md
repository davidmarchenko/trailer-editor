# Placeholder Tools

Generate colored video clips with labels for preview/animatic mode.

## Overview

Placeholder tools create simple video clips with:
- Solid color background (from mood-based palettes)
- Text label overlay describing the shot
- Exact duration specified

These are used in **preview mode** (`--preview`) to quickly test trailer structure without waiting for real footage generation.

| Tool | Purpose |
|------|---------|
| `placeholder_generate` | Create a single placeholder clip |
| `placeholder_generate_batch` | Create multiple clips at once (faster) |

---

## placeholder_generate

Generate a single placeholder video clip.

### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `label` | string | Yes | Text label describing the shot |
| `duration` | number | Yes | Duration in seconds |
| `color` | string | No | Hex color (e.g., `#FF0000`). Auto-selected from palette if not specified. |

### Examples

```python
# Shot placeholder with auto-color
await placeholder_generate(
    label="WIDE: City skyline at night",
    duration=3.5
)

# Title card (black background)
await placeholder_generate(
    label="THE HEIST",
    duration=7.0,
    color="#000000"
)

# Black screen for dramatic pause
await placeholder_generate(
    label="BLACK",
    duration=1.5,
    color="#000000"
)
```

### Response Format

```python
{
    "success": True,
    "file_path": "./output/clips/placeholder_001.mp4",
    "label": "WIDE: City skyline at night",
    "duration": 3.5,
    "color": "#1a1a2e"
}
```

---

## placeholder_generate_batch

Generate multiple placeholder clips efficiently.

### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `shots` | array | Yes | List of shot specifications |

Each shot in the array:

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `label` | string | Yes | Shot description |
| `duration` | number | Yes | Duration in seconds |
| `color` | string | No | Hex color (auto-assigned if not specified) |

### Example

```python
result = await placeholder_generate_batch(
    shots=[
        {"label": "WIDE: Storm clouds gather", "duration": 3.902},
        {"label": "CLOSE: Hero's face", "duration": 1.951},
        {"label": "ACTION: Car chase", "duration": 2.347},
        {"label": "BLACK", "duration": 1.5, "color": "#000000"},
        {"label": "TITLE: THE HEIST", "duration": 7.0, "color": "#000000"},
        {"label": "COMING SOON", "duration": 4.0, "color": "#000000"},
    ]
)
```

### Response Format

```python
{
    "success": True,
    "clip_count": 6,
    "file_paths": [
        "./output/clips/placeholder_001.mp4",
        "./output/clips/placeholder_002.mp4",
        # ...
    ],
    "total_duration": 20.7
}
```

---

## Color Palettes

When no color is specified, colors are automatically selected from mood-based palettes.

### Available Palettes

| Mood | Colors |
|------|--------|
| **Epic** | Deep blues, purples, dark reds |
| **Tense** | Grays, muted teals, dark greens |
| **Melancholic** | Blues, cool grays, muted purples |
| **Uplifting** | Warm oranges, golds, soft yellows |
| **Dark** | Near-blacks, deep reds, dark grays |
| **Mysterious** | Deep purples, teals, midnight blues |

Colors cycle through the palette as clips are generated, giving visual variety while maintaining mood cohesion.

---

## Label Conventions

Use descriptive labels that convey shot type and content:

### Shot Type Prefixes

| Prefix | Usage |
|--------|-------|
| `WIDE:` | Establishing shots, landscapes |
| `CLOSE:` | Character close-ups, details |
| `ACTION:` | Dynamic movement, chase, fight |
| `REVEAL:` | Important reveal moments |
| `POV:` | Point-of-view shots |
| `AERIAL:` | Drone/helicopter shots |

### Special Labels

| Label | Purpose | Color |
|-------|---------|-------|
| `BLACK` | Dramatic pause | `#000000` |
| `TITLE: [Name]` | Movie title | `#000000` |
| `COMING SOON` | Release info | `#000000` |
| `[DATE]` | Release date | `#000000` |

### Examples

```python
# Good labels (specific, visual)
"WIDE: City skyline at night, lights twinkling"
"CLOSE: Hero's eyes, reflection of fire"
"ACTION: Car flips through intersection"
"REVEAL: Villain steps from shadows"

# Bad labels (vague, generic)
"Shot 1"
"Action scene"
"Character"
"Additional footage"
```

---

## Best Practices

### Preview Workflow

1. **Plan shots with exact beat times**
   ```python
   analysis = await music_analyze(track_path)
   beats = analysis.beats
   ```

2. **Validate plan before generating**
   ```python
   result = await validate_plan(
       target_duration=60,
       music_duration=spliced_duration,
       shots=planned_shots
   )
   ```

3. **Generate all placeholders at once**
   ```python
   clips = await placeholder_generate_batch(shots=planned_shots)
   ```

4. **Assemble with music**
   ```python
   trailer = await video_assemble(
       clips=clips["file_paths"],
       audio_path=mixed_audio_path,
       output_path="./output/preview_trailer.mp4"
   )
   ```

5. **Review timing and pacing**
   - Watch the preview
   - Adjust shot durations
   - Re-generate if needed

### When to Use Preview Mode

- **Iterating on structure** - Quickly test different shot arrangements
- **Testing music sync** - Verify beats align with cuts
- **Client previews** - Show timing before investing in real footage
- **Learning** - Understand trailer structure without API costs

### Performance

- Batch generation is **much faster** than individual calls
- Use `placeholder_generate_batch` whenever possible
- Clips are generated at 1920x1080 by default

---

## CLI Usage

Enable preview mode with the `--preview` flag:

```bash
# Generate trailer with placeholder clips
./run.sh --preview "A thriller about a heist gone wrong"

# With specific mood for color palette
./run.sh --preview --mood tense "Horror movie trailer"
```

This tells the agent to use placeholder tools instead of Content Agent for footage.
