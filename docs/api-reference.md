# API Reference — Service Code Examples

Detailed usage examples for each core service in the Video Editor Agent.

## MusicGenerationService

Generate instrumental tracks via FAL/ElevenLabs API.

```python
from video_editor.services import FalMusicGenerationService
from video_editor.models import MusicGenerationRequest, MusicMood, MusicGenre

service = FalMusicGenerationService(api_key="...", output_dir="./output")
await service.connect()

track = await service.generate(MusicGenerationRequest(
    prompt="epic cinematic orchestral, building tension",
    duration_ms=90000,
    mood=MusicMood.EPIC,
    genre=MusicGenre.ORCHESTRAL,
))
```

## MusicAnalysisService

Analyze audio for beats, tempo, segments, and energy.

```python
from video_editor.services import MusicAnalysisService

analyzer = MusicAnalysisService()
await analyzer.connect()

analysis = await analyzer.analyze("track.mp3")
print(f"Tempo: {analysis.tempo} BPM")
print(f"Beats: {len(analysis.beats)}")
print(f"Segments: {len(analysis.segments)}")
```

## MusicEditor

Creative audio editing: extract, splice, stretch.

```python
from video_editor.services import MusicEditor

editor = MusicEditor(output_dir="./output")

# Extract a section
section = await editor.extract_section("track.mp3", 30.0, 60.0)

# Splice multiple sections with crossfades
spliced = await editor.splice([
    {"path": "track.mp3", "start": 0, "end": 15},
    {"path": "track.mp3", "start": 45, "end": 75},
], crossfade_ms=500)
```

## AudioMixer

Professional audio processing and SFX.

```python
from video_editor.services import AudioMixer, SoundEffect

mixer = AudioMixer(output_dir="./output")

# Add a hit at a timestamp
hit_path = await mixer.add_hit(10.5, intensity="heavy", tone="dark")

# Mix SFX into a track
mixed = await mixer.mix_sfx("track.mp3", [
    {"type": "hit", "time": 10.5},
    {"type": "whoosh", "time": 15.0},
    {"type": "suckback", "time": 29.0},
])
```

## ColorClipGenerator

Generate placeholder video clips for preview/animatic mode.

```python
from video_editor.services import ColorClipGenerator, ColorClip

generator = ColorClipGenerator(output_dir="./output")

clip = await generator.generate(ColorClip(
    color="#1a1a2e",
    duration=3.0,
    label="WIDE: City skyline at night",
))
```
