# MusicGenerationService / FalMusicGenerationService

Generate instrumental music using ElevenLabs AI.

## Purpose

Create original music tracks for trailers. Generate longer tracks (90-120s) to give yourself editing options—don't generate to exact trailer length.

## Which Service to Use

| Service | Backend | Recommendation |
|---------|---------|----------------|
| `FalMusicGenerationService` | fal.ai proxy | **Recommended** - No terms acceptance needed |
| `MusicGenerationService` | Direct ElevenLabs | Requires accepting ElevenLabs Music terms |

Both have identical interfaces.

---

## Basic Usage

```python
from video_editor.services import FalMusicGenerationService
from video_editor.models.music import MusicGenerationRequest, MusicMood, MusicGenre

service = FalMusicGenerationService(
    api_key="your_fal_api_key",
    output_dir="./storage/music",
)

await service.connect()

# Generate with a prompt
track = await service.generate(
    MusicGenerationRequest(
        prompt="epic cinematic orchestral, building tension, dramatic climax",
        duration_ms=90000,  # 90 seconds - gives editing room
        mood=MusicMood.EPIC,
        genre=MusicGenre.CINEMATIC,
    )
)

print(f"Generated: {track.file_path}")
print(f"Duration: {track.duration}s")

await service.close()
```

---

## MusicGenerationRequest Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `prompt` | str | yes* | Text description of desired music |
| `duration_ms` | int | no | Duration in milliseconds (default: 30000) |
| `mood` | MusicMood | no | Emotional tone |
| `genre` | MusicGenre | no | Musical style |
| `force_instrumental` | bool | no | No vocals (default: True) |
| `output_format` | str | no | Audio format (default: "mp3_44100_128") |

*Either `prompt` or `mood`+`genre` required

---

## Available Moods

```python
class MusicMood(Enum):
    EPIC = "epic"
    TENSE = "tense"
    MELANCHOLIC = "melancholic"
    UPLIFTING = "uplifting"
    MYSTERIOUS = "mysterious"
    ACTION = "action"
    ROMANTIC = "romantic"
    DARK = "dark"
    HOPEFUL = "hopeful"
    ETHEREAL = "ethereal"
```

---

## Available Genres

```python
class MusicGenre(Enum):
    CINEMATIC = "cinematic"
    ORCHESTRAL = "orchestral"
    ELECTRONIC = "electronic"
    AMBIENT = "ambient"
    ROCK = "rock"
    HIP_HOP = "hip_hop"
    POP = "pop"
    CLASSICAL = "classical"
    HYBRID = "hybrid"  # Orchestral + Electronic
```

---

## Convenience Method: generate_trailer_music()

Quick generation with preset structures:

```python
track = await service.generate_trailer_music(
    mood=MusicMood.EPIC,
    genre=MusicGenre.CINEMATIC,
    duration_seconds=90,  # Generate long for editing
    structure="build_to_climax",
)
```

**Structure options:**
| Structure | Description |
|-----------|-------------|
| `"build_to_climax"` | Soft intro → building tension → epic climax → resolve |
| `"constant_energy"` | High energy throughout |
| `"bookend"` | Quiet → powerful middle → quiet ending |

---

## Prompt Writing Tips

Good prompts are specific about:
- **Style**: "orchestral", "electronic", "hybrid cinematic"
- **Energy arc**: "building tension", "explosive climax", "atmospheric intro"
- **Instruments**: "strings", "brass", "synths", "percussion"
- **Feel**: "heroic", "ominous", "melancholic", "triumphant"

**Examples:**

```python
# Action trailer
prompt = "hybrid cinematic trailer music, pounding drums, brass hits, electronic bass, building to explosive climax"

# Horror trailer
prompt = "dark atmospheric horror score, dissonant strings, low drones, sudden stingers, unsettling tension"

# Drama trailer
prompt = "emotional orchestral, piano and strings, melancholic building to hopeful resolution"

# Sci-fi trailer
prompt = "electronic cinematic, synthesizers, pulsing bass, futuristic atmospheric, tension building"
```

---

## Recommended Workflow

```
1. Generate LONG (90-120s) — more options for editing
2. Analyze with MusicAnalysisService — find best sections
3. Edit with MusicEditor — splice together your trailer
4. Re-analyze edited version — get precise beats
```

**Why not generate exact length?**
- 30s generation gives you exactly one option
- 120s generation lets you choose the best intro, best climax, etc.
- Real trailers are edited from longer scores

---

## Output: MusicTrack

```python
@dataclass
class MusicTrack:
    track_id: str          # Unique identifier
    file_path: str         # Local path to audio file
    url: str | None        # Remote URL if available
    duration: float        # Duration in seconds
    prompt: str | None     # Generation prompt used
    mood: MusicMood | None
    genre: MusicGenre | None
    analysis: MusicAnalysis | None  # Populated after analysis
```

---

## Error Handling

| Error | Cause | Recovery |
|-------|-------|----------|
| `HTTP 401` | Invalid API key | Check FAL_API_KEY in .env |
| `HTTP 403` | Terms not accepted | Use FalMusicGenerationService instead |
| `HTTP 422` | Invalid parameters | Check duration_ms range (3000-600000) |
| `HTTP 429` | Rate limited | Wait and retry |
| `HTTP 500` | Server error | Retry with simpler prompt |

---

## Configuration

Environment variables:
```bash
# Recommended: Fal.ai (no terms acceptance needed)
FAL_API_KEY=your_fal_key

# Alternative: Direct ElevenLabs (requires terms acceptance)
ELEVENLABS_API_KEY=your_key
ELEVENLABS_MUSIC_API_KEY=your_music_specific_key
```

---

## Related Tools

- **MusicAnalysisService**: Analyze generated track for beats/energy
- **MusicEditor**: Edit the generated track into trailer length
- **AudioMixer**: Apply volume automation and effects
