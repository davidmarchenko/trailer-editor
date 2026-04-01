# Music Editing Tools

Music editing tools let you modify audio: extract sections, splice parts together, add silence, and adjust timing.

## Overview

| Tool | Purpose | When to Use |
|------|---------|-------------|
| `music_extract_section` | Cut a portion | Get the best 30s of a longer track |
| `music_splice_sections` | Combine parts | Build custom arrangement |
| `music_insert_silence` | Add pause | Create dramatic silence |
| `music_delay_start` | Add lead silence | Needle drop effect |
| `music_time_stretch` | Change tempo | Fit duration without pitch change |

## music_extract_section

Cuts a time range from an audio file.

### Use Cases

- Extract the best 30 seconds from a longer track
- Get just the climax section
- Remove unwanted intro/outro

### Parameters

```json
{
  "audio_path": "output/music/track.wav",
  "start_time": 15.0,
  "end_time": 45.0,
  "fade_in": 0.5,
  "fade_out": 0.5,
  "output_path": "output/music/extracted.wav"
}
```

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `audio_path` | string | Yes | - | Source audio |
| `start_time` | number | Yes | - | Start of extraction (seconds) |
| `end_time` | number | Yes | - | End of extraction (seconds) |
| `fade_in` | number | No | 0 | Fade-in duration |
| `fade_out` | number | No | 0 | Fade-out duration |
| `output_path` | string | No | auto | Output file |

### Example

```json
// Extract seconds 10-40 from a track
{
  "audio_path": "output/music/full_track.wav",
  "start_time": 10.0,
  "end_time": 40.0,
  "fade_in": 0.3,
  "fade_out": 1.0
}
```

### Tips

- Use fades to avoid clicks at cut points
- Extract on phrase boundaries for cleanest results
- Check `music_get_phrases` to find good cut points

---

## music_splice_sections

Combines multiple audio sections into one continuous track.

### Use Cases

- Build intro + climax arrangement
- Create custom energy arc
- Combine best parts of multiple takes

### Parameters

```json
{
  "sections": [
    {
      "audio_path": "output/music/track.wav",
      "start_time": 0.0,
      "end_time": 10.0
    },
    {
      "audio_path": "output/music/track.wav",
      "start_time": 50.0,
      "end_time": 70.0
    }
  ],
  "crossfade": 0.5,
  "output_path": "output/music/spliced.wav"
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `sections` | array | Yes | Sections to combine |
| `crossfade` | number | No | Crossfade duration between sections |
| `output_path` | string | No | Output file |

### Section Format

```json
{
  "audio_path": "path/to/audio.wav",  // Source file
  "start_time": 10.0,                 // Start in source (seconds)
  "end_time": 25.0                    // End in source (seconds)
}
```

### Example: Build Custom Trailer Music

```json
// Take intro (0-10s) and climax (50-65s) from a long track
{
  "sections": [
    {
      "audio_path": "output/music/full_track.wav",
      "start_time": 0.0,
      "end_time": 10.0
    },
    {
      "audio_path": "output/music/full_track.wav",
      "start_time": 50.0,
      "end_time": 65.0
    }
  ],
  "crossfade": 1.0
}
```

### Crossfade Options

| Value | Effect |
|-------|--------|
| 0 | Hard cut (may click) |
| 0.1-0.3 | Quick crossfade |
| 0.5-1.0 | Smooth transition |
| 2.0+ | Long blend (overlapping feel) |

Choose based on whether sections share similar energy. Higher contrast needs shorter crossfades.

---

## music_insert_silence

Inserts a period of silence at a specific position.

### Use Cases

- Create dramatic pause before climax
- Add space for dialogue
- Break tension before release

### Parameters

```json
{
  "audio_path": "output/music/track.wav",
  "position": 12.5,
  "duration": 1.5,
  "output_path": "output/music/with_silence.wav"
}
```

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `audio_path` | string | Yes | - | Source audio |
| `position` | number | Yes | - | Where to insert (seconds) |
| `duration` | number | Yes | - | Silence duration |
| `fade_out` | number | No | 0.1 | Fade before silence |
| `fade_in` | number | No | 0.1 | Fade after silence |
| `output_path` | string | No | auto | Output file |

### Example

```json
// Add 1.5 seconds of silence at 12.5s
{
  "audio_path": "output/music/track.wav",
  "position": 12.5,
  "duration": 1.5,
  "fade_out": 0.2,
  "fade_in": 0.1
}
```

### Tips

- Short silence (0.3-0.5s): Brief pause, tension
- Medium silence (1-2s): Dramatic break
- Long silence (3s+): Major moment, dialogue space

---

## music_delay_start

Adds silence before the music begins (needle drop effect).

### Use Cases

- Create "needle drop" where visuals play before music
- Let opening dialogue/atmosphere breathe
- Build anticipation before music kicks in

### Parameters

```json
{
  "audio_path": "output/music/track.wav",
  "delay_seconds": 5.0,
  "output_path": "output/music/delayed.wav"
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `audio_path` | string | Yes | Source audio |
| `delay_seconds` | number | Yes | Silence duration before music |
| `output_path` | string | No | Output file |

### Example: 5-Second Needle Drop

```json
// Add 5 seconds of silence before music starts
{
  "audio_path": "output/music/track.wav",
  "delay_seconds": 5.0
}
```

The resulting file is `delay_seconds` longer than the original.

### Needle Drop Technique

1. Create visuals for the silent intro (ambient, dialogue, tension)
2. Use `music_delay_start` to add silence
3. Time the music entrance for maximum impact
4. Often combined with a hit on the first beat

---

## music_time_stretch

Changes the tempo of music without changing pitch.

### Use Cases

- Fit music to exact target duration
- Speed up/slow down to match trailer pacing
- Match music tempo to existing edit

### Parameters

```json
{
  "audio_path": "output/music/track.wav",
  "target_duration": 30.0,
  "output_path": "output/music/stretched.wav"
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `audio_path` | string | Yes | Source audio |
| `target_duration` | number | Yes | Desired duration (seconds) |
| `output_path` | string | No | Output file |

Alternative: specify stretch factor:

```json
{
  "audio_path": "output/music/track.wav",
  "stretch_factor": 0.9,
  "output_path": "output/music/faster.wav"
}
```

### Limitations

- Large stretches (>20%) may sound unnatural
- Works best on steady rhythmic music
- May affect transients (drum hits) at extreme values

### Tips

- Stay within 0.8-1.2 stretch factor for natural results
- Preview the result before using in final edit
- Consider extracting/splicing instead for larger duration changes

---

## Editing Workflow

### Scenario: Create 30s from 2-minute track

```json
// 1. Analyze to understand structure
{
  "tool": "music_analyze",
  "audio_path": "output/music/full_track.wav"
}

// 2. Find phrase boundaries
{
  "tool": "music_get_phrases",
  "audio_path": "output/music/full_track.wav"
}

// 3. Splice intro and climax
{
  "tool": "music_splice_sections",
  "sections": [
    {"audio_path": "output/music/full_track.wav", "start_time": 0.0, "end_time": 10.0},
    {"audio_path": "output/music/full_track.wav", "start_time": 90.0, "end_time": 115.0}
  ],
  "crossfade": 1.0
}

// 4. Result: 35-second track
// If needed, trim to exact 30s or time-stretch
```

### Scenario: Needle Drop

```json
// 1. Start with edited music
// 2. Add 5s delay for visuals-only intro
{
  "tool": "music_delay_start",
  "audio_path": "output/music/spliced.wav",
  "delay_seconds": 5.0
}

// 3. Music kicks in at 5.0s with impact
```

---

## Related

- [Music Analysis](music-analysis.md) - Analyzing before editing
- [Audio Mixing](audio-mixing.md) - Final mix
- [Glossary](../concepts/glossary.md) - Terminology
