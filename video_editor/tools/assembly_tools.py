"""Assembly tools for the Video Editor Agent.

These tools handle video assembly operations:
- Combining clips with transitions
- Mixing audio with video
- Trimming and inspecting video files

All tools follow best practices:
- Namespaced with 'video_' prefix
- Category and tags for tool search
- Actionable error messages with hints
"""

from typing import Optional

import structlog

from video_editor.tools.base import BaseTool, ToolCategory
from video_editor.services.assembly_service import AssemblyService, AssemblyError
from video_editor.models.assembly import (
    AssemblySpec,
    AudioSpec,
    ClipSpec,
    TransitionType,
)

logger = structlog.get_logger(__name__)


class AssembleTrailerTool(BaseTool):
    """Assemble video clips and music into a final trailer."""

    def __init__(self, assembly_service: AssemblyService):
        self._service = assembly_service

    @property
    def name(self) -> str:
        return "video_assemble"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.VIDEO

    @property
    def tags(self) -> list[str]:
        return ["assemble", "combine", "trailer", "ffmpeg", "export", "render", "final"]

    @property
    def description(self) -> str:
        return """🎬 Assemble video clips and music into a final trailer.

Combines multiple video clips with a music track into a single video:
- Trimming clips to exact timings
- Transitions between clips (cut, fade, crossfade)
- Music mixing with proper levels
- Fade in/out at start and end

EXAMPLES:

1. **Simple assembly with music**:
```python
video_assemble(
    clips=[
        {"source_path": "/output/clips/shot_01.mp4", "duration": 2.347},
        {"source_path": "/output/clips/shot_02.mp4", "duration": 1.951},
        {"source_path": "/output/clips/shot_03.mp4", "duration": 3.902}
    ],
    music_path="/output/music/mixed_final.wav",
    output_path="/output/trailer.mp4"
)
```

2. **With transitions and fades**:
```python
video_assemble(
    clips=[
        {"source_path": "shot_01.mp4", "duration": 2.347, "transition": "cut"},
        {"source_path": "shot_02.mp4", "duration": 1.951, "transition": "crossfade", "transition_duration": 0.3},
        {"source_path": "title_card.mp4", "duration": 7.0, "transition": "fade"}
    ],
    music_path="mixed_with_sfx.wav",
    music_volume=0.9,
    music_fade_in=1.0,
    music_fade_out=2.0,
    fade_in=0.5,  # Video fades in from black
    fade_out=1.0,  # Video fades out to black
    output_path="/output/trailer.mp4"
)
```

3. **Preview/animatic with placeholders**:
```python
video_assemble(
    clips=[
        {"source_path": "/output/placeholders/shot_01.mp4", "duration": 2.347},
        {"source_path": "/output/placeholders/shot_02.mp4", "duration": 1.951}
    ],
    music_path="/output/music/spliced.wav",
    output_path="/output/preview_animatic.mp4",
    resolution=[1920, 1080]
)
```

**IMPORTANT:**
- Clip durations MUST match music duration (use validate_plan first!)
- Use the MIXED audio (with SFX), not the raw spliced music
- Transitions reduce total duration - account for this!"""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "clips": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "source_path": {"type": "string", "description": "Path to video file"},
                            "start_time": {"type": "number", "description": "Start time in source (seconds)"},
                            "duration": {"type": "number", "description": "Duration to use (seconds)"},
                            "transition": {
                                "type": "string",
                                "enum": ["cut", "fade", "crossfade"],
                                "description": "Transition to next clip",
                            },
                            "transition_duration": {"type": "number", "description": "Transition duration (seconds)"},
                        },
                        "required": ["source_path"],
                    },
                    "description": "List of video clips in order",
                },
                "music_path": {
                    "type": "string",
                    "description": "Path to music file (optional)",
                },
                "music_volume": {
                    "type": "number",
                    "default": 1.0,
                    "description": "Music volume (0.0 to 2.0)",
                },
                "music_fade_in": {
                    "type": "number",
                    "default": 1.0,
                    "description": "Music fade in duration (seconds)",
                },
                "music_fade_out": {
                    "type": "number",
                    "default": 2.0,
                    "description": "Music fade out duration (seconds)",
                },
                "output_path": {
                    "type": "string",
                    "description": "Output file path",
                },
                "fade_in": {
                    "type": "number",
                    "default": 0.5,
                    "description": "Video fade in from black (seconds)",
                },
                "fade_out": {
                    "type": "number",
                    "default": 1.0,
                    "description": "Video fade out to black (seconds)",
                },
                "resolution": {
                    "type": "array",
                    "items": {"type": "integer"},
                    "description": "Output resolution [width, height]",
                },
            },
            "required": ["clips", "output_path"],
        }

    async def execute(
        self,
        clips: list[dict],
        output_path: str,
        music_path: Optional[str] = None,
        music_volume: float = 1.0,
        music_fade_in: float = 1.0,
        music_fade_out: float = 2.0,
        fade_in: float = 0.5,
        fade_out: float = 1.0,
        resolution: Optional[list[int]] = None,
    ) -> dict:
        """Assemble the trailer."""
        try:
            # Convert clip dicts to ClipSpec objects
            clip_specs = []
            expected_clip_duration = 0.0
            for clip_data in clips:
                transition_str = clip_data.get("transition", "cut")
                try:
                    transition = TransitionType(transition_str)
                except ValueError:
                    transition = TransitionType.CUT

                clip_duration = clip_data.get("duration")
                if clip_duration:
                    expected_clip_duration += clip_duration

                clip_specs.append(ClipSpec(
                    source_path=clip_data["source_path"],
                    start_time=clip_data.get("start_time", 0.0),
                    duration=clip_duration,
                    transition=transition,
                    transition_duration=clip_data.get("transition_duration", 0.5),
                ))

            # Build audio spec if music provided
            audio_spec = None
            music_duration = None
            if music_path:
                audio_spec = AudioSpec(
                    source_path=music_path,
                    volume=music_volume,
                    fade_in=music_fade_in,
                    fade_out=music_fade_out,
                )
                # Get music duration for comparison
                try:
                    music_duration = await self._service.get_video_duration(music_path)
                except Exception:
                    pass  # Non-fatal, just won't have comparison

            # Build assembly spec
            spec = AssemblySpec(
                clips=clip_specs,
                audio=audio_spec,
                output_path=output_path,
                resolution=tuple(resolution) if resolution else None,
                fade_in=fade_in,
                fade_out=fade_out,
            )

            # Run assembly
            result = await self._service.assemble(spec)

            if result.success:
                logger.info(
                    "assemble_trailer.success",
                    output_path=result.output_path,
                    duration=result.duration,
                )

                response = {
                    "success": True,
                    "output_path": result.output_path,
                    "duration_seconds": round(result.duration, 2),
                    "clip_count": len(clips),
                    "file_size_mb": round(result.file_size / (1024 * 1024), 2),
                    "message": f"Assembled {len(clips)} clips into {result.duration:.1f}s trailer",
                }

                # Add duration comparison info
                if music_duration and expected_clip_duration > 0:
                    response["music_duration_seconds"] = round(music_duration, 2)
                    response["expected_clip_duration_seconds"] = round(expected_clip_duration, 2)

                    # Warn about duration mismatch
                    if expected_clip_duration < music_duration * 0.9:
                        response["warning"] = (
                            f"Clip durations ({expected_clip_duration:.1f}s) are shorter than music ({music_duration:.1f}s). "
                            f"Output was truncated to {result.duration:.1f}s. "
                            f"Add more clips or increase durations to match music length."
                        )
                        logger.warning(
                            "video_assemble.duration_mismatch",
                            clip_duration=expected_clip_duration,
                            music_duration=music_duration,
                            output_duration=result.duration,
                        )

                return response
            else:
                return {
                    "success": False,
                    "error": result.error,
                }

        except AssemblyError as e:
            logger.error("video_assemble.failed", error=str(e))
            return {
                "success": False,
                "error": str(e),
                "hint": "Ensure FFmpeg is installed and all clip source_paths exist. Check video_get_info for each clip.",
            }
        except Exception as e:
            logger.error("video_assemble.unexpected_error", error=str(e))
            return {
                "success": False,
                "error": f"Unexpected error: {e}",
                "hint": "Verify clip paths are valid. Use video_get_duration to check each source file.",
            }


class GetVideoDurationTool(BaseTool):
    """Get the duration of a video file."""

    def __init__(self, assembly_service: AssemblyService):
        self._service = assembly_service

    @property
    def name(self) -> str:
        return "video_get_duration"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.VIDEO

    @property
    def tags(self) -> list[str]:
        return ["duration", "length", "info", "inspect"]

    @property
    def description(self) -> str:
        return "Get the duration of a video file in seconds. Use video_get_info for more details."

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "video_path": {
                    "type": "string",
                    "description": "Path to the video file",
                },
            },
            "required": ["video_path"],
        }

    async def execute(self, video_path: str) -> dict:
        try:
            duration = await self._service.get_video_duration(video_path)
            return {
                "success": True,
                "duration_seconds": round(duration, 3),
            }
        except AssemblyError as e:
            return {
                "success": False,
                "error": str(e),
                "hint": "Verify the file exists and is a valid video format (mp4, mov, avi, mkv).",
            }


class GetVideoInfoTool(BaseTool):
    """Get detailed information about a video file."""

    def __init__(self, assembly_service: AssemblyService):
        self._service = assembly_service

    @property
    def name(self) -> str:
        return "video_get_info"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.VIDEO

    @property
    def tags(self) -> list[str]:
        return ["info", "metadata", "resolution", "fps", "duration", "inspect"]

    @property
    def description(self) -> str:
        return "Get detailed information about a video file (duration, resolution, frame rate, codec)."

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "video_path": {
                    "type": "string",
                    "description": "Path to the video file",
                },
            },
            "required": ["video_path"],
        }

    async def execute(self, video_path: str) -> dict:
        try:
            info = await self._service.get_video_info(video_path)
            return {
                "success": True,
                "width": info["width"],
                "height": info["height"],
                "fps": round(info["fps"], 2),
                "duration_seconds": round(info["duration"], 3),
                "resolution": f"{info['width']}x{info['height']}",
            }
        except AssemblyError as e:
            return {
                "success": False,
                "error": str(e),
                "hint": "Ensure FFmpeg is installed: brew install ffmpeg (macOS) or apt install ffmpeg (Linux).",
            }


class TrimVideoTool(BaseTool):
    """Trim a video to a specific time range."""

    def __init__(self, assembly_service: AssemblyService):
        self._service = assembly_service

    @property
    def name(self) -> str:
        return "video_trim"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.VIDEO

    @property
    def tags(self) -> list[str]:
        return ["trim", "cut", "extract", "clip", "subclip"]

    @property
    def description(self) -> str:
        return """Trim a video to a specific time range.

Extract a portion of a video by specifying start time and either duration or end time.
Use video_get_duration first to know the source video length."""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "input_path": {
                    "type": "string",
                    "description": "Path to input video",
                },
                "output_path": {
                    "type": "string",
                    "description": "Path for output video",
                },
                "start_time": {
                    "type": "number",
                    "default": 0,
                    "description": "Start time in seconds",
                },
                "duration": {
                    "type": "number",
                    "description": "Duration in seconds (use this OR end_time)",
                },
                "end_time": {
                    "type": "number",
                    "description": "End time in seconds (use this OR duration)",
                },
            },
            "required": ["input_path", "output_path"],
        }

    async def execute(
        self,
        input_path: str,
        output_path: str,
        start_time: float = 0,
        duration: Optional[float] = None,
        end_time: Optional[float] = None,
    ) -> dict:
        try:
            clip = ClipSpec(
                source_path=input_path,
                start_time=start_time,
                duration=duration,
                end_time=end_time,
            )

            spec = AssemblySpec(
                clips=[clip],
                output_path=output_path,
            )

            result = await self._service.assemble(spec)

            if result.success:
                return {
                    "success": True,
                    "output_path": result.output_path,
                    "duration_seconds": round(result.duration, 2),
                }
            else:
                return {
                    "success": False,
                    "error": result.error,
                    "hint": "Check that start_time + duration doesn't exceed the source video length.",
                }

        except AssemblyError as e:
            return {
                "success": False,
                "error": str(e),
                "hint": "Use video_get_info to verify the input file and check start_time is within bounds.",
            }
