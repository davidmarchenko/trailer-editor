# Meta Tools

Tools for discovering capabilities and validating plans before execution.

## Overview

| Tool | Purpose |
|------|---------|
| `search_tools` | Find tools by capability, category, or keyword |
| `validate_plan` | Verify trailer plan is mathematically sound |
| `get_genre_guide` | Get genre-specific trailer conventions |

---

## search_tools

Search available tools by capability, category, or keyword.

### When to Use

- When you're unsure which tool to use for a task
- To explore available capabilities
- When the tool count is large (40+ tools)

### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `query` | string | No | Text search in tool names, descriptions, tags |
| `category` | string | No | Filter by: `music`, `video`, `footage`, `meta` |
| `list_all` | boolean | No | List all available tools (ignores filters) |

### Examples

```python
# Find tools for generating audio
search_tools(query="generate")
# Returns: music_generate, placeholder_generate, footage_generate

# List all music tools
search_tools(category="music")
# Returns: 25+ music-related tools

# See everything
search_tools(list_all=True)
# Returns: All 40+ tools grouped by category
```

### Response Format

```python
{
    "success": True,
    "matches": 5,
    "tools": [
        {
            "name": "music_generate",
            "category": "music",
            "tags": ["generate", "music", "elevenlabs"],
            "description": "Generate instrumental music..."
        },
        # ...
    ]
}
```

---

## validate_plan

Validate a trailer plan before execution. Catches errors early to avoid wasting time generating clips.

### What It Checks

1. **Duration math** - Shot durations sum to music duration
2. **Time stretch** - Warns if stretch > 5% (sounds bad)
3. **Required elements** - Has title card, black screens
4. **Generic labels** - Catches vague labels like "action shot"
5. **Shot length** - Warns on very short (<0.5s) or long (>8s) shots
6. **Rounded durations** - Warns if not using exact beat times
7. **Final title duration** - Final title should be 5-10s
8. **Content ratio** - At least 80% should be real content

### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `target_duration` | number | Yes | Target trailer duration in seconds |
| `music_duration` | number | Yes | Duration of your spliced music |
| `shots` | array | Yes | List of shots with labels and durations |
| `planning_to_stretch` | boolean | No | Set true if you plan to time-stretch (discouraged) |

### Shot Format

```python
{
    "label": "WIDE: Storm clouds gather over ruined city",
    "duration": 2.347  # Use EXACT beat times, not rounded
}
```

### Examples

```python
# Validate a plan
result = await validate_plan(
    target_duration=60,
    music_duration=59.7,
    shots=[
        {"label": "WIDE: Storm clouds gather", "duration": 3.902},
        {"label": "CLOSE: Hero's determined face", "duration": 1.951},
        {"label": "ACTION: Car chase through streets", "duration": 2.347},
        {"label": "BLACK: Fade to silence", "duration": 1.5},
        {"label": "TITLE: THE HEIST", "duration": 7.0},
        {"label": "COMING SOON", "duration": 4.0},
    ]
)
```

### Response Format

```python
# Valid plan
{
    "valid": True,
    "target_duration": 60,
    "music_duration": 59.7,
    "total_shot_duration": 59.7,
    "shot_count": 15,
    "stretch_percent": 0.5,
    "message": "✓ Plan looks good! Durations match and stretch is acceptable."
}

# Invalid plan
{
    "valid": False,
    "issues": [
        "🚨 DURATION TOO SHORT: Music is 45.0s but target is 60.0s...",
        "Generic labels detected: ['action shot', 'scene 2']...",
    ],
    "warnings": [
        "No black/pause screens. Consider adding dramatic pauses.",
        "Many durations look rounded (8/15). Are you using EXACT beat times?"
    ],
    "message": "❌ Plan has 2 issue(s) that must be fixed before execution."
}
```

### Common Issues

| Issue | Meaning | Fix |
|-------|---------|-----|
| Duration too short | Music doesn't reach target | Select more/longer music sections |
| Generic labels | Vague descriptions | Use vivid labels like "WIDE: Storm clouds" |
| Rounded durations | Not using beat times | Use exact timestamps: 2.347s not 2.5s |
| Final title too short | Title card under 5s | Extend to 5-10 seconds |
| Too many title cards | Over 20% title cards | Add more content shots |

---

## get_genre_guide

Get genre-specific trailer conventions and guidance.

### When to Use

- At the START of planning, to understand genre expectations
- When unsure about pacing, music mood, or sound design

### Available Genres

- `action` / `thriller`
- `horror`
- `comedy`
- `drama`
- `romance`
- `sci-fi` / `fantasy`
- `documentary`

### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `genre` | string | Yes | Genre name |
| `duration_seconds` | number | No | Target duration for scaled recommendations (default: 60) |

### Example

```python
guide = await get_genre_guide(genre="horror", duration_seconds=60)
```

### Response Format

```python
{
    "success": True,
    "genre": "Horror",
    "description": "Slow burn, tension, dread, jump scares",
    "principles": [
        "Horror is about what you DON'T show",
        "Silence is more terrifying than noise",
        "Build dread through anticipation, not action",
        # ...
    ],
    "pacing": {
        "shot_count_range": [10, 18],
        "avg_shot_duration_range": [2.0, 4.0],
        "escalation_pattern": "Slow burn → tense middle → release at end"
    },
    "music": {
        "recommended_moods": ["tense", "dark", "mysterious"],
        "energy_curve": "Low and ominous → builds slowly → drops to nothing",
        "use_silence": True,
        "silence_placement": "Before scares, during reveals"
    },
    "sound_effects": {
        "hit_usage": "Minimal - only for jump scares",
        "drone_tone": "dark",
        "overall_intensity": "Low ambient, sudden spikes"
    },
    "ending": {
        "pattern": "Silence → final scare → title",
        "final_shot_type": "Ominous reveal or jump"
    },
    "reference_examples": [],
    "key_notes": [
        "NOT an action trailer - avoid rapid cuts",
        "Dread > shock",
        "Let shots breathe and build tension"
    ],
    "guidance": "For a 60s horror trailer: Start with 10-15s of atmosphere..."
}
```

### Genre Comparison

| Genre | Pacing | Silence | Hits | Ending |
|-------|--------|---------|------|--------|
| Action | Fast, accelerating | Brief before title | Heavy throughout | Big boom + title |
| Horror | Slow, deliberate | Extensive | Minimal, only scares | Silence → jump → title |
| Comedy | Upbeat, rhythmic | None | Light, playful | Laugh + title |
| Drama | Emotional waves | At key moments | Subtle | Emotional peak → title |
| Sci-Fi | Building wonder | Before reveals | Medium, epic | Grand reveal + title |

---

## Best Practices

### Planning Workflow

1. **Start with genre guide**
   ```python
   guide = await get_genre_guide(genre="action")
   ```

2. **Generate and analyze music**
   ```python
   track = await music_generate(...)
   analysis = await music_analyze(track.path)
   ```

3. **Plan shots aligned to beats**
   - Use exact beat timestamps
   - Follow genre pacing guidelines

4. **Validate before generating**
   ```python
   result = await validate_plan(
       target_duration=60,
       music_duration=spliced.duration,
       shots=planned_shots
   )

   if not result["valid"]:
       # Fix issues before proceeding
       for issue in result["issues"]:
           print(f"FIX: {issue}")
   ```

5. **Only then generate clips**
   - After validation passes
   - Using exact durations from plan

### Tool Discovery

When unsure what tools exist:

```python
# Browse by category
search_tools(category="music")
search_tools(category="video")

# Search by task
search_tools(query="cut points")
search_tools(query="sound effects")

# See everything
search_tools(list_all=True)
```
