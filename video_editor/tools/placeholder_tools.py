"""Placeholder clip generation tools for preview/animatic mode."""

from typing import Any

from video_editor.tools.base import BaseTool, ToolCategory
from video_editor.services import ColorClipGenerator, ColorClip, get_palette_for_mood


class GeneratePlaceholderTool(BaseTool):
    """Generate a single placeholder clip with a label."""

    name = "placeholder_generate"
    category = ToolCategory.VIDEO
    description = """Generate a placeholder video clip (colored rectangle with text label). Use this in preview mode instead of real footage.

Use cases:
- Shot placeholders: colored backgrounds with shot descriptions
- Title cards: black background (#000000) with title text
- Black screens: solid black for dramatic pauses
- Credits/CTA: black with "Coming Soon" or release date"""
    tags = ["placeholder", "preview", "animatic", "clip", "title", "black"]

    def __init__(self, generator: ColorClipGenerator, mood: str = "epic"):
        self.generator = generator
        self.mood = mood
        self._palette = get_palette_for_mood(mood)
        self._color_index = 0

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "label": {
                    "type": "string",
                    "description": "Text label describing the shot (e.g., 'WIDE: City skyline at night')",
                },
                "duration": {
                    "type": "number",
                    "description": "Duration of the clip in seconds",
                },
                "color": {
                    "type": "string",
                    "description": "Optional hex color (e.g., '#FF0000'). If not provided, uses palette based on mood.",
                },
            },
            "required": ["label", "duration"],
        }

    async def execute(self, **kwargs) -> dict[str, Any]:
        label = kwargs["label"]
        duration = kwargs["duration"]
        color = kwargs.get("color")

        # Use palette color if not specified
        if not color:
            color = self._palette[self._color_index % len(self._palette)]
            self._color_index += 1

        clip = ColorClip(
            color=color,
            duration=duration,
            label=label,
            width=1920,
            height=1080,
        )

        try:
            path = await self.generator.generate(clip)
            return {
                "success": True,
                "file_path": path,
                "label": label,
                "duration": duration,
                "color": color,
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "hint": "Check FFmpeg installation",
            }


class GeneratePlaceholderBatchTool(BaseTool):
    """Generate multiple placeholder clips at once."""

    name = "placeholder_generate_batch"
    category = ToolCategory.VIDEO
    description = """Generate multiple placeholder clips in batch. More efficient than generating one at a time.

Include in your batch:
- Shot placeholders with descriptive labels
- Title cards (black #000000 with title text)
- Black screens for dramatic pauses (1-2s)
- Credits/release info cards"""
    tags = ["placeholder", "preview", "animatic", "batch", "title", "black"]

    def __init__(self, generator: ColorClipGenerator, mood: str = "epic"):
        self.generator = generator
        self.mood = mood

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "shots": {
                    "type": "array",
                    "description": "List of shots to generate",
                    "items": {
                        "type": "object",
                        "properties": {
                            "label": {
                                "type": "string",
                                "description": "Text label for the shot",
                            },
                            "duration": {
                                "type": "number",
                                "description": "Duration in seconds",
                            },
                            "color": {
                                "type": "string",
                                "description": "Optional hex color",
                            },
                        },
                        "required": ["label", "duration"],
                    },
                },
            },
            "required": ["shots"],
        }

    async def execute(self, **kwargs) -> dict[str, Any]:
        shots = kwargs["shots"]
        palette = get_palette_for_mood(self.mood)

        clips = []
        for i, shot in enumerate(shots):
            color = shot.get("color") or palette[i % len(palette)]
            clips.append(ColorClip(
                color=color,
                duration=shot["duration"],
                label=shot["label"],
                width=1920,
                height=1080,
            ))

        try:
            paths = await self.generator.generate_batch(clips)
            return {
                "success": True,
                "clip_count": len(paths),
                "file_paths": paths,
                "total_duration": sum(c.duration for c in clips),
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "hint": "Check FFmpeg installation",
            }
