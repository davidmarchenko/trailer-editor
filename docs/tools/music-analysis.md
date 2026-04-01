# Music Analysis Tools

Music analysis tools extract information from audio files: tempo, beats, structure, energy, and more. This information drives editing decisions.

## Overview

| Tool | Purpose | Key Output |
|------|---------|------------|
| `music_analyze` | Full analysis | Tempo, beats, sections, energy |
| `music_get_beat_times` | Beat timestamps | Array of exact beat times |
| `music_get_phrases` | Phrase boundaries | Musical phrase start/end times |
| `music_detect_vocals` | Find vocals | Vocal activity regions |
| `music_find_similar` | Similar sections | Matching audio regions |
| `music_detect_impacts` | Impact moments | High-energy points |
| `music_detect_builds` | Energy changes | Build-ups and drops |
| `music_get_dynamics` | Loudness curve | Volume over time |
| `music_get_mood` | Emotional analysis | Mood characteristics |
| `music_detect_onsets` | Note starts | Individual sound onsets |
| `music_detect_accents` | Emphasized beats | Accented moments |
| `music_detect_rhythm_changes` | Tempo shifts | Rhythm pattern changes |

## music_analyze

The primary analysis tool. Run this first on any audio file.

### Parameters

```json
{
  "audio_path": "output/music/track.wav"
}
```

### Output

```json
{
  "success": true,
  "tempo": 120.5,
  "beat_count": 60,
  "downbeat_count": 15,
  "duration": 30.2,
  "time_signature": "4/4",
  "key": "C minor",
  "segments": [
    {"start": 0.0, "end": 8.0, "label": "intro"},
    {"start": 8.0, "end": 20.0, "label": "build"},
    {"start": 20.0, "end": 28.0, "label": "climax"},
    {"start": 28.0, "end": 30.2, "label": "outro"}
  ],
  "energy_curve": [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.85, 0.95, 0.8, 0.4]
}
```

### Understanding Segments

Segments identify structural sections:

| Label | Description |
|-------|-------------|
| `intro` | Opening, usually quiet |
| `verse` | Main melodic content |
| `chorus` | Repeated, often higher energy |
| `build` | Rising energy section |
| `climax` | Peak intensity |
| `drop` | Release after climax |
| `outro` | Ending, often fading |

### Energy Curve

The energy curve is an array of values (0-1) representing intensity over time. Use this to:
- Match visual intensity to music
- Find the climax (highest value)
- Identify quiet sections for dialogue

---

## music_get_beat_times

Get precise timestamps of all beats.

### Parameters

```json
{
  "audio_path": "output/music/track.wav",
  "beat_type": "all"
}
```

| Parameter | Type | Options | Description |
|-----------|------|---------|-------------|
| `audio_path` | string | - | Audio file |
| `beat_type` | string | `"all"`, `"downbeats"` | Which beats |

### Output

```json
{
  "success": true,
  "tempo": 120.5,
  "beats": [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, ...],
  "downbeats": [0.0, 2.0, 4.0, 6.0, ...]
}
```

### Use Cases

- Precise cut point calculation
- Verifying beat detection accuracy
- Manual cut point selection

---

## music_get_phrases

Find musical phrase boundaries—natural "breathing points" in the music.

### Parameters

```json
{
  "audio_path": "output/music/track.wav"
}
```

### Output

```json
{
  "success": true,
  "phrases": [
    {"start": 0.0, "end": 8.0},
    {"start": 8.0, "end": 16.0},
    {"start": 16.0, "end": 24.0},
    {"start": 24.0, "end": 30.0}
  ]
}
```

### Use Cases

- Major scene changes at phrase boundaries
- Splice points that sound natural
- Understanding musical structure

---

## music_detect_builds

Find sections where energy is increasing (build-ups) or releasing (drops).

### Parameters

```json
{
  "audio_path": "output/music/track.wav",
  "sensitivity": 0.5
}
```

### Output

```json
{
  "success": true,
  "builds": [
    {
      "start": 8.0,
      "end": 20.0,
      "peak": 20.0,
      "intensity": 0.85
    }
  ],
  "drops": [
    {
      "time": 20.0,
      "intensity": 0.9
    }
  ]
}
```

### Use Cases

- Accelerate cuts during builds
- Place climactic visuals at drops
- Match visual energy to musical energy

---

## music_detect_impacts

Find high-energy impact moments—natural points for visual punctuation.

### Parameters

```json
{
  "audio_path": "output/music/track.wav",
  "threshold": 0.7
}
```

### Output

```json
{
  "success": true,
  "impacts": [
    {"time": 15.5, "strength": 0.95},
    {"time": 25.0, "strength": 0.88}
  ]
}
```

### Use Cases

- Place title cards at impacts
- Sync visual hits with musical hits
- Find natural punctuation points

---

## music_detect_vocals

Identify regions with vocal activity. Important for avoiding awkward cuts during vocals.

### Parameters

```json
{
  "audio_path": "output/music/track.wav"
}
```

### Output

```json
{
  "success": true,
  "vocal_regions": [
    {"start": 10.0, "end": 18.0, "confidence": 0.85}
  ],
  "has_vocals": true
}
```

### Use Cases

- Avoid cutting during vocals
- Use `music_safe_cuts` to find non-vocal cut points
- Decide if music needs to be ducked for dialogue

---

## music_get_dynamics

Get the loudness curve over time.

### Parameters

```json
{
  "audio_path": "output/music/track.wav",
  "resolution": 0.5
}
```

### Output

```json
{
  "success": true,
  "dynamics": [
    {"time": 0.0, "level": -20.5},
    {"time": 0.5, "level": -18.2},
    {"time": 1.0, "level": -15.8}
  ],
  "peak_level": -8.5,
  "average_level": -16.2
}
```

### Use Cases

- Find quiet sections for dialogue
- Identify dynamic range
- Verify mastering quality

---

## music_get_mood

Analyze the emotional characteristics of the music.

### Parameters

```json
{
  "audio_path": "output/music/track.wav"
}
```

### Output

```json
{
  "success": true,
  "primary_mood": "tense",
  "secondary_mood": "mysterious",
  "energy_level": "medium",
  "valence": "negative",
  "characteristics": [
    "minor key",
    "slow tempo",
    "sparse arrangement"
  ]
}
```

### Use Cases

- Verify generated music matches intended mood
- Match visual style to musical mood
- Guide SFX selection

---

## Analysis Workflow

### Basic Workflow

```
1. music_analyze     → Get overall picture
2. music_get_cuts    → Get cut points (uses analysis data)
3. (edit music if needed)
4. video_assemble    → Build trailer
```

### Detailed Workflow

```
1. music_analyze         → Tempo, structure, energy
2. music_detect_builds   → Find build sections
3. music_detect_impacts  → Find hit points
4. music_get_mood        → Verify emotional match
5. music_get_cuts        → Get optimized cut points
6. (continue to editing/assembly)
```

### Audio Quality Check

Use `audio_listen` (multimodal tool) for subjective analysis—AI listens and describes what it hears.

---

## Backend Notes

Analysis can use either Essentia or Librosa:

| Feature | Essentia | Librosa |
|---------|----------|---------|
| Beat detection | More accurate | Good |
| Downbeat detection | Excellent | Limited |
| Tempo estimation | Excellent | Good |
| Mood analysis | Available | Limited |
| Installation | May fail (C++) | Always works |

The agent uses whichever is available, preferring Essentia.

---

## Related

- [Music Editing](music-editing.md) - Editing after analysis
- [Cut Point Tools](cut-point-tools.md) - Using analysis for cuts
- [Glossary](../concepts/glossary.md) - Music terminology
