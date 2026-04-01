"""Data models for the Video Editor Agent."""

from .music import (
    Beat,
    CompositionSection,
    MusicAnalysis,
    MusicGenerationRequest,
    MusicGenre,
    MusicMood,
    MusicSegment,
    MusicTrack,
)
from .assembly import (
    AssemblyProgress,
    AssemblyResult,
    AssemblySpec,
    AudioSpec,
    ClipSpec,
    TransitionType,
)

__all__ = [
    # Music
    "Beat",
    "CompositionSection",
    "MusicAnalysis",
    "MusicGenerationRequest",
    "MusicGenre",
    "MusicMood",
    "MusicSegment",
    "MusicTrack",
    # Assembly
    "AssemblyProgress",
    "AssemblyResult",
    "AssemblySpec",
    "AudioSpec",
    "ClipSpec",
    "TransitionType",
]
