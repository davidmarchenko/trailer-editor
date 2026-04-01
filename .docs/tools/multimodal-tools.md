# Multimodal Tools

AI-powered audio and video analysis using Gemini's native multimodal capabilities.

> **Note**: These tools are only available when using Gemini as the LLM provider (`LLM_PROVIDER=gemini`).

## Overview

Unlike algorithmic analysis tools, multimodal tools actually **listen** to audio and **watch** video like a human would. They provide subjective, creative insights that complement technical analysis.

| Tool | Purpose |
|------|---------|
| `audio_listen` | Listen to music and describe mood/structure |
| `video_analyze_clip` | Watch video and describe content/mood |
| `trailer_review` | Review assembled trailer with feedback |
| `trailer_quality_check` | Pass/fail quality gate |

---

## audio_listen

Listen to a music track and describe what you hear.

### When to Use

- **At the START** of music analysis, before algorithmic tools
- To get the "vibe" and emotional feel
- To understand lyrics and vocal sections
- When algorithmic analysis doesn't capture what you want

### What It Provides

Unlike `music_analyze` (which extracts BPM, beats, segments):

- Overall **mood and feel**
- **Energy arc** description (not just numbers)
- **Key moments** for trailer use
- **Lyrics detection** and summary
- **Recommended sections** for different trailer parts

### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `audio_path` | string | Yes | Path to audio file (mp3, wav, etc.) |
| `focus` | string | No | Focus area: `structure`, `mood`, `trailer_moments`, `lyrics` |

### Example

```python
# Get overall feel
result = await audio_listen(audio_path="./output/music/track.mp3")

# Focus on finding trailer moments
result = await audio_listen(
    audio_path="./output/music/track.mp3",
    focus="trailer_moments"
)
```

### Response Format

```python
{
    "success": True,
    "description": "An atmospheric electronic track with a slow build...",
    "mood": "Tense and mysterious with moments of epicness",
    "structure": "0-30s: Atmospheric intro with synth pads. 30-60s: Beat kicks in...",
    "key_moments": [
        {"time": 15.0, "description": "First impact hit - great for reveal"},
        {"time": 45.0, "description": "Energy peak - climax moment"},
        {"time": 75.0, "description": "Drop to silence - before title"}
    ],
    "lyrics_detected": False,
    "lyrics_summary": None,
    "recommended_sections": [
        {"start": 0, "end": 15, "use_for": "Atmospheric intro"},
        {"start": 45, "end": 75, "use_for": "High-energy climax"},
        {"start": 85, "end": 95, "use_for": "Final title moment"}
    ],
    "raw_analysis": "Full model response text..."
}
```

### Workflow Example

```python
# 1. Listen first to understand the track
listen_result = await audio_listen(track_path)
print(f"Mood: {listen_result['mood']}")
print(f"Key moments: {listen_result['key_moments']}")

# 2. Then get precise technical data
analysis = await music_analyze(track_path)
print(f"BPM: {analysis.tempo}")
print(f"Beat count: {len(analysis.beats)}")

# 3. Combine insights for section selection
# Use listen_result recommendations as guide
# Use analysis.beats for exact cut points
```

---

## video_analyze_clip

Watch a video clip and describe its contents.

### When to Use

- To understand what's in footage before using it
- To match clips to trailer moments
- To assess clip quality and suitability

### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `video_path` | string | Yes | Path to video file |
| `focus` | string | No | Focus area: `content`, `mood`, `technical`, `trailer_use` |

### Example

```python
result = await video_analyze_clip(
    video_path="./footage/scene_01.mp4",
    focus="trailer_use"
)
```

### Response Format

```python
{
    "success": True,
    "description": "A wide shot of a city skyline at night...",
    "mood": "Atmospheric, slightly ominous",
    "action_level": "low",
    "key_moments": [
        {"time": 2.5, "description": "Lightning flash illuminates buildings"},
        {"time": 5.0, "description": "Camera slowly pushes in"}
    ],
    "suggested_use": "Opening establishing shot or transition moment",
    "technical_notes": [
        "1080p, clean footage",
        "Slight camera movement",
        "Good for 3-5 second shot"
    ],
    "raw_response": "..."
}
```

---

## trailer_review

Get detailed feedback on an assembled trailer.

### When to Use

- After assembling a complete trailer
- Before final export
- To identify specific improvements

### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `video_path` | string | Yes | Path to assembled trailer |
| `brief` | string | No | Original trailer brief for context |

### Example

```python
review = await trailer_review(
    video_path="./output/trailer_v1.mp4",
    brief="A tense thriller about a heist gone wrong"
)
```

### Response Format

```python
{
    "success": True,
    "overall_rating": 7,  # 1-10
    "strengths": [
        "Strong opening that establishes mood",
        "Good use of silence before title reveal",
        "Music sync on the action beats"
    ],
    "issues": [
        {"time": 15.0, "issue": "Cut feels slightly early - music hit is at 15.3s"},
        {"time": 32.0, "issue": "Shot holds too long, energy drops"},
        {"time": 45.0, "issue": "Jump cut between similar shots feels jarring"}
    ],
    "pacing_notes": "Good acceleration in the middle, but climax could be tighter",
    "audio_sync_notes": "Most cuts land on beats. The 25s transition is slightly off.",
    "energy_arc_notes": "Energy builds well but the dip at 30s breaks momentum",
    "suggestions": [
        "Tighten the climax section by 2-3 seconds",
        "Add a whoosh at 25s to cover the transition",
        "Consider swapping shots at 32s and 35s for better flow"
    ],
    "raw_response": "..."
}
```

---

## trailer_quality_check

Pass/fail quality gate for final output.

### When to Use

- Before delivering final trailer
- As automated quality check
- To catch obvious issues

### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `video_path` | string | Yes | Path to trailer |
| `checks` | array | No | Specific checks to run |

### Default Checks

- Audio/video sync
- No black frames (unless intentional)
- Audio levels consistent
- No jarring cuts
- Title card legible
- Proper ending

### Example

```python
qc = await trailer_quality_check(video_path="./output/final_trailer.mp4")

if qc["passed"]:
    print("Ready for delivery!")
else:
    for issue in qc["critical_issues"]:
        print(f"MUST FIX: {issue}")
```

### Response Format

```python
{
    "success": True,
    "passed": False,
    "score": 6,  # 1-10
    "critical_issues": [
        {"time": 28.5, "issue": "Audio cuts out for 0.5s"},
        {"time": 55.0, "issue": "Title text is partially cut off"}
    ],
    "warnings": [
        {"time": 12.0, "issue": "Very short shot (0.3s) may not register"},
        {"time": 40.0, "issue": "Audio peak close to clipping"}
    ],
    "notes": [
        "Overall pacing is good",
        "Music mix is well balanced",
        "Color grading is consistent"
    ],
    "raw_response": "..."
}
```

---

## Enabling Multimodal Tools

### Configuration

Set in `.env`:

```bash
LLM_PROVIDER=gemini
GEMINI_API_KEY=your-key-here
```

### Checking Availability

```python
from video_editor.services import GeminiMultimodalService

service = GeminiMultimodalService()
await service.connect()

if service.is_available:
    # Multimodal tools ready
    result = await audio_listen(path)
else:
    # Fallback to algorithmic analysis only
    result = await music_analyze(path)
```

### Graceful Degradation

When using Anthropic instead of Gemini, multimodal tools return:

```python
{
    "success": False,
    "error": "Multimodal analysis requires Gemini...",
    "hint": "Set LLM_PROVIDER=gemini in your .env file..."
}
```

The agent will automatically fall back to algorithmic tools.

---

## Best Practices

### Complementary Analysis

Multimodal and algorithmic tools complement each other:

| Multimodal | Algorithmic |
|------------|-------------|
| "Mood feels tense" | BPM: 95 |
| "Energy peaks around 45s" | Segment energy: 0.85 at 45.2s |
| "Great moment for title at 75s" | Beat at 74.98s |

Use multimodal for **understanding** and algorithmic for **precision**.

### Workflow

```
1. audio_listen → Understand the track
2. music_analyze → Get precise timing
3. Plan shots using both insights
4. Generate clips
5. Assemble trailer
6. trailer_review → Get feedback
7. Make adjustments
8. trailer_quality_check → Final gate
```

### Cost Considerations

Multimodal analysis uploads media to Gemini's servers:
- Files are cached for 24 hours
- Re-analyzing the same file is fast
- New files incur upload time

For iterative work, analyze once and work with the results.
