# Cut Point Tools

Cut point tools analyze music to find optimal moments for video cuts. This is fundamental to creating trailers that feel synced to the music.

## The Problem

There are many ways to find cut points:
- On every beat (too many cuts)
- On downbeats only (might miss opportunities)
- Based on energy changes
- Avoiding vocals and sustained notes

Which approach is right depends on the music and the trailer style.

## The Solution: music_get_cuts

The `music_get_cuts` tool provides a unified interface with strategy selection:

```json
{
  "audio_path": "output/music/track.wav",
  "strategy": "narrative",
  "max_cuts": 20
}
```

This is the **recommended tool** for most use cases.

## Strategies

### narrative (default, recommended for trailers)

Produces cut points that feel like a human editor chose them:
- Fast cuts during BUILD sections (increasing tension)
- Slower cuts during CLIMAX (let big moments breathe)
- Aligned to downbeats and phrase boundaries

**Best for:** Movie trailers, teasers, dramatic content

```json
{
  "audio_path": "output/music/track.wav",
  "strategy": "narrative"
}
```

### pattern

Consistent beat-based cuts with predictable rhythm:
- Uses beat patterns (every 2 beats, every 4 beats, etc.)
- Adapts based on tempo
- Good for rhythmic, steady music

**Best for:** Music videos, electronic tracks, action montages

```json
{
  "audio_path": "output/music/track.wav",
  "strategy": "pattern"
}
```

### dynamic

Adapts cut frequency to rhythmic density:
- More cuts when music is busy
- Fewer cuts during sparse sections
- Follows the music's natural rhythm

**Best for:** Complex orchestral, varying tempo, live recordings

```json
{
  "audio_path": "output/music/track.wav",
  "strategy": "dynamic"
}
```

### safe

Avoids cutting during:
- Vocal sections
- Sustained notes
- Mid-phrase moments

Results in the cleanest-sounding cuts but potentially fewer options.

**Best for:** Songs with vocals, emotional ballads, dialogue-heavy trailers

```json
{
  "audio_path": "output/music/track.wav",
  "strategy": "safe"
}
```

## Strategy Decision Guide

| Situation | Recommended Strategy |
|-----------|---------------------|
| Movie trailer | `narrative` |
| Action montage | `pattern` |
| Horror trailer | `narrative` or `safe` |
| Music video | `pattern` |
| Orchestral score | `dynamic` |
| Track with vocals | `safe` |
| Fast electronic | `pattern` |
| Slow emotional piece | `narrative` |

## Parameters

### audio_path (required)

Path to the audio file to analyze.

```json
{"audio_path": "output/music/track.wav"}
```

### strategy (optional)

Cut point strategy. Default: `narrative`

Options: `narrative`, `pattern`, `dynamic`, `safe`

### max_cuts (optional)

Maximum number of cut points to return. Default: varies by strategy

```json
{"max_cuts": 15}
```

### target_density (optional)

Target cuts per second. Only used by some strategies.

```json
{"target_density": 0.5}
```

## Output Format

```json
{
  "success": true,
  "strategy": "narrative",
  "cut_points": [
    {"time": 0.0, "type": "intro", "strength": 1.0},
    {"time": 2.5, "type": "downbeat", "strength": 0.8},
    {"time": 5.0, "type": "build_start", "strength": 0.9},
    {"time": 7.5, "type": "beat", "strength": 0.6},
    {"time": 10.0, "type": "climax", "strength": 1.0}
  ],
  "total_cuts": 5,
  "average_interval": 2.5
}
```

### Cut Point Types

| Type | Meaning |
|------|---------|
| `intro` | Track beginning |
| `downbeat` | First beat of a measure |
| `beat` | Regular beat |
| `build_start` | Energy increase begins |
| `build_peak` | Build reaches maximum |
| `climax` | Highest energy moment |
| `drop` | Energy release after climax |
| `outro` | Track ending |

### Strength

A value from 0-1 indicating how strong/important the cut point is:
- 1.0 = Major cut point (use for significant shots)
- 0.5 = Medium importance
- 0.3 = Minor cut point (use for fast montages)

## Other Cut Point Tools

While `music_get_cuts` is recommended, specialized tools exist for specific needs:

### music_get_cut_points

Simple beat-aligned cuts without sophisticated strategy:

```json
{
  "audio_path": "output/music/track.wav",
  "cuts_per_bar": 2
}
```

### music_get_dynamic_cuts

Energy-based cut points that adapt to loudness:

```json
{
  "audio_path": "output/music/track.wav",
  "min_interval": 0.5,
  "energy_threshold": 0.7
}
```

### music_get_cut_pattern

Pattern-based cuts using beat multiples:

```json
{
  "audio_path": "output/music/track.wav",
  "pattern": [4, 4, 2, 2],
  "start_time": 0.0
}
```

### music_safe_cuts

Cut points that avoid vocals and sustained notes:

```json
{
  "audio_path": "output/music/track.wav",
  "avoid_vocals": true,
  "min_silence": 0.1
}
```

### music_sync_shots

Maps shot descriptions to cut points:

```json
{
  "audio_path": "output/music/track.wav",
  "shots": [
    {"description": "Wide establishing shot", "preferred_duration": 3.0},
    {"description": "Close-up of hero", "preferred_duration": 2.0},
    {"description": "Action sequence", "preferred_duration": 4.0}
  ]
}
```

## Example Workflow

### 1. Analyze the Music First

```json
// Call music_analyze
{
  "audio_path": "output/music/track.wav"
}
```

Returns tempo, beats, structure information.

### 2. Get Cut Points

```json
// Call music_get_cuts
{
  "audio_path": "output/music/track.wav",
  "strategy": "narrative",
  "max_cuts": 12
}
```

Returns cut points for 12 shots.

### 3. Generate Placeholders or Footage

Use the cut points to determine shot durations:
- Shot 1: 0.0s to 2.5s (2.5s duration)
- Shot 2: 2.5s to 5.0s (2.5s duration)
- etc.

### 4. Assemble

Pass the clips and cut points to `video_assemble`.

## Tips

### Don't Over-Cut

Too many cuts is disorienting. For a 30-second trailer:
- 8-12 cuts is typical
- 15+ feels like a montage
- 5-6 feels slow/dramatic

### Match Cut Strength to Content

- Strong cut points (1.0) → Important shots (hero reveal, title card)
- Medium cut points (0.5-0.8) → Regular action
- Weak cut points (0.3-0.5) → Fast montage sections

### Consider the "Needle Drop"

Use `music_delay_start` to add silence before the music kicks in. This creates a powerful moment when the music drops.

### Trust Downbeats

Major visual changes (location changes, character introductions) should happen on downbeats for maximum impact.

## Related

- [Music Analysis](music-analysis.md) - Analyzing track structure
- [Beat-Sync Editing](../concepts/beat-sync-editing.md) - Theory of cutting to music
- [Tool Index](../reference/tool-index.md) - All cut point tools
