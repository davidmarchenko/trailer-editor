# AssemblyService

Combine video clips and audio into final trailer output.

## Purpose

Final composition step—take your edited clips and mixed audio and produce the finished video file with:
- Clip sequencing with transitions
- Audio/video synchronization
- Fade in/out
- Output encoding

## When to Use

- Final step after all clips and audio are ready
- Combining multiple video clips into one
- Adding audio track to video
- Applying video transitions

---

## Basic Usage

```python
from video_editor.services import AssemblyService
from video_editor.models.assembly import AssemblySpec, ClipSpec, AudioSpec, TransitionType

service = AssemblyService()
await service.connect()

spec = AssemblySpec(
    clips=[
        ClipSpec(path="clip_intro.mp4", duration=8.0),
        ClipSpec(path="clip_build.mp4", duration=12.0),
        ClipSpec(path="clip_climax.mp4", duration=8.0),
        ClipSpec(path="clip_outro.mp4", duration=5.0),
    ],
    audio=AudioSpec(
        path="final_audio.wav",
        volume=1.0,
    ),
    transition=TransitionType.CROSSFADE,
    transition_duration=0.3,
    fade_in=0.5,
    fade_out=1.0,
    output_resolution=(1920, 1080),
)

output_path = await service.assemble(spec, output_path="trailer_final.mp4")
await service.close()
```

---

## AssemblySpec Parameters

```python
@dataclass
class AssemblySpec:
    clips: list[ClipSpec]                    # Video clips in order
    audio: AudioSpec | None                   # Audio track (optional)
    transition: TransitionType                # Transition between clips
    transition_duration: float = 0.3          # Transition length in seconds
    fade_in: float = 0.0                      # Video fade in at start
    fade_out: float = 0.0                     # Video fade out at end
    output_resolution: tuple[int, int] = (1920, 1080)
    output_fps: int = 30
    output_bitrate: str = "5M"                # Video bitrate
```

---

## ClipSpec

```python
@dataclass
class ClipSpec:
    path: str                    # Path to video file
    duration: float | None       # Override duration (or use full clip)
    start_time: float = 0.0      # Start offset in source
    label: str = ""              # For debugging
```

### Using duration vs start_time

```python
# Use full clip
ClipSpec(path="clip.mp4")

# Use first 5 seconds
ClipSpec(path="clip.mp4", duration=5.0)

# Use seconds 10-15 of the clip
ClipSpec(path="clip.mp4", start_time=10.0, duration=5.0)
```

---

## AudioSpec

```python
@dataclass
class AudioSpec:
    path: str              # Path to audio file
    volume: float = 1.0    # Volume multiplier
    start_time: float = 0.0  # Start offset in audio
```

---

## Transition Types

```python
class TransitionType(Enum):
    CUT = "cut"              # Hard cut (no transition)
    CROSSFADE = "crossfade"  # Dissolve between clips
    FADE = "fade"            # Fade through black
```

### When to use each:

| Transition | Effect | Best For |
|------------|--------|----------|
| `CUT` | Instant switch | High energy, beats, action |
| `CROSSFADE` | Smooth dissolve | Emotional moments, builds |
| `FADE` | Through black | Scene changes, time jumps |

---

## Complete Example: Assemble Trailer

```python
from video_editor.services import AssemblyService
from video_editor.models.assembly import AssemblySpec, ClipSpec, AudioSpec, TransitionType

# Assuming you have:
# - clip_paths: list of video clip paths from ColorClipGenerator
# - audio_path: mixed audio from AudioMixer
# - analysis: music analysis with segment info

service = AssemblyService()
await service.connect()

# Build clip specs from paths
# Match durations to your planned cuts
clips = []
for i, path in enumerate(clip_paths):
    # Get duration from your cut points
    if i < len(cut_points) - 1:
        duration = cut_points[i + 1] - cut_points[i]
    else:
        duration = None  # Use remaining

    clips.append(ClipSpec(path=path, duration=duration))

# Assemble
spec = AssemblySpec(
    clips=clips,
    audio=AudioSpec(path=audio_path),
    transition=TransitionType.CROSSFADE,
    transition_duration=0.3,
    fade_in=0.5,
    fade_out=1.0,
)

output = await service.assemble(spec, output_path="trailer.mp4")
print(f"Created: {output}")

await service.close()
```

---

## Output Format

Default output settings:
- **Container**: MP4
- **Video codec**: H.264 (libx264)
- **Audio codec**: AAC
- **Resolution**: 1920x1080 (or as specified)
- **Frame rate**: 30fps (or as specified)
- **Video bitrate**: 5Mbps (or as specified)
- **Audio bitrate**: 192kbps

---

## Duration Considerations

**Important**: Transitions consume time from both clips.

With 0.3s crossfade between each clip:
```
Clip durations: 8s + 12s + 8s + 5s = 33s raw
Transitions: 3 × 0.3s = 0.9s overlap
Final duration: ~32.1s
```

If you need exact duration, either:
1. Adjust clip durations to compensate
2. Use `CUT` transition (no overlap)

---

## Error Handling

| Error | Cause | Recovery |
|-------|-------|----------|
| "FFmpeg not found" | FFmpeg not installed | Install FFmpeg |
| "File not found" | Bad clip/audio path | Verify all paths exist |
| "Codec error" | Incompatible formats | Ensure consistent codecs |
| "Duration mismatch" | Audio longer than video | Use `-shortest` flag (automatic) |

---

## Video Info Utility

Get info about a video file:

```python
info = await service.get_video_info("clip.mp4")
print(f"Duration: {info['duration']}s")
print(f"Resolution: {info['width']}x{info['height']}")
print(f"FPS: {info['fps']}")
```

---

## Related Tools

- **ColorClipGenerator**: Create the clips to assemble
- **AudioMixer**: Mix the audio track
- **MusicAnalysisService**: Plan timing/cuts
