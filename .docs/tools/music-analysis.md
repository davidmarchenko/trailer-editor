# MusicAnalysisService

Analyze audio for beats, tempo, energy, and structure.

## Purpose

Extract musical information from audio files to inform editing decisions:
- **Beats**: Where to place cuts
- **Energy curve**: How intense is each moment
- **Segments**: Structural sections (intro, build, climax, etc.)
- **Tempo**: Calculate timing intervals

## When to Use

- Before editing: understand the source material
- After editing: get precise beat positions for cuts
- Planning visuals: match intensity to energy curve

---

## Basic Usage

```python
from video_editor.services import MusicAnalysisService

analyzer = MusicAnalysisService()
await analyzer.connect()

analysis = await analyzer.analyze("track.mp3")

print(f"Duration: {analysis.duration:.1f}s")
print(f"Tempo: {analysis.tempo:.1f} BPM")
print(f"Beats detected: {len(analysis.beats)}")
print(f"Segments: {len(analysis.segments)}")

await analyzer.close()
```

---

## MusicAnalysis Output

```python
@dataclass
class MusicAnalysis:
    duration: float              # Total length in seconds
    tempo: float                 # BPM (beats per minute)
    time_signature: tuple[int, int]  # e.g., (4, 4)
    key: str | None              # e.g., "C major" (if detected)

    beats: list[Beat]            # All detected beats
    downbeats: list[float]       # Strong beats (beat 1 of measure)
    segments: list[MusicSegment] # Structural sections
    energy_curve: list[tuple[float, float]]  # (timestamp, energy)
    cut_points: list[float]      # Recommended edit points
```

---

## Querying the Analysis

### Get energy at any timestamp

```python
energy = analysis.get_energy_at(15.0)  # Returns 0.0-1.0
```

Energy levels:
| Range | Meaning | Typical Section |
|-------|---------|-----------------|
| 0.0-0.3 | Low/quiet | Intro, outro |
| 0.3-0.6 | Medium/building | Build sections |
| 0.6-0.8 | High/intense | Pre-climax |
| 0.8-1.0 | Peak | Climax |

### Get segment at timestamp

```python
segment = analysis.get_segment_at(25.0)
if segment:
    print(f"Currently in: {segment.name}")  # e.g., "build"
    print(f"Section energy: {segment.avg_energy}")
```

### Get beats in a range

```python
beats = analysis.get_beats_in_range(10.0, 20.0)
for beat in beats:
    print(f"Beat at {beat.timestamp:.2f}s, strength={beat.strength:.2f}")
```

### Find nearest cut point

```python
# Snap a desired cut time to the nearest recommended point
cut_time = analysis.find_nearest_cut_point(15.0, tolerance=0.5)
```

---

## Understanding Segments

Segments represent structural sections:

```python
@dataclass
class MusicSegment:
    name: str           # "intro", "build", "climax", "outro"
    start_time: float   # seconds
    end_time: float     # seconds
    avg_energy: float   # average intensity (0.0-1.0)
```

**Example output:**
```
intro:  0.0-15.0s,  energy=0.25
build:  15.0-45.0s, energy=0.55
climax: 45.0-75.0s, energy=0.85
outro:  75.0-90.0s, energy=0.30
```

Use segments to:
- Find the best intro section to extract
- Locate the climax for the trailer's peak
- Match visual intensity to music intensity

---

## Understanding Beats

```python
@dataclass
class Beat:
    timestamp: float    # When the beat occurs (seconds)
    strength: float     # How strong (0.0-1.0)
    is_downbeat: bool   # True if beat 1 of measure
```

**Downbeats** (beat 1) are best for major cuts—they feel natural.

**Regular beats** work for subtle transitions or rapid cutting sequences.

---

## Practical Example: Planning Cuts

```python
analysis = await analyzer.analyze("edited_trailer.wav")

# Strategy: Cut on downbeats in quiet sections, more frequent in climax
cuts = []

for segment in analysis.segments:
    energy = segment.avg_energy

    if energy < 0.4:
        # Low energy: cut on downbeats only (every 4 beats)
        cuts.extend(analysis.get_downbeats_in_range(
            segment.start_time, segment.end_time
        ))
    elif energy < 0.7:
        # Medium energy: cut on every other beat
        beats = analysis.get_beats_in_range(segment.start_time, segment.end_time)
        cuts.extend([b.timestamp for i, b in enumerate(beats) if i % 2 == 0])
    else:
        # High energy: cut on every beat
        beats = analysis.get_beats_in_range(segment.start_time, segment.end_time)
        cuts.extend([b.timestamp for b in beats])

print(f"Planned {len(cuts)} cuts")
```

---

## Beat Detection Notes

Beat detection works best on:
- Music with clear rhythm (drums, percussion)
- Consistent tempo sections

Beat detection may be sparse for:
- Atmospheric/ambient sections
- Rubato (free tempo) passages
- Very quiet intros

**Fallback strategy**: If few beats detected, calculate from tempo:
```python
if len(analysis.beats) < 10:
    # Generate synthetic beats from tempo
    beat_interval = 60.0 / analysis.tempo
    beats = [i * beat_interval for i in range(int(analysis.duration / beat_interval))]
```

---

## Analysis Backends

The service tries multiple backends:

| Backend | Quality | Speed | Requires |
|---------|---------|-------|----------|
| Essentia | Best | Slower | `pip install essentia` |
| Librosa | Good | Fast | `pip install librosa` (included) |

Librosa is included by default. For better analysis, install Essentia.

---

## Error Handling

| Error | Cause | Recovery |
|-------|-------|----------|
| "File not found" | Invalid path | Check file exists |
| "Could not decode" | Unsupported format | Convert to WAV/MP3 first |
| Empty beats list | Very quiet/ambient audio | Use tempo-based fallback |

---

## Related Tools

- **MusicGenerationService**: Generate the track to analyze
- **MusicEditor**: Edit based on analysis findings
- **AudioMixer**: Use energy curve for volume automation
