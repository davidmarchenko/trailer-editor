# Multimodal Tools

Multimodal tools use AI to watch video and listen to audio, providing human-like feedback on the trailer.

**Note:** These tools require Gemini as the LLM provider (`LLM_PROVIDER=gemini`). They use Gemini's audio and video understanding capabilities.

## Overview

| Tool | Purpose | Input |
|------|---------|-------|
| `audio_listen` | AI listens to audio and describes it | Audio file |
| `video_analyze_clip` | AI watches video and describes it | Video file |
| `trailer_review` | AI reviews full trailer with feedback | Trailer video |
| `trailer_qa_check` | Pass/fail quality check | Trailer video |

## audio_listen

AI listens to an audio file and provides detailed feedback.

### Use Cases

- Verify generated music matches the intended mood
- Check for audio quality issues
- Understand the structure before editing

### Parameters

```json
{
  "audio_path": "output/music/track.wav",
  "focus": "mood_and_structure"
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `audio_path` | string | Yes | Path to audio file |
| `focus` | string | No | What to focus on (see below) |

**Focus options:**
- `mood_and_structure` (default) - Overall feel and sections
- `technical_quality` - Artifacts, clipping, issues
- `beat_analysis` - Rhythm and tempo observations
- `trailer_suitability` - Is this good for trailers?

### Output

```json
{
  "success": true,
  "analysis": {
    "description": "An epic orchestral piece that builds from a quiet, mysterious opening...",
    "mood": "Starts mysterious, builds to triumphant",
    "structure": "Clear 3-part structure: intro (0-10s), build (10-25s), climax (25-30s)",
    "recommendations": [
      "The climax at 25s is perfect for the title reveal",
      "Consider cutting before the fade-out at 28s"
    ]
  }
}
```

### Example

```json
// After generating music, verify it matches expectations
{
  "audio_path": "output/music/generated_track.wav",
  "focus": "trailer_suitability"
}
```

---

## video_analyze_clip

AI watches a video clip and describes what it sees.

### Use Cases

- Verify placeholder content matches descriptions
- Check that footage fits the trailer style
- Understand clip content for editing decisions

### Parameters

```json
{
  "video_path": "output/clips/shot_01.mp4",
  "question": "Does this clip work for an action scene?"
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `video_path` | string | Yes | Path to video file |
| `question` | string | No | Specific question to answer |

### Output

```json
{
  "success": true,
  "analysis": {
    "description": "A wide shot of a city skyline at sunset, camera slowly panning left to right.",
    "duration": 4.5,
    "mood": "Contemplative, establishing",
    "answer": "This would work better for an establishing shot than action. Consider using for the opening."
  }
}
```

---

## trailer_review

AI watches the complete trailer and provides detailed creative feedback.

### Use Cases

- Get professional-level critique of the trailer
- Identify pacing issues
- Check audio-visual sync
- Receive specific improvement suggestions

### Parameters

```json
{
  "trailer_path": "output/trailer.mp4",
  "brief": "A tense psychological thriller about isolation"
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `trailer_path` | string | Yes | Path to trailer video |
| `brief` | string | Yes | Original trailer brief/prompt |

### Output

```json
{
  "success": true,
  "review": {
    "overall_rating": 7,
    "strengths": [
      "Strong music choice that builds tension effectively",
      "Good use of the climax for the title reveal",
      "Pacing in the first 15 seconds is well-controlled"
    ],
    "weaknesses": [
      "Cut at 12.5s feels slightly off the beat",
      "The ending is abrupt - consider a brief fade",
      "Shot 4 and 5 are too similar visually"
    ],
    "recommendations": [
      "Shift the cut at 12.5s to align with the downbeat at 12.8s",
      "Add a 0.5s fade-out at the end",
      "Replace shot 5 with something more dynamic"
    ],
    "audio_video_sync": "Generally good, minor issue at 12.5s",
    "matches_brief": true
  }
}
```

### Example Workflow

```
1. video_assemble → Creates first draft
2. trailer_review → Gets detailed feedback
3. (Make adjustments based on feedback)
4. video_assemble → Creates revised version
5. trailer_qa_check → Final verification
```

---

## trailer_qa_check

Performs a pass/fail quality check on the trailer.

### Use Cases

- Final verification before delivery
- Automated quality gate
- Catch critical issues

### Parameters

```json
{
  "trailer_path": "output/trailer.mp4",
  "brief": "A tense psychological thriller about isolation",
  "strict": false
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `trailer_path` | string | Yes | Path to trailer video |
| `brief` | string | Yes | Original trailer brief/prompt |
| `strict` | boolean | No | Use strict criteria (default: false) |

### Output

```json
{
  "success": true,
  "passed": true,
  "score": 85,
  "checks": {
    "audio_present": {"passed": true, "note": "Audio track present and audible"},
    "video_present": {"passed": true, "note": "Video content present"},
    "duration_correct": {"passed": true, "note": "Duration matches target (30.2s ≈ 30s)"},
    "sync_quality": {"passed": true, "note": "Audio-video sync is acceptable"},
    "no_artifacts": {"passed": true, "note": "No obvious glitches or artifacts"},
    "matches_mood": {"passed": true, "note": "Matches psychological thriller mood"},
    "professional_quality": {"passed": false, "note": "Cut at 12.5s slightly off beat"}
  },
  "blocking_issues": [],
  "warnings": ["Minor sync issue at 12.5s - not blocking"]
}
```

### Strict Mode

With `"strict": true`:
- Higher standards for professional quality
- Minor issues become blocking
- Recommended for final delivery

### QA Loop Pattern

The agent should use this pattern:

```
1. Create trailer
2. Run trailer_qa_check
3. If failed:
   - Read blocking_issues
   - Fix each issue
   - Re-create trailer
   - Go to step 2
4. If passed: Done
```

---

## Gemini File Upload

These tools upload files to Gemini's Files API for analysis. Key behaviors:

### File Processing

After upload, files need to reach ACTIVE state before they can be used. The tools handle this automatically by polling until ready.

Typical wait times:
- Audio files: 1-2 seconds
- Short video clips: 2-4 seconds
- Full trailers: 4-10 seconds

### Supported Formats

**Audio:**
- WAV, MP3, M4A, AAC, FLAC, OGG, OPUS

**Video:**
- MP4, MOV, AVI, MKV, WEBM, 3GP, M4V

### File Size Limits

- Maximum file size: 2GB
- Maximum video duration: ~10 minutes (for reasonable processing time)

### Caching

Audio files may be cached to avoid re-uploading. Video files are always re-uploaded since they change frequently during editing.

---

## When to Use Each Tool

| Situation | Tool |
|-----------|------|
| Just generated music | `audio_listen` |
| Checking a specific clip | `video_analyze_clip` |
| First draft complete | `trailer_review` |
| Before final delivery | `trailer_qa_check` |
| After making fixes | `trailer_qa_check` |

---

## Requirements

1. **Gemini as LLM provider:**
   ```bash
   LLM_PROVIDER=gemini
   ```

2. **Valid Gemini API key:**
   ```bash
   GEMINI_API_KEY=AIza...
   ```

3. **Multimodal-capable model:**
   ```bash
   GEMINI_MODEL=gemini-3-pro-preview
   ```

If using Anthropic, these tools will not work (Claude doesn't have audio/video analysis).

---

## Related

- [Configuration](../getting-started/configuration.md) - Setting up Gemini
- [Choosing LLM Provider](../guides/choosing-llm-provider.md) - Anthropic vs Gemini
- [Tool Index](../reference/tool-index.md) - All tools
