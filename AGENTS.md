# Video Editor Agent

> Creative tools for AI-generated video trailers. You have full creative freedom—these are building blocks, not a rigid pipeline.

**IMPORTANT**: Consult `.docs/tools/` for detailed tool specifications. Prefer retrieval over assumptions.

## Tool Index

| Need to... | Tool/Service | Docs |
|------------|--------------|------|
| Generate music (90s+) | `music_generate` | [music-generation.md](.docs/tools/music-generation.md) |
| Analyze beats/energy | `music_analyze` | [music-analysis.md](.docs/tools/music-analysis.md) |
| Extract section from track | `music_extract_section` | [music-editor.md](.docs/tools/music-editor.md) |
| Splice sections together | `music_splice` | [music-editor.md](.docs/tools/music-editor.md) |
| Time-stretch to fit | `music_time_stretch` | [music-editor.md](.docs/tools/music-editor.md) |
| Add tension riser | `sfx_add_riser` | [sound-effects.md](.docs/tools/sound-effects.md) |
| Add impact hits | `sfx_add_hit` | [sound-effects.md](.docs/tools/sound-effects.md) |
| Add whooshes | `sfx_add_whoosh` | [sound-effects.md](.docs/tools/sound-effects.md) |
| Add suckback | `sfx_add_suckback` | [sound-effects.md](.docs/tools/sound-effects.md) |
| Mix SFX into track | `music_mix_sfx` | [sound-effects.md](.docs/tools/sound-effects.md) |
| Generate placeholder clips | `placeholder_generate_batch` | [placeholder-tools.md](.docs/tools/placeholder-tools.md) |
| Assemble final video | `video_assemble` | [assembly-service.md](.docs/tools/assembly-service.md) |
| Listen to music (Gemini) | `audio_listen` | [multimodal-tools.md](.docs/tools/multimodal-tools.md) |
| Review trailer (Gemini) | `trailer_review` | [multimodal-tools.md](.docs/tools/multimodal-tools.md) |
| Search for tools | `search_tools` | [meta-tools.md](.docs/tools/meta-tools.md) |
| Validate plan | `validate_plan` | [meta-tools.md](.docs/tools/meta-tools.md) |
| Get genre guide | `get_genre_guide` | [meta-tools.md](.docs/tools/meta-tools.md) |

## Creative Workflow

You have creative freedom. Here's one effective pattern—adapt as needed:

```
1. GET GENRE GUIDE  — Understand genre conventions first
2. GENERATE music   — Create 90-120s (more than you need)
3. ANALYZE it       — Find energy peaks, interesting sections, tempo
4. LISTEN to it     — (Gemini only) Get mood/feel insights
5. DECIDE your arc  — Which sections tell your story?
6. SPLICE music     — Combine sections with crossfades
7. RE-ANALYZE       — Get precise beats for edited version
8. PLAN visuals     — Map shots to energy, not just beats
9. VALIDATE plan    — Check math and content before generating
10. GENERATE clips  — Placeholders or real footage
11. ADD SFX         — Hits, whooshes, drones for impact
12. MIX audio       — Layer tracks, adjust volumes
13. ASSEMBLE        — Final video with transitions
14. REVIEW          — (Gemini only) Get feedback, iterate
```

### Key Insight: Music Drives the Edit

Real trailers don't generate exactly 30 seconds of music. They:
1. Start with a longer piece (90-120 seconds)
2. Find the best sections for their story
3. Edit the music to create the arc they want
4. Cut visuals to match

You should do the same.

---

## Music Analysis Concepts

| Term | Meaning | Use For |
|------|---------|---------|
| **Tempo (BPM)** | Beats per minute | Calculating cut intervals |
| **Beats** | Regular pulse timestamps | Potential cut points |
| **Downbeats** | Strong beats (beat 1 of measure) | Best cut points |
| **Segments** | Structural sections | Understanding energy arc |
| **Energy curve** | Intensity over time (0.0-1.0) | Planning visual intensity |
| **Cut points** | Recommended edit locations | Natural transition moments |
| **Onsets** | Sound attack points | Dynamic cut points |
| **Accents** | Emphasized moments | Impact points |

### Energy-Based Decision Making

```
Energy 0.0-0.3: Quiet, atmospheric → Long shots, slow pacing
Energy 0.3-0.6: Building tension → Medium pacing, rising intensity
Energy 0.6-0.8: High intensity → Faster cuts, dynamic visuals
Energy 0.8-1.0: Peak/climax → Rapid cuts, maximum impact
```

---

## Pacing Guidelines

Pacing should vary with intent, not follow arbitrary rules:

| Section | Typical Pacing | Shot Duration | Why |
|---------|---------------|---------------|-----|
| Intro | Slow | 3-6 seconds | Let audience absorb |
| Build | Accelerating | 2-4 → 1-2 seconds | Create momentum |
| Climax | Rapid | 0.5-1 seconds | Maximum energy |
| Resolve | Decelerating | 2-4 seconds | Let it breathe |

**But these are guidelines, not rules.** A horror trailer might hold a single shot for 10 seconds to build dread. A comedy might cut rapidly in the intro. Follow your creative intent.

---

## Services Overview

### Music Generation (`music_generate`)
Generate instrumental tracks via FAL/ElevenLabs API.
- Generate 90-120s to give yourself editing options
- Specify mood, genre, and prompt for style

### Music Analysis (`music_analyze`)
Analyze audio for beats, tempo, energy, and structure.
- Returns beats, segments, energy curve
- Use for precise timing data

### Music Editing (`music_extract_section`, `music_splice`, etc.)
Creative audio editing tools.
- `music_extract_section`: Pull a time range from a track
- `music_splice`: Combine multiple sections with crossfades
- `music_time_stretch`: Fit audio to exact duration (preserves pitch)
- `music_insert_silence`: Create dramatic pauses

### Sound Effects (`sfx_add_hit`, `sfx_add_whoosh`, etc.)
Professional trailer sound design.
- `sfx_add_hit`: Impact/boom sounds for reveals
- `sfx_add_whoosh`: Transition sounds for cuts
- `sfx_add_suckback`: Reverse suction before big moments
- `sfx_add_drone`: Sustained tension tones
- `sfx_add_riser`: Building frequency sweeps

### Audio Mixing (`music_mix_sfx`, `music_layer_tracks`, etc.)
Professional audio processing.
- Mix SFX into music tracks
- Layer multiple audio tracks
- Volume automation and ducking

### Placeholder Clips (`placeholder_generate`, `placeholder_generate_batch`)
Generate colored video clips with labels for preview mode.
- Fast iteration on structure
- No API costs for footage

### Assembly (`video_assemble`)
Final video composition.
- Combines video clips with transitions
- Mixes in audio track
- Applies fade in/out

### Multimodal (Gemini only)
AI-powered analysis using Gemini's native capabilities.
- `audio_listen`: Listen to music and describe mood/structure
- `video_analyze_clip`: Watch video and describe content
- `trailer_review`: Get detailed feedback on assembled trailer
- `trailer_quality_check`: Pass/fail quality gate

---

## Meta Tools

### `search_tools`
Find tools by capability, category, or keyword.
```python
search_tools(query="generate")  # Find generation tools
search_tools(category="music")   # List all music tools
search_tools(list_all=True)      # See all 45+ tools
```

### `validate_plan`
Verify your plan before execution:
- Shot durations sum to music duration
- Time stretch within acceptable range
- Has title cards, black screens
- No generic labels
- Final title long enough (5-10s)

### `get_genre_guide`
Get genre-specific conventions:
- Pacing and shot count ranges
- Music mood recommendations
- SFX usage patterns
- Ending patterns

---

## Error Handling

Errors include actionable `hint` fields. Common patterns:

| Error | Likely Cause | Recovery |
|-------|--------------|----------|
| `MusicGenerationError` | API key or quota | Check FAL_API_KEY in .env |
| `MusicAnalysisError` | Audio file issue | Verify file exists and is valid |
| `AssemblyError` | FFmpeg issue | Ensure FFmpeg is installed |
| Beat detection sparse | Atmospheric music | Use tempo-based cuts as fallback |

### Recovery Pattern
```python
try:
    result = await tool.execute(...)
except ServiceError as e:
    # 1. Check e.hint for guidance
    # 2. Simplify parameters and retry
    # 3. Try alternative approach
```

---

## File Locations

```
video_editor/
├── services/           # Service implementations
│   ├── music_generation_service.py
│   ├── music_analysis_service.py
│   ├── music_editor.py
│   ├── audio_mixer.py
│   ├── color_clip_generator.py
│   ├── assembly_service.py
│   └── multimodal_service.py
├── tools/              # Tool wrappers
│   ├── music_tools.py
│   ├── assembly_tools.py
│   ├── meta_tools.py
│   ├── placeholder_tools.py
│   └── multimodal_tools.py
├── models/             # Data models
│   ├── music.py
│   └── assembly.py
├── llm/                # LLM clients
│   └── clients.py      # Anthropic & Gemini
└── config/
    └── settings.py

.docs/
├── tools/              # Detailed tool documentation
├── workflows/          # End-to-end examples
├── llm-providers.md    # Gemini vs Anthropic guide
└── cli.md              # Command line usage
```

---

## Response Formats

Some methods support `response_format` parameter:
- `"concise"`: Summary only, saves tokens
- `"detailed"`: Full data including all timestamps

Use concise for exploration, detailed when you need specific values.

---

## Tool Categories

| Category | Prefix | Count | Purpose |
|----------|--------|-------|---------|
| Music | `music_` | 25+ | Generation, analysis, editing |
| SFX | `sfx_` | 5 | Sound effects |
| Video | `video_` | 4 | Assembly, trimming |
| Placeholder | `placeholder_` | 2 | Preview clips |
| Footage | `footage_` | 3 | Content Agent |
| Meta | N/A | 3 | Tool discovery, validation |
| Multimodal | `audio_`, `video_`, `trailer_` | 4 | Gemini analysis |

Total: **45+ tools**

Use `search_tools(list_all=True)` to see the complete list.
