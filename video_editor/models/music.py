"""Music-related data models for the Video Editor Agent."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class MusicMood(str, Enum):
    """Mood categories for music selection/generation."""
    EPIC = "epic"
    TENSE = "tense"
    MELANCHOLIC = "melancholic"
    UPLIFTING = "uplifting"
    MYSTERIOUS = "mysterious"
    ACTION = "action"
    ROMANTIC = "romantic"
    DARK = "dark"
    HOPEFUL = "hopeful"
    ETHEREAL = "ethereal"


class MusicGenre(str, Enum):
    """Genre categories for music."""
    CINEMATIC = "cinematic"
    ORCHESTRAL = "orchestral"
    ELECTRONIC = "electronic"
    AMBIENT = "ambient"
    ROCK = "rock"
    HIP_HOP = "hip_hop"
    POP = "pop"
    CLASSICAL = "classical"
    HYBRID = "hybrid"  # Orchestral + Electronic


@dataclass
class Beat:
    """A single beat in the music."""
    timestamp: float  # seconds
    strength: float  # 0.0 - 1.0, where 1.0 is a strong downbeat
    is_downbeat: bool  # True if this is beat 1 of a measure


@dataclass
class MusicSegment:
    """A structural segment of the music (intro, build, climax, etc.)."""
    name: str  # e.g., "intro", "build", "climax", "outro"
    start_time: float  # seconds
    end_time: float  # seconds
    avg_energy: float  # 0.0 - 1.0

    @property
    def duration(self) -> float:
        return self.end_time - self.start_time


@dataclass
class MusicAnalysis:
    """Complete analysis of a music track."""

    # Basic properties
    duration: float  # seconds
    tempo: float  # BPM
    time_signature: tuple[int, int] = (4, 4)  # e.g., (4, 4) or (3, 4)
    key: Optional[str] = None  # e.g., "C major", "A minor"

    # Beat information
    beats: list[Beat] = field(default_factory=list)
    downbeats: list[float] = field(default_factory=list)  # timestamps of downbeats only

    # Structural segments
    segments: list[MusicSegment] = field(default_factory=list)

    # Energy curve (for syncing intensity)
    energy_curve: list[tuple[float, float]] = field(default_factory=list)  # (timestamp, energy)

    # Recommended cut points (where edits would feel natural)
    cut_points: list[float] = field(default_factory=list)

    def get_beats_in_range(self, start: float, end: float) -> list[Beat]:
        """Get all beats within a time range."""
        return [b for b in self.beats if start <= b.timestamp <= end]

    def get_downbeats_in_range(self, start: float, end: float) -> list[float]:
        """Get downbeat timestamps within a time range."""
        return [t for t in self.downbeats if start <= t <= end]

    def get_segment_at(self, timestamp: float) -> Optional[MusicSegment]:
        """Get the segment containing a timestamp.

        Uses exclusive upper bound to avoid ambiguity at segment boundaries.
        A timestamp exactly at a boundary belongs to the segment starting there.
        """
        for seg in self.segments:
            if seg.start_time <= timestamp < seg.end_time:
                return seg
        # Handle edge case: timestamp at or after last segment's end
        if self.segments and timestamp >= self.segments[-1].end_time - 0.001:
            return self.segments[-1]
        return None

    def get_energy_at(self, timestamp: float) -> float:
        """Interpolate energy value at a specific timestamp."""
        if not self.energy_curve:
            return 0.5

        # Find surrounding points
        prev_point = None
        next_point = None

        for t, e in self.energy_curve:
            if t <= timestamp:
                prev_point = (t, e)
            if t >= timestamp and next_point is None:
                next_point = (t, e)
                break

        if prev_point is None:
            return self.energy_curve[0][1]
        if next_point is None:
            return self.energy_curve[-1][1]
        if prev_point[0] == next_point[0]:
            return prev_point[1]

        # Linear interpolation
        ratio = (timestamp - prev_point[0]) / (next_point[0] - prev_point[0])
        return prev_point[1] + ratio * (next_point[1] - prev_point[1])

    def find_nearest_cut_point(self, timestamp: float, tolerance: float = 0.5) -> float:
        """Find the nearest recommended cut point to a timestamp."""
        if not self.cut_points:
            return timestamp

        nearest = min(self.cut_points, key=lambda t: abs(t - timestamp))
        if abs(nearest - timestamp) <= tolerance:
            return nearest
        return timestamp


@dataclass
class CompositionSection:
    """A section definition for ElevenLabs composition_plan.

    Matches ElevenLabs API v2 format with positive/negative styles.
    """

    name: str  # e.g., "intro", "build", "climax"
    duration_ms: int
    style: Optional[str] = None  # Positive style for this section
    negative_style: Optional[str] = None  # What to avoid
    intensity: Optional[str] = None  # "low", "medium", "high"
    lines: int = 0  # Number of melodic lines (0 = instrumental)


@dataclass
class MusicGenerationRequest:
    """Request for generating music."""

    # Simple mode: just a prompt
    prompt: Optional[str] = None

    # Structured mode: composition plan
    sections: Optional[list[CompositionSection]] = None

    # Common parameters
    duration_ms: int = 30000  # 30 seconds default for trailers
    mood: Optional[MusicMood] = None
    genre: Optional[MusicGenre] = None

    # Output settings
    force_instrumental: bool = True  # Almost always want instrumental for trailers
    output_format: str = "mp3_44100_128"

    # ACE-Step specific (ignored by ElevenLabs/Fal backends)
    bpm: Optional[int] = None
    key_scale: Optional[str] = None  # e.g. "C major", "A minor"
    inference_steps: Optional[int] = None  # Quality vs speed (default 8)
    seed: Optional[int] = None  # Reproducibility (-1 = random)
    lyrics: Optional[str] = None  # Lyrics for vocal generation
    language: str = "en"  # Language for lyrics (default English)

    def to_elevenlabs_request(self) -> dict:
        """Convert to ElevenLabs API format (v2)."""
        request = {
            "model_id": "music_v1",
            "force_instrumental": self.force_instrumental,
        }

        if self.sections:
            # Use composition_plan for structured generation (v2 format)
            global_style = self._build_style_string()
            request["composition_plan"] = {
                "positive_global_styles": global_style,
                "negative_global_styles": "vocals, singing, spoken word",
                "sections": [
                    {
                        "section_name": s.name,
                        "duration_ms": s.duration_ms,
                        "positive_local_styles": s.style or self._style_for_section(s.name, s.intensity),
                        "negative_local_styles": s.negative_style or "",
                        "lines": s.lines,
                    }
                    for s in self.sections
                ],
            }
            request["respect_sections_durations"] = True
        else:
            # Use simple prompt mode
            request["prompt"] = self.prompt or self._build_style_string()
            request["music_length_ms"] = self.duration_ms

        return request

    def _style_for_section(self, name: str, intensity: Optional[str] = None) -> str:
        """Generate style description for a section based on name and intensity."""
        base_style = self._build_style_string()

        section_styles = {
            "intro": "ambient, subtle, atmospheric, building tension",
            "build": "rising intensity, building energy, crescendo",
            "climax": "powerful, intense, dramatic, full orchestration",
            "peak": "maximum energy, epic, powerful",
            "outro": "resolving, fading, peaceful",
            "resolve": "calming, resolution, satisfying ending",
        }

        intensity_modifiers = {
            "low": "soft, quiet, minimal",
            "medium": "moderate energy, balanced",
            "high": "powerful, intense, loud",
        }

        parts = [base_style]
        if name.lower() in section_styles:
            parts.append(section_styles[name.lower()])
        if intensity and intensity.lower() in intensity_modifiers:
            parts.append(intensity_modifiers[intensity.lower()])

        return ", ".join(parts)

    def _build_style_string(self) -> str:
        """Build a style description from mood and genre."""
        parts = []
        if self.genre:
            parts.append(self.genre.value.replace("_", " "))
        if self.mood:
            parts.append(self.mood.value)
        if not parts:
            parts.append("cinematic trailer music")
        return ", ".join(parts)


@dataclass
class MusicTrack:
    """A generated or loaded music track."""
    track_id: str
    file_path: str  # Local path to audio file
    url: Optional[str] = None  # Remote URL if available
    duration: float = 0.0  # seconds

    # Generation metadata
    prompt: Optional[str] = None
    mood: Optional[MusicMood] = None
    genre: Optional[MusicGenre] = None
    backend_used: Optional[str] = None  # Which backend served this track

    # Analysis (populated after analysis)
    analysis: Optional[MusicAnalysis] = None
