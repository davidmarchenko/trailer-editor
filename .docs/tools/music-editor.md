# MusicEditor

Creative audio editing for crafting trailer soundtracks from longer source material.

## Purpose

Transform longer music tracks (90-120s) into trailer-length edits (30-60s) by extracting and splicing the best sections. This is how real trailers are made—music is edited to serve the story, not generated to exact length.

## When to Use

- You have a 2+ minute track and need a 30-second edit
- You want to combine the intro from one section with the climax from another
- A section is almost right but needs to be 2 seconds longer
- You need a tension riser before a drop
- You want silence/pause for dramatic effect

## When NOT to Use

- For volume changes → use `AudioMixer`
- For beat detection → use `MusicAnalysisService`
- For generating new music → use `MusicGenerationService`

---

## Methods

### extract_section()

Pull a time range from an audio file.

```python
path = await editor.extract_section(
    source_path="track.mp3",
    start_time=45.0,      # seconds
    end_time=60.0,        # seconds
    fade_in=0.5,          # optional: fade in duration
    fade_out=1.0,         # optional: fade out duration
    output_path=None,     # optional: auto-generated if omitted
)
```

**Parameters:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| `source_path` | str | yes | Path to source audio file |
| `start_time` | float | yes | Start time in seconds |
| `end_time` | float | yes | End time in seconds |
| `fade_in` | float | no | Fade in duration (default: 0) |
| `fade_out` | float | no | Fade out duration (default: 0) |
| `output_path` | str | no | Output path (auto-generated if omitted) |

**Returns:** Path to extracted audio file (WAV format)

**Example - Extract the climax section:**
```python
# After analyzing, you found the climax is at 80-95 seconds
climax = await editor.extract_section(
    source_path="full_track.mp3",
    start_time=80.0,
    end_time=95.0,
    fade_in=0.3,  # smooth entry
)
```

---

### splice()

Combine multiple sections with crossfades.

```python
from video_editor.services import AudioSection, SpliceSpec

spec = SpliceSpec(
    sections=[
        AudioSection(source_path="track.mp3", start_time=0, end_time=8, label="intro"),
        AudioSection(source_path="track.mp3", start_time=45, end_time=55, label="build"),
        AudioSection(source_path="track.mp3", start_time=80, end_time=95, label="climax"),
        AudioSection(source_path="track.mp3", start_time=110, end_time=118, label="outro"),
    ],
    crossfade_duration=0.5,  # seconds of overlap between sections
)

path = await editor.splice(spec, output_path="edited_trailer.wav")
```

**SpliceSpec fields:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| `sections` | list[AudioSection] | yes | Sections to splice in order |
| `crossfade_duration` | float | no | Crossfade overlap (default: 0.5s) |
| `output_format` | str | no | Output format (default: "wav") |

**AudioSection fields:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| `source_path` | str | yes | Path to source audio |
| `start_time` | float | yes | Start time in source |
| `end_time` | float | yes | End time in source |
| `label` | str | no | Optional label (e.g., "intro") |

**Returns:** Path to spliced audio file

**Note:** Total duration = sum of section durations - (crossfade × num_transitions)

---

### time_stretch()

Fit audio to exact duration without changing pitch.

```python
path = await editor.time_stretch(
    source_path="section.wav",
    target_duration=8.0,    # desired length in seconds
    preserve_pitch=True,    # keep original pitch (default)
)
```

**Parameters:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| `source_path` | str | yes | Path to source audio |
| `target_duration` | float | yes | Desired duration in seconds |
| `preserve_pitch` | bool | no | Keep pitch unchanged (default: True) |
| `output_path` | str | no | Output path (auto-generated if omitted) |

**Returns:** Path to stretched audio file

**Use cases:**
- A 7-second section needs to fit an 8-second slot
- Sync a section to exact beat timing
- Subtle tempo adjustment (±20% sounds natural, more may sound artificial)

---

### add_riser()

Generate a tension-building frequency sweep.

```python
path = await editor.add_riser(
    duration=3.0,           # seconds
    start_freq=100,         # Hz (default: 100)
    end_freq=2000,          # Hz (default: 2000)
)
```

**Parameters:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| `duration` | float | yes | Riser duration in seconds |
| `start_freq` | float | no | Starting frequency Hz (default: 100) |
| `end_freq` | float | no | Ending frequency Hz (default: 2000) |
| `output_path` | str | no | Output path (auto-generated if omitted) |

**Returns:** Path to riser audio file

**Common pattern:** Add riser before a climax drop
```python
# Create sections with a riser before the drop
spec = SpliceSpec(sections=[
    AudioSection("track.mp3", 0, 20, "build"),
    AudioSection(riser_path, 0, 3, "riser"),  # add tension
    AudioSection("track.mp3", 80, 95, "drop"),
])
```

---

### add_silence()

Generate silent audio for pauses.

```python
path = await editor.add_silence(
    duration=1.5,           # seconds
    sample_rate=44100,      # Hz (default)
)
```

**Use cases:**
- Dramatic pause before reveal
- Clean separation between sections
- Padding for timing alignment

---

## Complete Example: Creating a Trailer Edit

```python
from video_editor.services import (
    MusicEditor, MusicAnalysisService,
    AudioSection, SpliceSpec
)

# 1. Analyze the full track
analysis = await analyzer.analyze("full_track_120s.mp3")

# 2. Study the energy curve and segments
for seg in analysis.segments:
    print(f"{seg.name}: {seg.start_time:.1f}-{seg.end_time:.1f}s, energy={seg.avg_energy:.2f}")

# Output:
# intro: 0.0-15.0s, energy=0.25
# build: 15.0-45.0s, energy=0.55
# climax: 45.0-90.0s, energy=0.85
# outro: 90.0-120.0s, energy=0.30

# 3. Make creative decisions
# "I want: atmospheric intro, quick build, explosive climax, short resolve"

# 4. Splice your chosen sections
spec = SpliceSpec(
    sections=[
        AudioSection("full_track_120s.mp3", 0, 8, "intro"),      # 8s of intro
        AudioSection("full_track_120s.mp3", 30, 42, "build"),    # 12s of build
        AudioSection("full_track_120s.mp3", 50, 58, "climax"),   # 8s of climax peak
        AudioSection("full_track_120s.mp3", 115, 120, "outro"),  # 5s of outro
    ],
    crossfade_duration=0.5,
)

edited_path = await editor.splice(spec)
# Result: ~31.5s trailer edit (33s - 1.5s crossfades)

# 5. Analyze the edited version for precise beat cutting
edited_analysis = await analyzer.analyze(edited_path)
```

---

## Error Handling

| Error | Cause | Recovery |
|-------|-------|----------|
| "Extract failed" | Invalid time range | Check source duration first |
| "Splice failed" | Incompatible audio formats | Ensure all sections are same sample rate |
| "Time stretch failed" | Extreme stretch ratio | Keep ratio between 0.5x and 2x |

---

## Related Tools

- **MusicAnalysisService**: Analyze before editing to find good sections
- **AudioMixer**: Apply volume automation and effects after editing
- **MusicGenerationService**: Generate the source track to edit
