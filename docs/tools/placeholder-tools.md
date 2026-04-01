# Placeholder Tools

Placeholder tools generate colored video clips with text labels for preview mode.

## Overview

| Tool | Purpose | When to Use |
|------|---------|-------------|
| `placeholder_generate` | Create single clip | One-off clip needs |
| `placeholder_generate_batch` | Create multiple clips | Full trailer preview |

## placeholder_generate

Creates a single placeholder video clip.

### Parameters

```json
{
  "description": "Wide establishing shot of city skyline at night",
  "duration": 3.5,
  "color": "blue",
  "output_path": "output/clips/shot_01.mp4"
}
```

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `description` | string | Yes | - | Text shown on clip |
| `duration` | number | Yes | - | Duration in seconds |
| `color` | string | No | auto | Background color |
| `output_path` | string | No | auto | Output file path |
| `resolution` | string | No | `"1920x1080"` | Video resolution |
| `fps` | number | No | `24` | Frame rate |

### Color Options

| Color | Use For |
|-------|---------|
| `blue` | Establishing shots, wide angles |
| `green` | Character shots, medium angles |
| `red` | Action, intense moments |
| `purple` | Emotional, dramatic shots |
| `orange` | Transitions, movement |
| `yellow` | Bright, happy scenes |
| `gray` | Title cards, text |
| `black` | Silence, darkness |
| `auto` | Automatically chosen based on description |

### Output

```json
{
  "success": true,
  "output_path": "output/clips/shot_01.mp4",
  "duration": 3.5,
  "resolution": "1920x1080",
  "description": "Wide establishing shot of city skyline at night"
}
```

### Example

```json
{
  "tool": "placeholder_generate",
  "description": "TITLE: THE AWAKENING",
  "duration": 4.0,
  "color": "gray"
}
```

---

## placeholder_generate_batch

Creates multiple placeholder clips at once.

### Parameters

```json
{
  "descriptions": [
    "Wide shot - city skyline at sunset",
    "Medium - hero walking through crowd",
    "Close-up - determined expression",
    "Action - car chase begins",
    "TITLE: THE CHASE"
  ],
  "durations": [3.0, 2.5, 2.0, 4.0, 3.5],
  "output_dir": "output/clips",
  "resolution": "1920x1080"
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `descriptions` | array | Yes | Text for each clip |
| `durations` | array | Yes | Duration for each clip |
| `output_dir` | string | No | Directory for clips |
| `colors` | array | No | Color for each clip (or auto) |
| `resolution` | string | No | Video resolution |
| `fps` | number | No | Frame rate |

### Output

```json
{
  "success": true,
  "clips": [
    {
      "path": "output/clips/shot_01.mp4",
      "description": "Wide shot - city skyline at sunset",
      "duration": 3.0
    },
    {
      "path": "output/clips/shot_02.mp4",
      "description": "Medium - hero walking through crowd",
      "duration": 2.5
    }
  ],
  "total_clips": 5,
  "total_duration": 15.0
}
```

### Example: From Cut Points

```json
// Given cut points: [0.0, 3.0, 5.5, 7.5, 11.5, 15.0]
// Calculate durations: [3.0, 2.5, 2.0, 4.0, 3.5]

{
  "tool": "placeholder_generate_batch",
  "descriptions": [
    "Establishing shot",
    "Character intro",
    "Rising tension",
    "Climax moment",
    "Title card"
  ],
  "durations": [3.0, 2.5, 2.0, 4.0, 3.5]
}
```

---

## Automatic Color Selection

When `color` is not specified or set to `"auto"`, colors are chosen based on keywords in the description:

| Keywords | Color |
|----------|-------|
| wide, establishing, skyline, landscape | Blue |
| character, hero, person, close-up | Green |
| action, chase, fight, explosion | Red |
| emotional, dramatic, sad, love | Purple |
| transition, movement, travel | Orange |
| title, text, logo, card | Gray |
| dark, night, shadow | Black |
| bright, happy, comedy | Yellow |

### Example

```json
// Auto-color based on descriptions
{
  "descriptions": [
    "Wide establishing shot",      // → Blue
    "Hero close-up",               // → Green
    "Action sequence - chase",     // → Red
    "TITLE: MOVIE NAME"            // → Gray
  ],
  "durations": [3, 2, 4, 3]
  // colors not specified - will be auto-selected
}
```

---

## Resolution Options

| Resolution | Aspect | Use Case |
|------------|--------|----------|
| `1920x1080` | 16:9 | Standard HD (default) |
| `3840x2160` | 16:9 | 4K |
| `1080x1920` | 9:16 | Vertical/mobile |
| `1080x1080` | 1:1 | Square/Instagram |
| `1280x720` | 16:9 | Lower res HD |

---

## Workflow Integration

### Typical Workflow

```
1. music_analyze      → Understand track structure
2. music_get_cuts     → Get cut points
3. (Plan shot descriptions based on timing)
4. placeholder_generate_batch → Create clips
5. video_assemble     → Build trailer
```

### Example: Full Flow

```json
// Step 1: Get cut points
{
  "tool": "music_get_cuts",
  "audio_path": "output/music/track.wav",
  "strategy": "narrative"
}
// Returns: cut_points at [0, 3, 6, 10, 15, 20, 25, 30]

// Step 2: Calculate durations
// [3, 3, 4, 5, 5, 5, 5] seconds

// Step 3: Plan descriptions based on trailer brief
// Brief: "Psychological thriller about isolation"

// Step 4: Generate placeholders
{
  "tool": "placeholder_generate_batch",
  "descriptions": [
    "Isolated house in remote location",
    "Protagonist looking out window",
    "Empty rooms, echoing footsteps",
    "Shadow glimpsed in mirror",
    "Running through dark hallway",
    "Trapped - door won't open",
    "TITLE: THE ISOLATION"
  ],
  "durations": [3, 3, 4, 5, 5, 5, 5]
}

// Step 5: Assemble
{
  "tool": "video_assemble",
  "clips": [...],  // From batch output
  "audio_path": "output/music/mixed_final.wav"
}
```

---

## Clip Naming Convention

Batch generation creates files with sequential naming:

```
output/clips/
├── shot_01.mp4
├── shot_02.mp4
├── shot_03.mp4
└── ...
```

This predictable naming makes assembly straightforward.

---

## Automatic Cleanup

After successful trailer creation, placeholder clips are automatically deleted:

```python
# In agent core, after successful assembly:
if brief.preview_mode:
    self._cleanup_preview_clips(brief)
```

This saves disk space since the clips are embedded in the final trailer.

---

## Tips

### Descriptive Labels

Use descriptions that clearly convey the intended shot:

```json
// Good - clear and visual
"Wide aerial shot of mountain range at dawn"

// Less helpful - too vague
"Scene 1"
```

### Match Energy to Timing

Place high-energy descriptions at cut points where music is intense:

```json
{
  "descriptions": [
    "Quiet - establishing atmosphere",    // 0-3s (intro)
    "Building tension - shadows move",    // 3-6s (build)
    "ACTION - explosion and chase",       // 6-10s (climax)
    "TITLE CARD"                          // 10-15s (resolution)
  ]
}
```

### Test Timing First

Create placeholders to validate timing before generating real footage:

```bash
./run.sh --preview "Your prompt"
# Watch the placeholder trailer
# Adjust if timing feels off
# Then generate real footage
```

---

## Related

- [Preview Mode Guide](../guides/preview-mode.md) - Using preview mode
- [Video Assembly](video-assembly.md) - Assembling clips
- [Cut Point Tools](cut-point-tools.md) - Getting timing from music
