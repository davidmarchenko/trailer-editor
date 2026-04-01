# Tutorial: Creating a Trailer from Scratch

This tutorial walks through creating a complete 30-second trailer step by step.

## What We're Building

A dramatic trailer for a psychological thriller with:
- Custom generated music
- 9 shots synced to the music
- Title reveal at the climax

## Prerequisites

- Completed [Installation](../getting-started/installation.md)
- API keys configured (Anthropic or Gemini + FAL)
- Basic understanding of [Music-First Philosophy](../concepts/music-first-philosophy.md)

## Phase 1: Music Generation

### Step 1.1: Generate the Music

First, we generate music that matches our trailer's mood.

```bash
./run.sh --music-only --mood tense --genre orchestral --duration 30 \
  "Psychological thriller about isolation"
```

Or using the tool directly (in interactive mode):

```json
{
  "tool": "music_generate",
  "mood": "tense",
  "genre": "orchestral",
  "duration_seconds": 30
}
```

**Expected output:**
- `output/music/generated_track.wav` (30-second track)
- Track ID for reference

### Step 1.2: Analyze the Music

Get tempo, beats, and structure:

```json
{
  "tool": "music_analyze",
  "audio_path": "output/music/generated_track.wav"
}
```

**Expected output:**
```json
{
  "tempo": 95,
  "beat_count": 48,
  "segments": [
    {"start": 0.0, "end": 8.0, "label": "intro"},
    {"start": 8.0, "end": 22.0, "label": "build"},
    {"start": 22.0, "end": 28.0, "label": "climax"},
    {"start": 28.0, "end": 30.0, "label": "outro"}
  ]
}
```

### Step 1.3: Listen to the Music (Gemini only)

If using Gemini, have AI listen:

```json
{
  "tool": "audio_listen",
  "audio_path": "output/music/generated_track.wav",
  "focus": "trailer_suitability"
}
```

**Check for:**
- Does it match the "tense" mood?
- Is there a clear climax?
- Any quality issues?

---

## Phase 2: Music Editing

Based on the analysis, we may want to edit the music.

### Step 2.1: Find Phrase Boundaries

```json
{
  "tool": "music_get_phrases",
  "audio_path": "output/music/generated_track.wav"
}
```

### Step 2.2: Add Dramatic Silence (Optional)

For more impact, insert a 1-second silence before the climax:

```json
{
  "tool": "music_insert_silence",
  "audio_path": "output/music/generated_track.wav",
  "position": 21.0,
  "duration": 1.0
}
```

This creates `output/music/with_silence.wav` (now 31 seconds).

### Step 2.3: Final Mix

```json
{
  "tool": "music_mix_sfx",
  "music_path": "output/music/with_silence.wav",
  "sfx_paths": []
}
```

**Result:** `output/music/mixed_final.wav`

---

## Phase 3: Visual Planning

### Step 3.1: Get Cut Points

```json
{
  "tool": "music_get_cuts",
  "audio_path": "output/music/mixed_final.wav",
  "strategy": "narrative",
  "max_cuts": 10
}
```

**Expected output:**
```json
{
  "cut_points": [
    {"time": 0.0, "type": "intro", "strength": 1.0},
    {"time": 3.0, "type": "downbeat", "strength": 0.8},
    {"time": 6.0, "type": "downbeat", "strength": 0.7},
    {"time": 9.0, "type": "build_start", "strength": 0.9},
    {"time": 12.0, "type": "beat", "strength": 0.6},
    {"time": 15.0, "type": "beat", "strength": 0.7},
    {"time": 18.0, "type": "build_peak", "strength": 0.8},
    {"time": 21.0, "type": "silence", "strength": 0.9},
    {"time": 23.0, "type": "climax", "strength": 1.0},
    {"time": 28.0, "type": "outro", "strength": 0.7}
  ]
}
```

### Step 3.2: Plan Shot Descriptions

Based on cut points and the thriller premise:

| Time | Duration | Description | Energy |
|------|----------|-------------|--------|
| 0-3s | 3s | Wide shot - isolated house at night | Low |
| 3-6s | 3s | Medium - protagonist looking out window | Low |
| 6-9s | 3s | Close-up - eyes, worried expression | Medium |
| 9-12s | 3s | Flash of memory - happy times | Medium |
| 12-15s | 3s | Shadow moving in hallway | High |
| 15-18s | 3s | Running down stairs | High |
| 18-21s | 3s | Door won't open - trapped | Very High |
| 21-23s | 2s | Darkness - breathing | Tension |
| 23-31s | 8s | TITLE CARD | Impact |

---

## Phase 4: Generate Visuals

### Step 4.1: Generate Placeholder Clips

Using preview mode (placeholder clips):

```json
{
  "tool": "placeholder_generate_batch",
  "descriptions": [
    "Wide shot - isolated house at night",
    "Medium - protagonist looking out window",
    "Close-up - eyes, worried expression",
    "Flash of memory - happy times",
    "Shadow moving in hallway",
    "Running down stairs",
    "Door won't open - trapped",
    "Darkness - breathing",
    "TITLE: THE ISOLATION"
  ],
  "durations": [3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 2.0, 8.0]
}
```

**Result:** 9 clips in `output/clips/`

---

## Phase 5: Assembly

### Step 5.1: Assemble the Trailer

```json
{
  "tool": "video_assemble",
  "clips": [
    {"path": "output/clips/shot_01.mp4", "start": 0.0, "end": 3.0},
    {"path": "output/clips/shot_02.mp4", "start": 3.0, "end": 6.0},
    {"path": "output/clips/shot_03.mp4", "start": 6.0, "end": 9.0},
    {"path": "output/clips/shot_04.mp4", "start": 9.0, "end": 12.0},
    {"path": "output/clips/shot_05.mp4", "start": 12.0, "end": 15.0},
    {"path": "output/clips/shot_06.mp4", "start": 15.0, "end": 18.0},
    {"path": "output/clips/shot_07.mp4", "start": 18.0, "end": 21.0},
    {"path": "output/clips/shot_08.mp4", "start": 21.0, "end": 23.0},
    {"path": "output/clips/shot_09.mp4", "start": 23.0, "end": 31.0}
  ],
  "audio_path": "output/music/mixed_final.wav",
  "output_path": "output/trailer.mp4"
}
```

**Result:** `output/trailer.mp4`

---

## Phase 6: Review and Iterate

### Step 6.1: AI Review (Gemini only)

```json
{
  "tool": "trailer_review",
  "trailer_path": "output/trailer.mp4",
  "brief": "Psychological thriller about isolation"
}
```

**Example feedback:**
```json
{
  "strengths": [
    "Strong music choice",
    "Title reveal is well-timed"
  ],
  "weaknesses": [
    "Cut at 12s feels slightly off-beat"
  ],
  "recommendations": [
    "Shift cut at 12s to 12.3s for better sync"
  ]
}
```

### Step 6.2: Fix Issues

Based on feedback, adjust cut points and re-assemble.

### Step 6.3: Quality Check

```json
{
  "tool": "trailer_qa_check",
  "trailer_path": "output/trailer.mp4",
  "brief": "Psychological thriller about isolation"
}
```

**Expected:** `"passed": true`

---

## The Quick Way

To do all this automatically:

```bash
./run.sh --preview --mood tense --genre orchestral --duration 30 \
  "A psychological thriller about a person trapped in isolation"
```

The agent performs all these steps automatically, making creative decisions along the way.

---

## Summary

| Phase | Tools Used | Outputs |
|-------|-----------|---------|
| 1. Music | `music_generate`, `music_analyze`, `audio_listen` | Generated track, analysis |
| 2. Editing | `music_insert_silence`, `music_mix_sfx` | Mixed audio |
| 3. Planning | `music_get_cuts` | Cut points |
| 4. Visuals | `placeholder_generate_batch` | Video clips |
| 5. Assembly | `video_assemble` | Final trailer |
| 6. Review | `trailer_review`, `trailer_qa_check` | Feedback, QA pass |

---

## Next Steps

- [Music Editing Deep Dive](music-editing-deep-dive.md) - Advanced music techniques
- [Adding Sound Effects](adding-sound-effects.md) - More SFX options
- [Using Existing Music](../guides/using-existing-music.md) - Bring your own track
