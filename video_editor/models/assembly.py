"""Data models for video assembly."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class TransitionType(str, Enum):
    """Types of transitions between clips."""
    CUT = "cut"  # Hard cut (no transition)
    FADE = "fade"  # Fade to black between clips
    CROSSFADE = "crossfade"  # Dissolve from one clip to next
    FADE_WHITE = "fade_white"  # Fade to white between clips


@dataclass
class ClipSpec:
    """Specification for a single clip in the assembly."""

    # Source
    source_path: str  # Path to source video file

    # Timing
    start_time: float = 0.0  # Start time in source (seconds)
    end_time: Optional[float] = None  # End time in source (None = to end)
    duration: Optional[float] = None  # Alternative: duration from start_time

    # Transition to next clip
    transition: TransitionType = TransitionType.CUT
    transition_duration: float = 0.5  # Duration of transition (seconds)

    # Optional adjustments
    speed: float = 1.0  # Playback speed multiplier (1.0 = normal)

    @property
    def effective_duration(self) -> Optional[float]:
        """Calculate the effective duration of this clip."""
        if self.duration is not None:
            return self.duration / self.speed
        elif self.end_time is not None:
            return (self.end_time - self.start_time) / self.speed
        return None


@dataclass
class AudioSpec:
    """Specification for audio track."""

    source_path: str  # Path to audio file

    # Timing
    start_time: float = 0.0  # Start time in audio to use
    end_time: Optional[float] = None  # End time (None = match video length)

    # Volume
    volume: float = 1.0  # Volume multiplier (1.0 = original)

    # Fades
    fade_in: float = 0.0  # Fade in duration (seconds)
    fade_out: float = 0.0  # Fade out duration (seconds)


@dataclass
class AssemblySpec:
    """Complete specification for video assembly."""

    # Clips in order
    clips: list[ClipSpec] = field(default_factory=list)

    # Audio track
    audio: Optional[AudioSpec] = None

    # Output settings
    output_path: str = "./output.mp4"
    resolution: Optional[tuple[int, int]] = None  # (width, height) or None for auto
    fps: Optional[float] = None  # Frame rate or None for auto

    # Global effects
    fade_in: float = 0.0  # Fade in from black at start
    fade_out: float = 0.0  # Fade out to black at end

    # Quality settings
    video_codec: str = "libx264"
    audio_codec: str = "aac"
    video_bitrate: str = "5M"
    audio_bitrate: str = "192k"
    preset: str = "medium"  # ultrafast, fast, medium, slow, veryslow

    def total_duration(self) -> float:
        """Estimate total duration of the assembled video."""
        total = 0.0
        for i, clip in enumerate(self.clips):
            clip_dur = clip.effective_duration or 0.0
            total += clip_dur

            # Subtract transition overlap (except for last clip)
            if i < len(self.clips) - 1 and clip.transition != TransitionType.CUT:
                total -= clip.transition_duration

        return total


@dataclass
class AssemblyProgress:
    """Progress information during assembly."""

    stage: str  # Current stage: "preparing", "trimming", "concatenating", "mixing", "finalizing"
    progress: float  # 0.0 to 1.0
    current_clip: Optional[int] = None  # Index of current clip being processed
    total_clips: int = 0
    message: str = ""


@dataclass
class AssemblyResult:
    """Result of video assembly."""

    success: bool
    output_path: Optional[str] = None
    duration: float = 0.0
    file_size: int = 0  # bytes
    error: Optional[str] = None
