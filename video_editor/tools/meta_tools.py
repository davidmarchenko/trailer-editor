"""Meta-tools for tool discovery and management.

These tools help the agent discover and understand available tools:
- search_tools: Find tools by capability, category, or keyword
- validate_plan: Verify a trailer plan before execution
"""

from typing import Optional

import structlog

from video_editor.tools.base import BaseTool, ToolCategory, ToolRegistry

logger = structlog.get_logger(__name__)


class SearchToolsTool(BaseTool):
    """Search available tools by capability, category, or keyword.

    This meta-tool helps agents find the right tool when the tool count
    grows large (15+ tools). Per Anthropic's guidelines, this is preferred
    over exposing all tools at once.
    """

    def __init__(self, registry: ToolRegistry):
        self._registry = registry

    @property
    def name(self) -> str:
        return "search_tools"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.META

    @property
    def tags(self) -> list[str]:
        return ["search", "find", "help", "discover", "tools", "capabilities"]

    @property
    def description(self) -> str:
        return """Search available tools by capability, category, or keyword.

Use this to find the right tool for a task. Search by:
- query: Text search in tool names, descriptions, and tags
- category: Filter by 'music', 'video', or 'footage'
- list_all: Set true to list all available tools

Examples:
- search_tools(query="generate") → finds music_generate, footage_generate
- search_tools(category="music") → lists all music tools
- search_tools(query="trim cut") → finds video_trim"""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Text to search in tool names, descriptions, and tags",
                },
                "category": {
                    "type": "string",
                    "enum": ["music", "video", "footage", "meta"],
                    "description": "Filter by tool category",
                },
                "list_all": {
                    "type": "boolean",
                    "default": False,
                    "description": "List all available tools (ignores other filters)",
                },
            },
            "required": [],
        }

    async def execute(
        self,
        query: Optional[str] = None,
        category: Optional[str] = None,
        list_all: bool = False,
    ) -> dict:
        """Search tools and return matching results."""

        if list_all:
            # Return all tools grouped by category
            categories = self._registry.list_categories()
            all_tools = []

            for tool in self._registry:
                all_tools.append({
                    "name": tool.name,
                    "category": tool.category.value if tool.category else "uncategorized",
                    "description": (
                        tool.description[:80] + "..."
                        if len(tool.description) > 80
                        else tool.description.split("\n")[0]
                    ),
                })

            return {
                "success": True,
                "total_tools": len(all_tools),
                "categories": categories,
                "tools": sorted(all_tools, key=lambda t: (t["category"], t["name"])),
            }

        # Parse category enum if provided
        category_enum = None
        if category:
            try:
                category_enum = ToolCategory(category)
            except ValueError:
                return {
                    "success": False,
                    "error": f"Invalid category: {category}",
                    "hint": "Valid categories: music, video, footage, meta",
                }

        # Search with filters
        results = self._registry.search(
            query=query,
            category=category_enum,
        )

        if not results:
            hint = "Try a different search term or use list_all=true to see all tools."
            if query:
                hint = f"No tools match '{query}'. " + hint

            return {
                "success": True,
                "matches": 0,
                "tools": [],
                "hint": hint,
            }

        return {
            "success": True,
            "matches": len(results),
            "tools": [
                {
                    "name": r.name,
                    "category": r.category.value if r.category else None,
                    "tags": r.tags,
                    "description": (
                        r.description[:100] + "..."
                        if len(r.description) > 100
                        else r.description.split("\n")[0]
                    ),
                }
                for r in results
            ],
        }


class ValidatePlanTool(BaseTool):
    """Validate a trailer plan before execution.

    This tool checks that the plan is mathematically sound:
    - Shot durations sum to target duration
    - Time stretch is within acceptable range
    - All required elements are present
    """

    @property
    def name(self) -> str:
        return "validate_plan"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.META

    @property
    def tags(self) -> list[str]:
        return ["plan", "validate", "check", "verify", "duration", "math"]

    @property
    def description(self) -> str:
        return """✅ Validate your trailer plan before execution.

Use this after writing your plan to verify:
- Shot durations add up to target
- Time stretch is within ±15%
- Required elements (title, black screens) are present
- Final title cards are long enough (5-10s)
- No generic labels ("action shot", "scene 1")

This catches planning errors BEFORE you waste time generating clips.

EXAMPLES:

1. **Basic validation**:
```python
validate_plan(
    target_duration=60,
    music_duration=59.7,
    shots=[
        {"label": "WIDE: City skyline at night", "duration": 2.347},
        {"label": "CLOSE: Detective examines evidence", "duration": 1.951},
        {"label": "TITLE: THE VANISHING", "duration": 7.0}
    ]
)
```

2. **Full shot list validation**:
```python
validate_plan(
    target_duration=60,
    music_duration=59.722,
    shots=[
        {"label": "WIDE: Storm clouds gather", "duration": 3.902},
        {"label": "CLOSE: Hero's determined face", "duration": 1.951},
        {"label": "ACTION: Car chase through streets", "duration": 2.347},
        {"label": "BLACK: Fade to silence", "duration": 1.5},
        {"label": "REVEAL: Villain emerges", "duration": 2.0},
        # ... more shots ...
        {"label": "TITLE: THE HEIST", "duration": 7.0}  # Final title needs 5-10s
    ]
)
```

**VALIDATION CHECKS:**
- ✅ Shot durations sum to music duration
- ✅ Final title card >= 5 seconds
- ✅ No generic labels like "shot 1"
- ✅ Has title and black/pause screens
- ✅ Durations are exact (2.347s not 2.3s)
- ❌ Time stretch > 15% (DON'T stretch!)"""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "target_duration": {
                    "type": "number",
                    "description": "Target trailer duration in seconds",
                },
                "music_duration": {
                    "type": "number",
                    "description": "Duration of spliced music in seconds (THIS should be your actual duration!)",
                },
                "shots": {
                    "type": "array",
                    "description": "List of planned shots with durations",
                    "items": {
                        "type": "object",
                        "properties": {
                            "label": {
                                "type": "string",
                                "description": "Shot label/description",
                            },
                            "duration": {
                                "type": "number",
                                "description": "Shot duration in seconds (use EXACT beat times like 2.347, not rounded 2.3)",
                            },
                        },
                        "required": ["label", "duration"],
                    },
                },
                "planning_to_stretch": {
                    "type": "boolean",
                    "default": False,
                    "description": "Set to true if you're planning to time-stretch (this should almost always be false!)",
                },
            },
            "required": ["target_duration", "music_duration", "shots"],
        }

    async def execute(
        self,
        target_duration: float,
        music_duration: float,
        shots: list[dict],
        original_music_duration: Optional[float] = None,
        planning_to_stretch: bool = False,
    ) -> dict:
        """Validate the plan and return issues found."""
        issues = []
        warnings = []

        # Immediate check: if planning to stretch, warn strongly
        if planning_to_stretch:
            issues.append(
                "🚨 You indicated you're planning to time-stretch. DON'T! "
                "Time-stretching sounds bad. Accept your splice duration as-is, "
                "or go back and choose sections that add up to your target naturally."
            )

        # Calculate total shot duration
        total_shot_duration = sum(s.get("duration", 0) for s in shots)

        # Check 1: Shot duration vs music duration
        duration_diff = abs(total_shot_duration - music_duration)
        if duration_diff > 0.5:
            issues.append(
                f"Shot duration mismatch: shots total {total_shot_duration:.2f}s but music is {music_duration:.2f}s. "
                f"Difference: {duration_diff:.2f}s. Adjust shot durations to match music."
            )

        # Check 2: Music duration vs target - is it CLOSE ENOUGH?
        # The music should be within ±15% of target. If it's way off, agent needs to select more sections.
        duration_shortfall_pct = (target_duration - music_duration) / target_duration * 100 if target_duration > 0 else 0

        if duration_shortfall_pct > 15:
            # Music is WAY too short - this is the main problem!
            issues.append(
                f"🚨 DURATION TOO SHORT: Music is {music_duration:.1f}s but target is {target_duration:.1f}s "
                f"({duration_shortfall_pct:.0f}% short). "
                f"GO BACK and select MORE or LONGER music sections! "
                f"You need ~{target_duration - music_duration:.0f}s more music. "
                f"Do NOT just accept a short duration - the trailer will feel incomplete."
            )
        elif duration_shortfall_pct > 10:
            warnings.append(
                f"Music is {duration_shortfall_pct:.0f}% shorter than target ({music_duration:.1f}s vs {target_duration:.1f}s). "
                f"Consider adding more sections to get closer to {target_duration}s."
            )
        elif duration_shortfall_pct < -15:
            # Music is too long
            issues.append(
                f"🚨 DURATION TOO LONG: Music is {music_duration:.1f}s but target is {target_duration:.1f}s "
                f"({abs(duration_shortfall_pct):.0f}% over). "
                f"Remove some sections or use shorter segments."
            )

        # Check 3: Time stretch check - only if durations are close enough
        stretch_factor = target_duration / music_duration if music_duration > 0 else 1
        stretch_pct = abs(1 - stretch_factor) * 100
        if stretch_pct > 5 and duration_shortfall_pct <= 15:
            # Only warn about stretch if durations are close (otherwise the shortfall error is more important)
            warnings.append(
                f"If you're planning to stretch ({stretch_pct:.1f}%), consider accepting {music_duration:.1f}s instead. "
                f"Time-stretching is audible on electronic/rhythmic music."
            )

        # Check 3: Required elements
        labels_lower = [s.get("label", "").lower() for s in shots]
        has_title = any("title" in l for l in labels_lower)
        has_black = any("black" in l for l in labels_lower)

        if not has_title:
            warnings.append("No title card found. Add a shot with 'TITLE:' in the label.")
        if not has_black:
            warnings.append("No black/pause screens. Consider adding dramatic pauses.")

        # Check 4: Generic labels
        generic_patterns = ["action shot", "scene ", "shot ", "additional"]
        generic_labels = [
            s.get("label", "")
            for s in shots
            if any(p in s.get("label", "").lower() for p in generic_patterns)
        ]
        if generic_labels:
            issues.append(
                f"Generic labels detected: {generic_labels[:3]}. "
                f"Use vivid descriptions like 'WIDE: Storm clouds over ruined city'."
            )

        # Check 5: Very short or very long shots
        short_shots = [s for s in shots if s.get("duration", 0) < 0.5]
        long_shots = [s for s in shots if s.get("duration", 0) > 8]
        if short_shots:
            warnings.append(
                f"{len(short_shots)} shots under 0.5s may be too brief to register visually."
            )
        if long_shots:
            warnings.append(
                f"{len(long_shots)} shots over 8s may feel slow. Consider breaking them up."
            )

        # Check 6: Rounded durations (should be exact beat times)
        rounded_durations = []
        for s in shots:
            dur = s.get("duration", 0)
            # Check if duration looks rounded (ends in .0 or .5)
            if dur > 0 and (dur * 10) % 5 == 0 and dur != int(dur):
                rounded_durations.append(f"{s.get('label', 'unnamed')}: {dur}s")
        if len(rounded_durations) > len(shots) // 2:
            warnings.append(
                f"Many durations look rounded ({len(rounded_durations)}/{len(shots)}). "
                f"Are you using EXACT beat times? Durations should be like 2.347s, not 2.5s. "
                f"Examples: {rounded_durations[:3]}"
            )

        # Check 7: Final title card duration (5-10s)
        if shots:
            ending_shots = shots[-5:]
            final_title_patterns = ["final title", "title card", "movie title", "film title"]

            for i, shot in enumerate(ending_shots):
                label = shot.get("label", "").lower()
                duration = shot.get("duration", 0)
                is_last_shot = (i == len(ending_shots) - 1)

                is_final_title = any(p in label for p in final_title_patterns)
                is_any_title = "title" in label and is_last_shot

                if (is_final_title or is_any_title) and duration < 5:
                    issues.append(
                        f"🎬 FINAL TITLE TOO SHORT: '{shot.get('label', '')}' is only {duration:.1f}s. "
                        f"Title cards need 5-10 seconds to land."
                    )

        # Check 8: Total title card duration - should be MAX 15% of trailer
        title_patterns = ["title", "black", "fade"]
        title_card_shots = [
            s for s in shots
            if any(p in s.get("label", "").lower() for p in title_patterns)
        ]
        total_title_duration = sum(s.get("duration", 0) for s in title_card_shots)
        max_title_duration = target_duration * 0.20  # 20% max for title cards

        if total_title_duration > max_title_duration:
            content_duration = total_shot_duration - total_title_duration
            content_pct = (content_duration / total_shot_duration * 100) if total_shot_duration > 0 else 0
            issues.append(
                f"🚨 TOO MANY TITLE CARDS: {total_title_duration:.1f}s of title cards "
                f"({total_title_duration/total_shot_duration*100:.0f}% of trailer). "
                f"Title cards should be MAX {max_title_duration:.0f}s ({int(max_title_duration/target_duration*100)}% of trailer). "
                f"You only have {content_duration:.1f}s of actual content ({content_pct:.0f}%). "
                f"ADD MORE CONTENT SHOTS, don't pad with title cards!"
            )

        # Check 9: Content is at least 80% of trailer
        content_shots = [s for s in shots if not any(p in s.get("label", "").lower() for p in title_patterns)]
        total_content_duration = sum(s.get("duration", 0) for s in content_shots)
        min_content_duration = target_duration * 0.80  # 80% minimum for content

        if total_content_duration < min_content_duration and total_shot_duration > 0:
            issues.append(
                f"🚨 NOT ENOUGH CONTENT: Only {total_content_duration:.1f}s of actual content "
                f"({total_content_duration/target_duration*100:.0f}% of {target_duration}s target). "
                f"Trailers need at least {min_content_duration:.0f}s (80%) of real shots/scenes. "
                f"Go back and plan more content!"
            )

        # Build result
        valid = len(issues) == 0
        result = {
            "valid": valid,
            "target_duration": target_duration,
            "music_duration": round(music_duration, 2),
            "total_shot_duration": round(total_shot_duration, 2),
            "shot_count": len(shots),
            "stretch_percent": round(stretch_pct, 1),
        }

        if issues:
            result["issues"] = issues
            result["message"] = f"❌ Plan has {len(issues)} issue(s) that must be fixed before execution."
        else:
            result["message"] = "✓ Plan looks good! Durations match and stretch is acceptable."

        if warnings:
            result["warnings"] = warnings

        logger.info(
            "validate_plan.result",
            valid=valid,
            issues=len(issues),
            warnings=len(warnings),
        )

        return result


