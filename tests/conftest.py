"""Shared test fixtures for Video Editor Agent tests."""

import asyncio
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
from unittest.mock import AsyncMock, MagicMock

import pytest

from video_editor.models.music import (
    Beat,
    MusicAnalysis,
    MusicGenre,
    MusicMood,
    MusicSegment,
    MusicTrack,
)
from video_editor.models.assembly import (
    AssemblyResult,
    AssemblySpec,
    AudioSpec,
    ClipSpec,
    TransitionType,
)


# ============================================================================
# Mock Services
# ============================================================================


class MockMusicGenerationService:
    """Mock music generation service for testing."""

    def __init__(self):
        self.generate_called = False
        self.last_request = None

    async def connect(self):
        pass

    async def close(self):
        pass

    async def health_check(self) -> dict:
        return {"available": True, "backend": "mock"}

    async def generate(self, request):
        self.generate_called = True
        self.last_request = request
        return MusicTrack(
            track_id="mock_track_001",
            file_path="/tmp/mock_music.mp3",
            duration=30.0,
            mood=request.mood,
            genre=request.genre,
        )

    async def generate_trailer_music(
        self,
        mood: MusicMood = MusicMood.EPIC,
        genre: MusicGenre = MusicGenre.CINEMATIC,
        duration_seconds: int = 30,
        structure: str = "build_to_climax",
    ):
        self.generate_called = True
        return MusicTrack(
            track_id="mock_track_001",
            file_path="/tmp/mock_music.mp3",
            duration=float(duration_seconds),
            mood=mood,
            genre=genre,
        )


class MockMusicAnalysisService:
    """Mock music analysis service for testing."""

    def __init__(self):
        self.analyze_called = False
        self.backend = "mock"

    async def connect(self):
        pass

    async def close(self):
        pass

    async def analyze(self, audio_path: str) -> MusicAnalysis:
        self.analyze_called = True
        return create_mock_analysis()


class MockAssemblyService:
    """Mock assembly service for testing."""

    def __init__(self):
        self.assemble_called = False
        self.last_spec = None

    async def connect(self):
        pass

    async def close(self):
        pass

    async def assemble(self, spec: AssemblySpec) -> AssemblyResult:
        self.assemble_called = True
        self.last_spec = spec
        return AssemblyResult(
            success=True,
            output_path=spec.output_path,
            duration=30.0,
            file_size=1024 * 1024,  # 1MB
        )

    async def get_video_duration(self, video_path: str) -> float:
        return 10.0

    async def get_video_info(self, video_path: str) -> dict:
        return {
            "width": 1920,
            "height": 1080,
            "fps": 30.0,
            "duration": 10.0,
        }


@dataclass
class MockGeneratedFootage:
    """Mock generated footage result."""

    scene_id: str
    status: "MockAgentStatus" = None
    video_paths: list[str] = field(default_factory=list)
    duration: float = 10.0
    manifest: Optional[dict] = None
    error: Optional[str] = None

    def __post_init__(self):
        if self.status is None:
            from video_editor.services.content_agent_manager import AgentStatus
            self.status = AgentStatus.COMPLETED


class MockContentAgentManager:
    """Mock content agent manager for testing."""

    def __init__(self):
        self.is_available = True
        self.generate_called = False

    async def connect(self):
        pass

    async def close(self):
        pass

    async def generate_footage(self, brief):
        self.generate_called = True
        from video_editor.services.content_agent_manager import AgentStatus
        return MockGeneratedFootage(
            scene_id=brief.scene_id,
            status=AgentStatus.COMPLETED,
            video_paths=[f"/tmp/mock_video_{brief.scene_id}.mp4"],
            duration=brief.duration_seconds or 10.0,
        )

    async def generate_footage_batch(self, briefs):
        results = []
        for brief in briefs:
            results.append(await self.generate_footage(brief))
        return results

    def list_instances(self):
        return [{"id": "mock_instance", "status": "running"}]


# ============================================================================
# Factory Functions
# ============================================================================


def create_mock_analysis(
    duration: float = 30.0,
    tempo: float = 120.0,
    num_beats: int = 60,
    num_segments: int = 4,
) -> MusicAnalysis:
    """Create a mock MusicAnalysis for testing."""
    # Generate beats
    beat_interval = 60.0 / tempo
    beats = [
        Beat(
            timestamp=i * beat_interval,
            strength=1.0 if i % 4 == 0 else 0.5,
            is_downbeat=(i % 4 == 0),
        )
        for i in range(num_beats)
    ]

    # Generate downbeats (every 4 beats in 4/4 time)
    downbeats = [beats[i].timestamp for i in range(0, num_beats, 4)]

    # Generate segments
    segment_duration = duration / num_segments
    segment_names = ["intro", "build", "climax", "outro"][:num_segments]
    segments = [
        MusicSegment(
            name=segment_names[i] if i < len(segment_names) else f"segment_{i}",
            start_time=i * segment_duration,
            end_time=(i + 1) * segment_duration,
            avg_energy=0.3 + (i / num_segments) * 0.5,
        )
        for i in range(num_segments)
    ]

    # Generate energy curve
    energy_curve = [
        (i * 0.5, 0.3 + (i / (duration / 0.5)) * 0.5)
        for i in range(int(duration / 0.5))
    ]

    # Generate cut points (downbeats are good cut points)
    cut_points = downbeats.copy()

    return MusicAnalysis(
        duration=duration,
        tempo=tempo,
        time_signature=(4, 4),
        key="C major",
        beats=beats,
        downbeats=downbeats,
        segments=segments,
        energy_curve=energy_curve,
        cut_points=cut_points,
    )


def create_mock_clip_spec(
    source_path: str = "/tmp/test_video.mp4",
    start_time: float = 0.0,
    duration: Optional[float] = None,
    transition: TransitionType = TransitionType.CUT,
    transition_duration: float = 0.5,
) -> ClipSpec:
    """Create a mock ClipSpec for testing."""
    return ClipSpec(
        source_path=source_path,
        start_time=start_time,
        duration=duration,
        transition=transition,
        transition_duration=transition_duration,
    )


def create_mock_assembly_spec(
    clips: Optional[list[ClipSpec]] = None,
    output_path: str = "/tmp/output.mp4",
    audio_path: Optional[str] = None,
) -> AssemblySpec:
    """Create a mock AssemblySpec for testing."""
    if clips is None:
        clips = [
            create_mock_clip_spec("/tmp/clip1.mp4"),
            create_mock_clip_spec("/tmp/clip2.mp4"),
        ]

    audio = None
    if audio_path:
        audio = AudioSpec(source_path=audio_path)

    return AssemblySpec(
        clips=clips,
        audio=audio,
        output_path=output_path,
    )


# ============================================================================
# Pytest Fixtures
# ============================================================================


@pytest.fixture
def mock_music_gen_service():
    """Fixture for mock music generation service."""
    return MockMusicGenerationService()


@pytest.fixture
def mock_music_analysis_service():
    """Fixture for mock music analysis service."""
    return MockMusicAnalysisService()


@pytest.fixture
def mock_assembly_service():
    """Fixture for mock assembly service."""
    return MockAssemblyService()


@pytest.fixture
def mock_content_manager():
    """Fixture for mock content agent manager."""
    return MockContentAgentManager()


@pytest.fixture
def mock_analysis():
    """Fixture for a mock MusicAnalysis."""
    return create_mock_analysis()


@pytest.fixture
def mock_clip_spec():
    """Fixture for a mock ClipSpec."""
    return create_mock_clip_spec()


@pytest.fixture
def mock_assembly_spec():
    """Fixture for a mock AssemblySpec."""
    return create_mock_assembly_spec()


@pytest.fixture
def temp_dir(tmp_path):
    """Fixture for a temporary directory."""
    return tmp_path
