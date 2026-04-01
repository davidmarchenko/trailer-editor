# Tools Overview

The Trailer Editor Agent uses specialized tools to create trailers. This document explains how the tool system works and how to find the right tool for any task.

## What Are Tools?

Tools are functions that the LLM agent can call to perform specific operations. Each tool has:

- **Name** - A unique identifier (e.g., `music_analyze`)
- **Description** - What the tool does
- **Input schema** - Parameters it accepts
- **Output** - Results it returns (typically a dict with `success` and data fields)

The agent decides which tools to call based on the current task and the tool descriptions.

## Tool Categories

Tools are organized by category for easier discovery:

| Category | Count | Purpose |
|----------|-------|---------|
| Music Generation | 3 | Create soundtracks |
| Music Analysis | 12 | Analyze tempo, beats, structure |
| Music Editing | 5 | Splice, extract, stretch audio |
| Cut Point Tools | 5 | Find optimal edit points |
| Audio Mixing | 2 | Combine and layer audio |
| Video Assembly | 4 | Build final trailer |
| Placeholder | 2 | Generate preview clips |
| Footage | 3 | Generate real video content |
| Multimodal | 4 | AI-powered review |
| Meta | 2 | Tool search, validation |

## Tool Naming Convention

Tools follow a consistent naming pattern:

```
{category}_{action}
```

Examples:
- `music_generate` - Generate music
- `music_analyze` - Analyze music
- `video_assemble` - Assemble video clips

**Prefixes:**
- `music_` - Music operations (generation, analysis, editing)
- `video_` - Video operations
- `footage_` - Content generation
- `placeholder_` - Preview clip generation

## Finding the Right Tool

### Use search_tools

The agent has a `search_tools` tool that finds tools by keyword:

```
search_tools(query="beat detection")
```

Returns:
```json
{
  "success": true,
  "tools": [
    {"name": "music_get_beat_times", "description": "..."},
    {"name": "music_detect_onsets", "description": "..."}
  ]
}
```

### Decision Tree

**Need to create music?**
→ `music_check_available` (verify service is ready)
→ `music_generate` (or use `--music` flag with existing track)

**Need to understand the music?**
→ `music_analyze` (get tempo, beats, structure)
→ `music_get_beat_times` (exact beat timestamps)
→ `music_detect_builds` (find energy changes)

**Need to edit music?**
→ `music_extract_section` (cut a portion)
→ `music_splice_sections` (combine parts)
→ `music_insert_silence` (add pauses)
→ `music_delay_start` (needle drop effect)

**Need cut points for video?**
→ `music_get_cuts` (unified interface, recommended)
→ `music_get_cut_points` (simple beat-based)
→ `music_get_dynamic_cuts` (energy-adaptive)

**Need to mix audio?**
→ `music_duck_at` (lower music at points)
→ `music_layer_tracks` (blend multiple tracks)

**Need to assemble video?**
→ `video_assemble` (build final trailer)
→ `video_trim` (cut clips)
→ `video_get_info` (inspect files)

**Need placeholder clips?**
→ `placeholder_generate` (single clip)
→ `placeholder_generate_batch` (multiple clips)

**Need to review the result?**
→ `trailer_review` (AI watches and critiques)
→ `trailer_qa_check` (pass/fail quality check)

## Tool Input/Output Format

### Input

Tools accept keyword arguments matching their input schema:

```python
await tools.execute("music_analyze", {
    "audio_path": "output/music/track.wav"
})
```

### Output

Tools return a dictionary with at least:

```json
{
  "success": true,
  // ... tool-specific data
}
```

On error:

```json
{
  "success": false,
  "error": "Description of what went wrong",
  "hint": "Suggestion for how to fix it"
}
```

## Commonly Used Tool Chains

### Basic Trailer Flow

1. `music_generate` - Create soundtrack
2. `music_analyze` - Get tempo and structure
3. `audio_listen` - AI listens for quality (Gemini)
4. `music_get_cuts` - Find edit points
5. `placeholder_generate_batch` - Create preview clips
6. `video_assemble` - Build trailer
7. `trailer_review` - AI reviews result (Gemini)

### Music Editing Flow

1. `music_analyze` - Understand the track
2. `music_extract_section` - Get the best 30 seconds
3. `music_splice_sections` - Combine intro + climax
4. `music_delay_start` - Add needle drop

### Review and Iterate Flow

1. `video_assemble` - Create first draft
2. `trailer_review` - Get AI feedback
3. `trailer_qa_check` - Verify quality
4. (fix issues based on feedback)
5. `video_assemble` - Create revised version
6. `trailer_qa_check` - Verify fixes

## Tool Documentation

Detailed documentation for each tool category:

- [Music Generation](music-generation.md) - Creating soundtracks
- [Music Analysis](music-analysis.md) - Understanding audio
- [Music Editing](music-editing.md) - Splicing and editing
- [Cut Point Tools](cut-point-tools.md) - Finding edit points
- [Audio Mixing](audio-mixing.md) - Combining tracks
- [Video Assembly](video-assembly.md) - Building trailers
- [Multimodal Tools](multimodal-tools.md) - AI-powered review
- [Meta Tools](meta-tools.md) - Tool search and validation

## Related

- [Tool Index](../reference/tool-index.md) - Alphabetical list of all tools
- [Architecture: Tool System](../architecture/tool-system.md) - How tools work internally
- [Development: Adding Tools](../development/adding-tools.md) - Creating new tools
