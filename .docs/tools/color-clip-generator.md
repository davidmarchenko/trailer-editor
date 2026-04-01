# ColorClipGenerator

Generate solid color video clips as visual placeholders.

## Purpose

Create placeholder video clips for trailer prototyping:
- Test timing and pacing before real footage exists
- Visualize energy with color intensity
- Rapid iteration on edit structure

## When to Use

- Prototyping a trailer before footage is available
- Testing music-to-visual timing
- Creating color-coded segment previews
- Placeholder for scenes not yet generated

---

## Basic Usage

```python
from video_editor.services import ColorClipGenerator, ColorClip

generator = ColorClipGenerator(output_dir="./output/clips")
await generator.connect()

# Generate a single clip
path = await generator.generate(
    ColorClip(
        color="#1a1a2e",      # Dark blue
        duration=5.0,         # 5 seconds
        width=1920,
        height=1080,
        label="INTRO",        # Optional text overlay
    )
)

await generator.close()
```

---

## ColorClip Parameters

```python
@dataclass
class ColorClip:
    color: str           # Hex color (e.g., "#ff0000") or name
    duration: float      # Duration in seconds
    width: int = 1920    # Video width
    height: int = 1080   # Video height
    fps: int = 30        # Frame rate
    label: str = ""      # Optional text overlay
```

---

## Batch Generation

Generate multiple clips efficiently:

```python
clips = [
    ColorClip(color="#0d0d0d", duration=8.0, label="INTRO"),
    ColorClip(color="#1a1a1a", duration=6.0, label="BUILD"),
    ColorClip(color="#4a0000", duration=10.0, label="CLIMAX"),
    ColorClip(color="#1a1a1a", duration=6.0, label="OUTRO"),
]

paths = await generator.generate_batch(clips)
# Returns list of file paths
```

---

## Mood-Based Palettes

Get color palettes that match trailer moods:

```python
from video_editor.services import get_palette_for_mood, TRAILER_PALETTES

# Get palette for a mood
palette = get_palette_for_mood("epic")
# Returns: ["#1a1a2e", "#16213e", "#0f3460", "#e94560", "#ff6b6b"]

# Available palettes
print(TRAILER_PALETTES.keys())
# epic, horror, romantic, action, mystery, comedy, drama, sci_fi
```

### Palette Reference

| Mood | Colors | Character |
|------|--------|-----------|
| `epic` | Deep blues → red accents | Bold, heroic |
| `horror` | Blacks → blood reds | Dark, threatening |
| `romantic` | Soft pinks, warm tones | Warm, inviting |
| `action` | Oranges, blacks | High energy |
| `mystery` | Purple, deep blue | Mysterious |
| `comedy` | Bright, saturated | Fun, light |
| `drama` | Earth tones, grays | Grounded, serious |
| `sci_fi` | Cyan, electric blue | Futuristic |

---

## Energy-Based Color Selection

Map energy levels to colors for visual intensity:

```python
def color_for_energy(energy: float, palette: list[str]) -> str:
    """Select color based on energy (0.0-1.0)."""
    index = int(energy * (len(palette) - 1))
    return palette[index]

# Example: darker colors for low energy, intense for high
palette = get_palette_for_mood("horror")
# ["#0d0d0d", "#1a1a1a", "#2d0000", "#4a0000", "#8b0000"]

color = color_for_energy(0.2, palette)  # → "#1a1a1a" (dark)
color = color_for_energy(0.9, palette)  # → "#8b0000" (blood red)
```

---

## Complete Example: Energy-Synced Clips

```python
from video_editor.services import (
    ColorClipGenerator, ColorClip, MusicAnalysisService, get_palette_for_mood
)

# 1. Analyze music
analysis = await analyzer.analyze("edited_trailer.wav")

# 2. Get palette for mood
palette = get_palette_for_mood("horror")

# 3. Create clips based on segments and energy
clips = []
for segment in analysis.segments:
    energy = segment.avg_energy
    color_idx = int(energy * (len(palette) - 1))

    clips.append(ColorClip(
        color=palette[color_idx],
        duration=segment.duration,
        label=segment.name.upper(),
    ))

# 4. Generate all clips
paths = await generator.generate_batch(clips)
```

---

## Advanced: Beat-Synced Rapid Cuts

Create clips that change on every beat:

```python
# Get all beats
cuts = [0.0] + [b.timestamp for b in analysis.beats] + [analysis.duration]

clips = []
for i in range(len(cuts) - 1):
    start, end = cuts[i], cuts[i + 1]
    duration = end - start

    if duration < 0.3:  # Skip very short clips
        continue

    energy = analysis.get_energy_at(start)
    color_idx = int(energy * (len(palette) - 1))
    # Add variation
    color_idx = (color_idx + i) % len(palette)

    clips.append(ColorClip(
        color=palette[color_idx],
        duration=duration,
    ))

paths = await generator.generate_batch(clips)
```

---

## Output Format

Generated clips are:
- MP4 format with H.264 codec
- Specified resolution (default 1920x1080)
- Specified frame rate (default 30fps)
- Silent (no audio track)

---

## Error Handling

| Error | Cause | Recovery |
|-------|-------|----------|
| "FFmpeg not found" | FFmpeg not installed | Install FFmpeg |
| "Invalid color" | Bad hex format | Use "#RRGGBB" format |
| "Invalid duration" | Duration <= 0 | Use positive duration |

---

## Related Tools

- **MusicAnalysisService**: Get energy/segments for color mapping
- **AssemblyService**: Combine clips into final video
- **ContentAgentManager**: Generate real footage (when available)
