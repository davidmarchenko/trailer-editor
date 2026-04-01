# Video Assembly Tools

Video assembly tools combine video clips and audio into the final trailer.

## Overview

| Tool | Purpose | When to Use |
|------|---------|-------------|
| `video_assemble` | Build final trailer | Combining everything |
| `video_get_duration` | Get video length | Check clip durations |
| `video_get_info` | Detailed video info | Check resolution, codec |
| `video_trim` | Cut video | Adjust clip length |

## video_assemble

The main assembly tool. Combines video clips with an audio track into a final trailer.

### Use Cases

- Create the final trailer from clips and music
- Re-assemble after making changes
- Build different versions

### Parameters

```json
{
  "clips": [
    {"path": "clip1.mp4", "start": 0.0, "end": 3.0},
    {"path": "clip2.mp4", "start": 3.0, "end": 5.5},
    {"path": "clip3.mp4", "start": 5.5, "end": 8.0}
  ],
  "audio_path": "output/music/mixed_final.wav",
  "output_path": "output/trailer.mp4",
  "resolution": "1920x1080",
  "fps": 24
}
```

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `clips` | array | Yes | - | Video clips with timing |
| `audio_path` | string | Yes | - | Audio track to use |
| `output_path` | string | No | auto | Output file path |
| `resolution` | string | No | `"1920x1080"` | Output resolution |
| `fps` | number | No | `24` | Output frame rate |

### Clip Format

```json
{
  "path": "path/to/clip.mp4",  // Path to video file
  "start": 0.0,                // Start time in final video
  "end": 3.0                   // End time in final video
}
```

The `start` and `end` times define where this clip appears in the final video. The agent automatically trims/loops clips to fit these times.

### Output

```json
{
  "success": true,
  "output_path": "output/trailer.mp4",
  "duration": 30.2,
  "resolution": "1920x1080",
  "fps": 24,
  "clip_count": 12
}
```

### Example: Basic Assembly

```json
{
  "clips": [
    {"path": "output/clips/establishing.mp4", "start": 0.0, "end": 4.0},
    {"path": "output/clips/hero_intro.mp4", "start": 4.0, "end": 7.5},
    {"path": "output/clips/action_1.mp4", "start": 7.5, "end": 10.0},
    {"path": "output/clips/tension.mp4", "start": 10.0, "end": 15.0},
    {"path": "output/clips/climax.mp4", "start": 15.0, "end": 20.0},
    {"path": "output/clips/title.mp4", "start": 20.0, "end": 25.0}
  ],
  "audio_path": "output/music/mixed_final.wav"
}
```

### Important Notes

- **Clip times must be contiguous** - The end of one clip should equal the start of the next
- **Audio length defines trailer length** - The video is trimmed to match audio duration
- **Clips are scaled/trimmed automatically** - Clips that are too short will be held on last frame, clips that are too long will be trimmed

---

## video_get_duration

Get the duration of a video file.

### Parameters

```json
{
  "video_path": "output/clips/clip.mp4"
}
```

### Output

```json
{
  "success": true,
  "duration": 5.25,
  "video_path": "output/clips/clip.mp4"
}
```

### Use Cases

- Verify clip durations before assembly
- Check that generated clips match expected length
- Debug assembly issues

---

## video_get_info

Get detailed information about a video file.

### Parameters

```json
{
  "video_path": "output/clips/clip.mp4"
}
```

### Output

```json
{
  "success": true,
  "duration": 5.25,
  "resolution": "1920x1080",
  "fps": 24.0,
  "codec": "h264",
  "audio": true,
  "audio_codec": "aac",
  "file_size_mb": 12.5,
  "bitrate_kbps": 4500
}
```

### Use Cases

- Verify clip compatibility before assembly
- Debug encoding issues
- Check for audio in clips (usually want to ignore clip audio)

---

## video_trim

Trim a video to specific start/end times.

### Parameters

```json
{
  "video_path": "output/clips/long_clip.mp4",
  "start_time": 2.0,
  "end_time": 7.0,
  "output_path": "output/clips/trimmed.mp4"
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `video_path` | string | Yes | Source video |
| `start_time` | number | No | Start of trim (0 = beginning) |
| `end_time` | number | No | End of trim (omit = to end) |
| `output_path` | string | No | Output file |

### Output

```json
{
  "success": true,
  "output_path": "output/clips/trimmed.mp4",
  "duration": 5.0,
  "original_duration": 15.0
}
```

### Use Cases

- Pre-trim clips before assembly
- Extract specific moments from longer footage
- Fix timing issues

---

## Assembly Workflow

### Standard Workflow

```
1. Generate/select music
2. Edit music (splice, add SFX)
3. Get cut points from music
4. Generate/select video clips
5. video_assemble → First draft
6. trailer_review → Get feedback
7. (Make adjustments)
8. video_assemble → Final version
9. trailer_qa_check → Verify quality
```

### Example: From Cut Points to Assembly

```json
// 1. Get cut points
{
  "tool": "music_get_cuts",
  "audio_path": "output/music/mixed_final.wav",
  "strategy": "narrative",
  "max_cuts": 10
}
// Returns: [0.0, 3.5, 6.0, 9.0, 12.0, 15.0, 18.0, 21.0, 25.0, 30.0]

// 2. Generate placeholder clips for each segment
{
  "tool": "placeholder_generate_batch",
  "descriptions": [
    "Establishing shot - city skyline",
    "Hero introduction - close up",
    "Walking through crowd",
    // ... etc
  ],
  "durations": [3.5, 2.5, 3.0, 3.0, 3.0, 3.0, 3.0, 4.0, 5.0]
}

// 3. Assemble
{
  "tool": "video_assemble",
  "clips": [
    {"path": "output/clips/shot_01.mp4", "start": 0.0, "end": 3.5},
    {"path": "output/clips/shot_02.mp4", "start": 3.5, "end": 6.0},
    {"path": "output/clips/shot_03.mp4", "start": 6.0, "end": 9.0},
    // ... etc
  ],
  "audio_path": "output/music/mixed_final.wav"
}
```

---

## Resolution Options

| Resolution | Aspect | Use Case |
|------------|--------|----------|
| `1920x1080` | 16:9 | Standard HD (default) |
| `3840x2160` | 16:9 | 4K UHD |
| `1080x1920` | 9:16 | Vertical (social media) |
| `1080x1080` | 1:1 | Square (Instagram) |
| `1280x720` | 16:9 | Smaller HD |

---

## Frame Rate Options

| FPS | Use Case |
|-----|----------|
| `24` | Cinematic (default, recommended for trailers) |
| `25` | PAL/European broadcast |
| `30` | Web/general video |
| `60` | High frame rate, smooth motion |

---

## Common Issues

### "Audio longer than video"

The combined clip durations are shorter than the audio track.

**Solution:** Add more clips or extend final clip hold.

### "Clips have different resolutions"

Clips will be scaled to match output resolution, but may have black bars.

**Solution:** Use consistent clip resolutions, or let the tool scale.

### "Audio/video out of sync"

Usually a frame rate mismatch or trimming error.

**Solution:**
1. Check clip durations with `video_get_info`
2. Verify audio duration matches total clip duration
3. Re-trim clips if needed

---

## Related

- [Multimodal Tools](multimodal-tools.md) - Reviewing assembled trailers
- [Cut Point Tools](cut-point-tools.md) - Getting timing from music
- [Placeholder Tools](placeholder-tools.md) - Generating placeholder clips
