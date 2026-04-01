# Tool Improvements Plan

Based on Anthropic's best practices for agent tools, this plan outlines improvements to the Video Editor Agent's tool system.

## Executive Summary

| Improvement | Impact | Effort | Priority |
|-------------|--------|--------|----------|
| Add Tool Use Examples | 72% → 90% accuracy | High | 🔴 P0 |
| Consolidate Cut Point Tools | Reduce confusion | Medium | 🔴 P0 |
| Add response_format to heavy tools | Token efficiency | Low | 🟡 P1 |
| Improve weak descriptions | Better tool selection | Medium | 🟡 P1 |
| Review error messages | Actionable guidance | Low | 🟢 P2 |

---

## Phase 1: Consolidate Cut Point Tools

### Current State (6 overlapping tools)
```
music_get_cut_points     - Basic cut points in time range
music_get_beat_times     - Raw beat/downbeat timestamps
music_get_phrases        - Musical phrase boundaries
music_safe_cuts          - Cut points with quality scores
music_get_cut_pattern    - Consistent rhythm (every N beats)
music_get_dynamic_cuts   - Adaptive cuts based on density
```

### Target State (3 distinct tools)
```
music_get_beat_times     - KEEP: Foundational - raw beat grid data
music_get_phrases        - KEEP: Different purpose - phrase boundaries for splicing
music_get_cuts           - NEW: Unified cut point tool with strategy parameter
```

### New `music_get_cuts` Tool Design

```python
music_get_cuts(
    audio_path: str,
    target_duration: float,
    strategy: str = "dynamic",  # "dynamic", "pattern", "safe", "basic"
    # Strategy-specific options:
    base_rhythm: int = 4,           # For "pattern" strategy
    style: str = "adaptive",        # For "dynamic" strategy
    min_shot_duration: float = 0.3, # For "dynamic" strategy
    max_shot_duration: float = 8.0, # For "dynamic" strategy
    response_format: str = "concise" # "concise" or "detailed"
)
```

**Strategy descriptions:**
- `"dynamic"` (DEFAULT): Adapts to rhythmic density - faster during fills, slower during sparse sections
- `"pattern"`: Consistent rhythm - every N beats for locked-in feel (electronic/dance music)
- `"safe"`: Cut points ranked by quality score - avoids cutting during vocals/sustained notes
- `"basic"`: Simple cut points in time range

### Migration Plan
1. Create new unified `GetCutsTool` class
2. Add deprecation warnings to old tools
3. Update prompts to use new tool
4. Keep old tools for backwards compatibility (1 release cycle)
5. Remove deprecated tools in next major version

---

## Phase 2: Add response_format Parameter

### Tools to Update
| Tool | Returns | Concise Mode | Detailed Mode |
|------|---------|--------------|---------------|
| `music_get_cuts` (new) | Shot list | `durations_only` list | Full cut objects with metadata |
| `music_detect_onsets` | Onset times | Times + count only | Full onset objects with strength |
| `music_detect_accents` | Accent times | Times + priorities | Full accent objects |
| `music_detect_impacts` | Impact times | Times only | With confidence scores |
| `music_detect_builds` | Build/drop sections | Start/end times | With energy curves |

### Implementation Pattern
```python
@property
def input_schema(self) -> dict:
    return {
        "properties": {
            # ... existing params ...
            "response_format": {
                "type": "string",
                "enum": ["concise", "detailed"],
                "default": "concise",
                "description": "Output verbosity: 'concise' for minimal data, 'detailed' for full metadata"
            }
        }
    }

async def execute(self, ..., response_format: str = "concise") -> dict:
    result = await self._service.some_method(...)

    if response_format == "concise":
        return {
            "success": True,
            "count": len(result["items"]),
            "times": [item["time"] for item in result["items"]],
            "message": result["message"],
        }
    else:
        return result  # Full detailed response
```

---

## Phase 3: Add Tool Use Examples

### Example Format (per Anthropic guidelines)
- 1-5 realistic examples per tool
- Show minimal, partial, and full specification patterns
- Use realistic data (not generic placeholders)
- Focus on ambiguities not obvious from schema

### Tools Grouped by Complexity

**Simple Tools (1-2 examples):**
- `video_get_duration`
- `video_get_info`
- `placeholder_generate`
- `sfx_add_hit`, `sfx_add_whoosh`, etc.

**Medium Tools (2-3 examples):**
- `music_analyze`
- `music_get_beat_times`
- `music_detect_impacts`
- `music_detect_builds`
- `video_trim`
- `video_assemble`

**Complex Tools (3-5 examples):**
- `music_get_cuts` (new unified tool)
- `music_splice_sections`
- `music_mix_sfx`
- `validate_plan`
- `get_genre_guide`

### Example Template
```python
@property
def description(self) -> str:
    return """[One-line summary]

[Detailed explanation of what the tool does and WHY you'd use it]

EXAMPLES:

1. [Minimal usage - required params only]:
   tool_name(required_param="value")

2. [Common usage - typical workflow]:
   tool_name(
       required_param="value",
       common_option="setting"
   )

3. [Full specification - all options]:
   tool_name(
       required_param="value",
       option_a="setting",
       option_b=42,
       option_c=True
   )

WHEN TO USE:
- [Scenario 1]
- [Scenario 2]

WHEN NOT TO USE:
- [Anti-pattern 1] → Use [alternative] instead
"""
```

---

## Phase 4: Improve Weak Descriptions

### Tools Needing Expansion

**Critical (< 5 lines currently):**
| Tool | Current Issue | Improvement Needed |
|------|---------------|-------------------|
| `music_get_phrases` | Only 3 lines | Add use cases, examples, when to use |
| `music_detect_vocals` | Brief, no context | Explain why avoiding vocals matters |
| `music_find_similar` | Minimal | Show repetition detection use case |
| `sfx_add_hit` | Very brief | Explain intensity options, timing |
| `sfx_add_whoosh` | Very brief | Explain direction parameter |
| `sfx_add_suckback` | Very brief | Explain tension-building use |
| `sfx_add_drone` | Very brief | Explain tone options |

### Description Quality Checklist
Each tool description should have:
- [ ] One-line summary
- [ ] Detailed explanation (2-3 sentences)
- [ ] At least 1 concrete example
- [ ] "WHEN TO USE" section
- [ ] Parameter explanations for non-obvious options
- [ ] Related tools mentioned (e.g., "See also: music_detect_impacts")

---

## Phase 5: Update Agent Prompts

### Changes to prompts.py

1. **Update tool list** to reference new `music_get_cuts` tool
2. **Update workflow guidance** to use consolidated tool
3. **Add examples** in the prompt showing tool usage patterns
4. **Update RULE 4** sections to reference new strategy options

### Specific Updates
```
BEFORE:
- `music_get_cut_pattern` - for rhythmic music
- `music_get_dynamic_cuts` - for variable music

AFTER:
- `music_get_cuts(strategy="pattern")` - for steady rhythmic music
- `music_get_cuts(strategy="dynamic")` - for variable/complex music
```

---

## Phase 6: Error Message Audit

### Current Pattern (Good)
```python
return {
    "success": False,
    "error": str(e),
    "hint": "Make sure the audio file exists and is a valid format.",
}
```

### Improvements
1. Add specific remediation steps
2. Reference related tools when appropriate
3. Include example of correct usage

```python
return {
    "success": False,
    "error": f"Audio file not found: {audio_path}",
    "hint": "Verify the path exists. If analyzing spliced audio, ensure music_splice_sections completed first.",
    "example": "music_analyze(audio_path='/path/to/your/audio.wav')",
    "related_tools": ["music_splice_sections", "music_extract_section"],
}
```

---

## Implementation Order

### Day 1: Foundation
1. [ ] Create new `GetCutsTool` class with all strategies
2. [ ] Add response_format to `GetCutsTool`
3. [ ] Add comprehensive examples to `GetCutsTool`
4. [ ] Update `__init__.py` exports
5. [ ] Update `core.py` registration

### Day 2: Analysis Tools
6. [ ] Add response_format to `music_detect_onsets`
7. [ ] Add response_format to `music_detect_accents`
8. [ ] Add response_format to `music_detect_impacts`
9. [ ] Add response_format to `music_detect_builds`
10. [ ] Add examples to all analysis tools

### Day 3: Editing & SFX Tools
11. [ ] Add examples to `music_splice_sections`
12. [ ] Add examples to `music_extract_section`
13. [ ] Improve all SFX tool descriptions + examples
14. [ ] Add examples to mixing tools

### Day 4: Assembly & Meta Tools
15. [ ] Add examples to `video_assemble`
16. [ ] Add examples to `validate_plan`
17. [ ] Add examples to `get_genre_guide`
18. [ ] Improve placeholder tool descriptions

### Day 5: Prompts & Cleanup
19. [ ] Update prompts.py with new tool references
20. [ ] Add deprecation warnings to old cut tools
21. [ ] Audit all error messages
22. [ ] Test full workflow with new tools

---

## Success Metrics

After implementation, we should see:
- [ ] Tool count reduced from 45 to ~42 (net -3 after consolidation)
- [ ] All tools have at least 1 concrete example
- [ ] Heavy tools have response_format option
- [ ] All descriptions pass quality checklist
- [ ] Agent can complete trailer workflow using new consolidated tools

---

## Files to Modify

```
video_editor/tools/music_tools.py      # Major changes - consolidation + examples
video_editor/tools/meta_tools.py       # Add examples
video_editor/tools/assembly_tools.py   # Add examples
video_editor/tools/placeholder_tools.py # Improve descriptions + examples
video_editor/tools/content_agent_tools.py # Add examples
video_editor/tools/__init__.py         # Update exports
video_editor/agent/core.py             # Update registrations
video_editor/agent/prompts.py          # Update tool references
video_editor/services/music_analysis_service.py # Add response_format support
```
