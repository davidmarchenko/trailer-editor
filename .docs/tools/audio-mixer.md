# AudioMixer

Professional audio processing with volume automation, effects, and mixing.

## Purpose

Apply the final polish to your trailer audio:
- **Volume automation**: Ducking, swells, fades
- **Effects chain**: Compression, EQ, limiting
- **Layering**: Mix music with sound effects

## When to Use

- After editing music with MusicEditor
- To create volume curves that match visual intensity
- To apply professional mastering effects
- To layer sound effects over music

---

## Basic Usage

```python
from video_editor.services import (
    AudioMixer, AudioTrack, MixSpec, VolumePoint,
    AudioEffect, AudioEffectType
)

mixer = AudioMixer()
await mixer.connect()

# Create a mix specification
spec = MixSpec(
    music_track=AudioTrack(
        source_path="edited_music.wav",
        name="music",
        volume_envelope=[
            VolumePoint(time=0.0, volume=0.5),   # Start quiet
            VolumePoint(time=15.0, volume=1.0),  # Build to full
            VolumePoint(time=25.0, volume=1.2),  # Climax boost
            VolumePoint(time=28.0, volume=0.3),  # Fade out
        ],
        fade_in=0.5,
        fade_out=1.5,
    ),
    master_effects=[
        AudioEffect(AudioEffectType.COMPRESSOR, threshold=-12, ratio=3),
        AudioEffect(AudioEffectType.LIMITER, threshold=-0.5),
    ],
    duration=30.0,
)

output_path = await mixer.mix(spec, output_path="final_audio.wav")
await mixer.close()
```

---

## Volume Envelope

Control volume over time with `VolumePoint` keyframes:

```python
@dataclass
class VolumePoint:
    time: float    # Timestamp in seconds
    volume: float  # Volume multiplier (1.0 = unchanged)
```

Volume values:
| Value | Effect |
|-------|--------|
| 0.0 | Silent |
| 0.5 | Half volume |
| 1.0 | Original level |
| 1.2 | 20% louder (use carefully) |
| 1.5+ | Risk of clipping |

The mixer interpolates linearly between points.

---

## Convenience: create_trailer_envelope()

Automatically create a volume curve from music analysis:

```python
envelope = mixer.create_trailer_envelope(
    duration=30.0,
    segments=[
        {"name": "intro", "start_time": 0, "end_time": 8, "avg_energy": 0.3},
        {"name": "build", "start_time": 8, "end_time": 20, "avg_energy": 0.6},
        {"name": "climax", "start_time": 20, "end_time": 26, "avg_energy": 0.9},
        {"name": "outro", "start_time": 26, "end_time": 30, "avg_energy": 0.3},
    ]
)
```

This generates volume points that:
- Start quiet in intro
- Build through the build section
- Peak at climax
- Fade out in outro

---

## Audio Effects

### Available Effects

```python
class AudioEffectType(Enum):
    COMPRESSOR = "compressor"   # Dynamic range control
    LIMITER = "limiter"         # Prevent clipping
    EQUALIZER = "equalizer"     # Frequency adjustment
    HIGHPASS = "highpass"       # Remove low rumble
    LOWPASS = "lowpass"         # Remove high harshness
    REVERB = "reverb"           # Add space
```

### Compressor

Reduces dynamic range—makes quiet parts louder, loud parts quieter.

```python
AudioEffect(
    AudioEffectType.COMPRESSOR,
    threshold=-12,   # dB: compress above this level
    ratio=3,         # 3:1 compression ratio
    attack=10,       # ms: how fast to compress
    release=150,     # ms: how fast to release
    makeup=4,        # dB: gain after compression
)
```

### Limiter

Prevents audio from exceeding a threshold (avoids clipping).

```python
AudioEffect(
    AudioEffectType.LIMITER,
    threshold=-0.5,  # dB: maximum output level
)
```

### Equalizer

Boost or cut frequency ranges.

```python
AudioEffect(
    AudioEffectType.EQUALIZER,
    frequency=100,   # Hz: center frequency
    gain=3,          # dB: boost (positive) or cut (negative)
    width=200,       # Hz: affected range
)
```

### Highpass Filter

Remove low frequency rumble (common in trailers).

```python
AudioEffect(
    AudioEffectType.HIGHPASS,
    frequency=35,    # Hz: cut below this
)
```

---

## Convenience: create_trailer_master_chain()

Get a preset effects chain for trailer-style mastering:

```python
effects = mixer.create_trailer_master_chain()
# Returns: [highpass, EQ boost at 100Hz, EQ boost at 8kHz, compressor, limiter]
```

This chain:
1. Removes sub-bass rumble (highpass at 35Hz)
2. Adds punch (boost at 100Hz)
3. Adds clarity (boost at 8kHz)
4. Controls dynamics (compressor)
5. Prevents clipping (limiter)

---

## MixSpec

Complete specification for a mix:

```python
@dataclass
class MixSpec:
    music_track: AudioTrack           # Main music
    sound_effects: list[SoundEffect]  # Optional SFX
    master_effects: list[AudioEffect] # Master chain
    duration: float                   # Output duration
    output_format: str = "wav"
```

### AudioTrack

```python
@dataclass
class AudioTrack:
    source_path: str
    name: str
    volume_envelope: list[VolumePoint] = []  # Volume automation
    fade_in: float = 0.0                     # Fade in duration
    fade_out: float = 0.0                    # Fade out duration
    pan: float = 0.0                         # Stereo position (-1 to 1)
```

### SoundEffect

For layering hits, whooshes, etc:

```python
@dataclass
class SoundEffect:
    source_path: str
    start_time: float  # When to trigger
    volume: float = 1.0
    name: str = ""
```

---

## Complete Example: Trailer Audio Mix

```python
# 1. Analyze music to understand structure
analysis = await analyzer.analyze("edited_music.wav")

# 2. Create volume envelope based on energy
envelope = []
for t in range(0, int(analysis.duration), 1):
    energy = analysis.get_energy_at(t)
    # Map energy to volume: quiet sections at 0.6, peaks at 1.1
    volume = 0.6 + (energy * 0.5)
    envelope.append(VolumePoint(time=t, volume=volume))

# 3. Build mix spec
spec = MixSpec(
    music_track=AudioTrack(
        source_path="edited_music.wav",
        name="music",
        volume_envelope=envelope,
        fade_in=0.5,
        fade_out=1.5,
    ),
    master_effects=mixer.create_trailer_master_chain(),
    duration=analysis.duration,
)

# 4. Mix
final_audio = await mixer.mix(spec)
```

---

## Error Handling

| Error | Cause | Recovery |
|-------|-------|----------|
| "FFmpeg not found" | FFmpeg not installed | Install FFmpeg |
| "Invalid volume" | Volume < 0 | Use values >= 0 |
| "File not found" | Bad source path | Check path exists |

---

## Related Tools

- **MusicEditor**: Edit music before mixing
- **MusicAnalysisService**: Analyze for energy-based envelope
- **AssemblyService**: Combine mixed audio with video
