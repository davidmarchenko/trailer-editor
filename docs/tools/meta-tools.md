# Meta Tools

Meta tools help the agent discover capabilities, validate plans, and get domain-specific guidance.

## Overview

| Tool | Purpose | When to Use |
|------|---------|-------------|
| `search_tools` | Find tools by keyword | Discovering capabilities |
| `validate_plan` | Check editing plan | Before executing a plan |

## search_tools

Searches for tools by keyword or description.

### Use Cases

- Agent discovering what tools are available
- Finding the right tool for a task
- Exploring capabilities

### Parameters

```json
{
  "query": "beat detection",
  "category": "music"
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `query` | string | Yes | Search keywords |
| `category` | string | No | Filter by category |

### Output

```json
{
  "success": true,
  "tools": [
    {
      "name": "music_get_beat_times",
      "description": "Get exact timestamps of all beats in an audio file",
      "category": "music",
      "tags": ["beats", "tempo", "timing"]
    },
    {
      "name": "music_detect_onsets",
      "description": "Detect individual note/sound onsets",
      "category": "music",
      "tags": ["onsets", "detection", "timing"]
    }
  ],
  "total_found": 2
}
```

### Available Categories

- `music` - Music generation, analysis, editing
- `video` - Video assembly and manipulation
- `footage` - Content generation
- `placeholder` - Preview clip generation
- `multimodal` - AI-powered review
- `meta` - This category

### Example Searches

```json
// Find cut point tools
{"query": "cut points"}

// Find tools for transitions
{"query": "transition whoosh"}

// Find all mixing tools
{"query": "mix", "category": "music"}

// Find review tools
{"query": "review quality check"}
```

---

## validate_plan

Validates an editing plan before execution.

### Use Cases

- Checking that a plan is complete
- Verifying tool sequence makes sense
- Catching common mistakes

### Parameters

```json
{
  "plan": {
    "steps": [
      {"tool": "music_generate", "params": {"mood": "epic", "duration_seconds": 30}},
      {"tool": "music_analyze", "params": {"audio_path": "output/music/track.wav"}},
      {"tool": "music_get_cuts", "params": {"audio_path": "output/music/track.wav"}},
      {"tool": "placeholder_generate_batch", "params": {"descriptions": [...]}},
      {"tool": "video_assemble", "params": {"clips": [...], "audio_path": "..."}}
    ],
    "target_duration": 30,
    "brief": "Epic fantasy trailer"
  }
}
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `plan` | object | Yes | The plan to validate |

### Plan Format

```json
{
  "steps": [
    {
      "tool": "tool_name",
      "params": { /* tool parameters */ },
      "depends_on": [0, 1]  // Optional: indices of prerequisite steps
    }
  ],
  "target_duration": 30,
  "brief": "Description of the trailer"
}
```

### Output

```json
{
  "success": true,
  "valid": true,
  "warnings": [],
  "errors": [],
  "suggestions": [
    "Add trailer_review step after assembly for quality feedback"
  ]
}
```

### Validation Checks

The tool checks for:

| Check | Description |
|-------|-------------|
| **Tool existence** | All tool names are valid |
| **Parameter completeness** | Required params are provided |
| **Dependency order** | Tools are called in correct order |
| **File references** | Output paths match input paths |
| **Duration consistency** | Durations align across steps |

### Common Errors

```json
{
  "valid": false,
  "errors": [
    "music_analyze called before music_generate - no audio file exists",
    "video_assemble references clips that weren't generated",
    "Target duration (30s) doesn't match music duration (45s)"
  ]
}
```

### Example

```json
// Validate a simple plan
{
  "plan": {
    "steps": [
      {"tool": "music_generate", "params": {"mood": "tense", "duration_seconds": 30}},
      {"tool": "music_analyze", "params": {"audio_path": "output/music/track.wav"}},
      {"tool": "video_assemble", "params": {"clips": [], "audio_path": "output/music/track.wav"}}
    ],
    "target_duration": 30,
    "brief": "Horror trailer"
  }
}
```

**Output:**
```json
{
  "valid": false,
  "errors": [
    "video_assemble has empty clips array - no visuals to assemble"
  ],
  "warnings": [
    "No cut point tool - video_assemble needs clip timing"
  ]
}
```

---

## When Meta Tools Are Used

### Agent Startup

The agent may use `search_tools` to understand available capabilities when starting a new task.

### Plan Validation

Before executing a complex multi-step plan, `validate_plan` catches errors early.

### Discovery

When the agent needs a capability it hasn't used before, `search_tools` finds relevant tools.

---

## Related

- [Tools Overview](overview.md) - How tools work
- [Tool Index](../reference/tool-index.md) - All available tools
- [Trailer Structure](../concepts/trailer-structure.md) - Genre pacing patterns
