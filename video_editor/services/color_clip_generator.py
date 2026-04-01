"""Service for generating colored video clips for testing/prototyping."""

import asyncio
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import structlog

logger = structlog.get_logger(__name__)


@dataclass
class ColorClip:
    """Specification for a colored clip."""

    color: str  # Hex color like "#FF0000" or named color like "red"
    duration: float  # Duration in seconds
    width: int = 1920
    height: int = 1080
    fps: int = 30
    label: Optional[str] = None  # Optional text overlay


class ColorClipGenerator:
    """Generate simple colored video clips using FFmpeg.

    Useful for:
    - Prototyping trailer timing without real footage
    - Testing assembly pipelines
    - Creating placeholder content
    """

    def __init__(self, ffmpeg_path: str = "ffmpeg", output_dir: str = "./output/clips"):
        self.ffmpeg_path = ffmpeg_path
        self.output_dir = Path(output_dir)
        # Don't create dir here - let _setup_project_dir handle it
        self._verified = False
        self._drawtext_available = None

    async def connect(self) -> None:
        """Verify FFmpeg is available."""
        proc = await asyncio.create_subprocess_exec(
            self.ffmpeg_path, "-version",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError("FFmpeg not found")
        self._verified = True
        self._drawtext_available = None  # Will be checked on first use
        logger.info("color_clip_generator.connected")

    async def _has_drawtext_filter(self) -> bool:
        """Check if FFmpeg has the drawtext filter available."""
        if self._drawtext_available is not None:
            return self._drawtext_available

        proc = await asyncio.create_subprocess_exec(
            self.ffmpeg_path, "-filters",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, _ = await proc.communicate()
        self._drawtext_available = b"drawtext" in stdout

        if not self._drawtext_available:
            logger.warning(
                "color_clip_generator.drawtext_unavailable",
                hint="Install FFmpeg with libfreetype for text overlays. Using plain color clips.",
            )
        return self._drawtext_available

    async def close(self) -> None:
        """Clean up resources."""
        logger.info("color_clip_generator.closed")

    async def generate(self, clip: ColorClip, output_path: Optional[str] = None) -> str:
        """Generate a colored video clip.

        Args:
            clip: ColorClip specification
            output_path: Optional output path, auto-generated if not provided

        Returns:
            Path to the generated video file
        """
        if not self._verified:
            await self.connect()

        # Normalize color format
        color = clip.color.lstrip("#")
        if len(color) == 6:
            color = f"0x{color}"

        # Generate output path if not provided
        if output_path is None:
            filename = f"color_{color}_{clip.duration:.1f}s.mp4"
            output_path = str(self.output_dir / filename)

        # Ensure output directory exists
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        # Build FFmpeg command
        # Use lavfi color source + optional text overlay
        video_filter = f"color=c={color}:s={clip.width}x{clip.height}:r={clip.fps}:d={clip.duration}"

        use_drawtext = clip.label and await self._has_drawtext_filter()
        if use_drawtext:
            # Add text overlay with the label
            # FFmpeg drawtext escaping rules (for direct subprocess, not shell):
            # - Backslash: \\ -> \\\\
            # - Colon: : -> \:
            # - Single quote: remove or replace (safest approach)
            # - Percent: % -> %%
            label = clip.label
            label = label.replace("\\", "\\\\")      # Escape backslash first
            label = label.replace("'", "")           # Remove single quotes (simplest/safest)
            label = label.replace(":", "\\:")        # Escape colon
            label = label.replace("%", "%%")         # Escape percent
            video_filter += f",drawtext=text='{label}':fontsize=60:fontcolor=white:x=(w-text_w)/2:y=(h-text_h)/2:shadowcolor=black:shadowx=2:shadowy=2"

        cmd = [
            self.ffmpeg_path, "-y",
            "-f", "lavfi",
            "-i", video_filter,
            # Add silent audio track (required for proper mixing later)
            "-f", "lavfi",
            "-i", f"anullsrc=r=44100:cl=stereo:d={clip.duration}",
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "23",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "128k",
            "-shortest",
            output_path,
        ]

        logger.info(
            "color_clip.generating",
            color=color,
            duration=clip.duration,
            output=output_path,
        )

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()

        if proc.returncode != 0:
            error = stderr.decode()[-500:]
            logger.error("color_clip.failed", error=error)
            raise RuntimeError(f"Failed to generate color clip: {error}")

        logger.info("color_clip.complete", output=output_path)
        return output_path

    async def generate_batch(
        self,
        clips: list[ColorClip],
        output_dir: Optional[str] = None,
    ) -> list[str]:
        """Generate multiple colored clips.

        Args:
            clips: List of ColorClip specifications
            output_dir: Optional output directory

        Returns:
            List of paths to generated clips
        """
        if not self._verified:
            await self.connect()

        out_dir = Path(output_dir) if output_dir else self.output_dir
        out_dir.mkdir(parents=True, exist_ok=True)

        paths = []
        for i, clip in enumerate(clips):
            output_path = str(out_dir / f"clip_{i:03d}.mp4")
            path = await self.generate(clip, output_path)
            paths.append(path)

        return paths

    async def generate_segment_clips(
        self,
        segments: list[dict],
        labels: bool = True,
    ) -> list[str]:
        """Generate colored clips for music segments.

        Each segment gets a unique color based on its type.

        Args:
            segments: List of segment dicts with 'name', 'start_time', 'end_time'
            labels: Whether to add segment name as text overlay

        Returns:
            List of paths to generated clips
        """
        # Segment type to color mapping
        segment_colors = {
            "intro": "#1a1a2e",      # Dark blue
            "build": "#16213e",       # Navy
            "climax": "#e94560",      # Red/Pink
            "peak": "#ff6b6b",        # Coral
            "drop": "#4ecdc4",        # Teal
            "outro": "#2d3436",       # Dark gray
            "resolve": "#636e72",     # Gray
            "main": "#6c5ce7",        # Purple
            "verse": "#00b894",       # Green
            "chorus": "#fd79a8",      # Pink
        }

        clips = []
        for seg in segments:
            name = seg["name"].lower()
            duration = seg["end_time"] - seg["start_time"]
            color = segment_colors.get(name, "#555555")

            clips.append(ColorClip(
                color=color,
                duration=duration,
                label=seg["name"].upper() if labels else None,
            ))

        return await self.generate_batch(clips)


# Predefined color palettes for different trailer moods
TRAILER_PALETTES = {
    "epic": ["#1a1a2e", "#16213e", "#0f3460", "#e94560", "#ff6b6b"],
    "horror": ["#0d0d0d", "#1a1a1a", "#2d0000", "#4a0000", "#8b0000"],
    "comedy": ["#ffeaa7", "#fdcb6e", "#f39c12", "#e17055", "#d63031"],
    "drama": ["#2d3436", "#636e72", "#b2bec3", "#dfe6e9", "#74b9ff"],
    "action": ["#2d3436", "#e17055", "#d63031", "#fdcb6e", "#ffeaa7"],
    "scifi": ["#0c0c1e", "#1a1a3e", "#2a2a5e", "#00cec9", "#81ecec"],
    "romance": ["#fab1a0", "#fd79a8", "#e84393", "#a29bfe", "#6c5ce7"],
}


def get_palette_for_mood(mood: str) -> list[str]:
    """Get a color palette appropriate for a mood.

    Args:
        mood: Mood string like "epic", "tense", "uplifting"

    Returns:
        List of hex colors
    """
    mood_lower = mood.lower()

    # Direct match
    if mood_lower in TRAILER_PALETTES:
        return TRAILER_PALETTES[mood_lower]

    # Mood mapping
    mood_to_palette = {
        "tense": "horror",
        "mysterious": "horror",
        "dark": "horror",
        "uplifting": "comedy",
        "happy": "comedy",
        "playful": "comedy",
        "emotional": "drama",
        "melancholic": "drama",
        "sad": "drama",
        "intense": "action",
        "energetic": "action",
        "futuristic": "scifi",
        "ethereal": "scifi",
        "romantic": "romance",
        "warm": "romance",
    }

    palette_name = mood_to_palette.get(mood_lower, "epic")
    return TRAILER_PALETTES[palette_name]
