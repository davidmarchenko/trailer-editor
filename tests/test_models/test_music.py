"""Tests for music models."""

import pytest

from video_editor.models.music import (
    Beat,
    CompositionSection,
    MusicAnalysis,
    MusicGenerationRequest,
    MusicGenre,
    MusicMood,
    MusicSegment,
    MusicTrack,
)


class TestMusicMood:
    """Tests for MusicMood enum."""

    def test_all_moods_have_values(self):
        """Test that all moods have string values."""
        moods = list(MusicMood)
        assert len(moods) == 10
        for mood in moods:
            assert isinstance(mood.value, str)

    def test_mood_from_string(self):
        """Test creating mood from string value."""
        assert MusicMood("epic") == MusicMood.EPIC
        assert MusicMood("tense") == MusicMood.TENSE
        assert MusicMood("melancholic") == MusicMood.MELANCHOLIC


class TestMusicGenre:
    """Tests for MusicGenre enum."""

    def test_all_genres_have_values(self):
        """Test that all genres have string values."""
        genres = list(MusicGenre)
        assert len(genres) == 9
        for genre in genres:
            assert isinstance(genre.value, str)

    def test_genre_from_string(self):
        """Test creating genre from string value."""
        assert MusicGenre("cinematic") == MusicGenre.CINEMATIC
        assert MusicGenre("orchestral") == MusicGenre.ORCHESTRAL


class TestBeat:
    """Tests for Beat dataclass."""

    def test_beat_creation(self):
        """Test creating a beat."""
        beat = Beat(timestamp=1.5, strength=0.8, is_downbeat=False)
        assert beat.timestamp == 1.5
        assert beat.strength == 0.8
        assert beat.is_downbeat is False

    def test_beat_downbeat(self):
        """Test downbeat beat."""
        beat = Beat(timestamp=0.0, strength=1.0, is_downbeat=True)
        assert beat.is_downbeat is True


class TestMusicSegment:
    """Tests for MusicSegment dataclass."""

    def test_segment_creation(self):
        """Test creating a segment."""
        segment = MusicSegment(
            name="climax",
            start_time=15.0,
            end_time=25.0,
            avg_energy=0.9,
        )
        assert segment.name == "climax"
        assert segment.start_time == 15.0
        assert segment.end_time == 25.0
        assert segment.avg_energy == 0.9

    def test_segment_duration(self):
        """Test segment duration property."""
        segment = MusicSegment(
            name="intro",
            start_time=0.0,
            end_time=10.0,
            avg_energy=0.3,
        )
        assert segment.duration == 10.0

    def test_segment_time_range(self):
        """Test segment time range check."""
        segment = MusicSegment(
            name="build",
            start_time=5.0,
            end_time=15.0,
            avg_energy=0.6,
        )
        # Check timestamps are in range
        assert segment.start_time <= 5.0 < segment.end_time
        assert segment.start_time <= 10.0 < segment.end_time
        assert segment.start_time <= 14.9 < segment.end_time
        assert not (segment.start_time <= 4.9 < segment.end_time)
        assert not (segment.start_time <= 15.1 < segment.end_time)


class TestMusicTrack:
    """Tests for MusicTrack dataclass."""

    def test_track_creation(self):
        """Test creating a music track."""
        track = MusicTrack(
            track_id="track_001",
            file_path="/path/to/music.mp3",
            duration=30.0,
            mood=MusicMood.EPIC,
            genre=MusicGenre.CINEMATIC,
        )
        assert track.track_id == "track_001"
        assert track.file_path == "/path/to/music.mp3"
        assert track.duration == 30.0
        assert track.mood == MusicMood.EPIC
        assert track.genre == MusicGenre.CINEMATIC

    def test_track_optional_fields(self):
        """Test track with optional fields."""
        track = MusicTrack(
            track_id="track_002",
            file_path="/path/to/music.mp3",
            duration=60.0,
        )
        assert track.mood is None
        assert track.genre is None


class TestMusicAnalysis:
    """Tests for MusicAnalysis dataclass."""

    @pytest.fixture
    def analysis(self):
        """Create a test analysis."""
        from tests.conftest import create_mock_analysis
        return create_mock_analysis()

    def test_analysis_creation(self, analysis):
        """Test creating a music analysis."""
        assert analysis.duration == 30.0
        assert analysis.tempo == 120.0
        assert analysis.time_signature == (4, 4)
        assert len(analysis.beats) == 60
        assert len(analysis.segments) == 4

    def test_get_beats_in_range(self, analysis):
        """Test getting beats in a time range."""
        beats = analysis.get_beats_in_range(0.0, 2.0)
        assert len(beats) > 0
        for beat in beats:
            assert 0.0 <= beat.timestamp <= 2.0

    def test_get_downbeats_in_range(self, analysis):
        """Test getting downbeats in a time range."""
        downbeats = analysis.get_downbeats_in_range(0.0, 5.0)
        assert len(downbeats) > 0
        for db in downbeats:
            assert 0.0 <= db <= 5.0

    def test_get_segment_at(self, analysis):
        """Test getting segment at timestamp."""
        # First segment (intro)
        segment = analysis.get_segment_at(2.0)
        assert segment is not None
        assert segment.name == "intro"

        # Last segment (outro)
        segment = analysis.get_segment_at(28.0)
        assert segment is not None
        assert segment.name == "outro"

    def test_get_segment_at_boundary(self, analysis):
        """Test segment boundary handling."""
        # At exact boundary, should get the segment starting there
        # First segment ends at 7.5, second starts at 7.5
        segment = analysis.get_segment_at(7.5)
        assert segment is not None
        # Should get 'build' (second segment) due to exclusive upper bound
        assert segment.name == "build"

    def test_get_energy_at(self, analysis):
        """Test getting energy at timestamp."""
        energy = analysis.get_energy_at(15.0)
        assert 0.0 <= energy <= 1.0

    def test_get_energy_at_interpolation(self, analysis):
        """Test energy interpolation between points."""
        # Energy at start should be lower than energy at end
        energy_start = analysis.get_energy_at(1.0)
        energy_end = analysis.get_energy_at(25.0)
        assert energy_start < energy_end

    def test_find_nearest_cut_point(self, analysis):
        """Test finding nearest cut point."""
        # Cut points are at downbeats
        cut = analysis.find_nearest_cut_point(5.0, tolerance=1.0)
        assert cut is not None
        # Should be close to a downbeat
        assert any(abs(cut - db) < 0.1 for db in analysis.downbeats)

    def test_find_nearest_cut_point_no_match(self, analysis):
        """Test finding cut point with no match in tolerance."""
        # With very tight tolerance at a non-cut-point time
        cut = analysis.find_nearest_cut_point(0.25, tolerance=0.01)
        # Should return the target if no cut point within tolerance
        assert cut == 0.25 or abs(cut - 0.25) <= 0.01


class TestMusicGenerationRequest:
    """Tests for MusicGenerationRequest dataclass."""

    def test_request_with_prompt(self):
        """Test request with text prompt."""
        request = MusicGenerationRequest(
            prompt="Epic orchestral trailer music",
            duration_ms=30000,
        )
        assert request.prompt == "Epic orchestral trailer music"
        assert request.duration_ms == 30000

    def test_request_with_mood_genre(self):
        """Test request with mood and genre."""
        request = MusicGenerationRequest(
            duration_ms=30000,
            mood=MusicMood.TENSE,
            genre=MusicGenre.ELECTRONIC,
        )
        assert request.mood == MusicMood.TENSE
        assert request.genre == MusicGenre.ELECTRONIC

    def test_ace_step_fields_default_none(self):
        """Test that ACE-Step specific fields default to None."""
        request = MusicGenerationRequest(prompt="test")
        assert request.bpm is None
        assert request.key_scale is None
        assert request.inference_steps is None
        assert request.seed is None

    def test_ace_step_fields_can_be_set(self):
        """Test that ACE-Step specific fields can be set."""
        request = MusicGenerationRequest(
            prompt="test",
            bpm=120,
            key_scale="C major",
            inference_steps=16,
            seed=42,
        )
        assert request.bpm == 120
        assert request.key_scale == "C major"
        assert request.inference_steps == 16
        assert request.seed == 42

    def test_to_elevenlabs_request_ignores_ace_step_fields(self):
        """Test that to_elevenlabs_request() ignores ACE-Step fields."""
        request = MusicGenerationRequest(
            prompt="test",
            duration_ms=30000,
            bpm=120,
            key_scale="C major",
            inference_steps=16,
            seed=42,
        )
        api_request = request.to_elevenlabs_request()
        assert "bpm" not in api_request
        assert "key_scale" not in api_request
        assert "inference_steps" not in api_request
        assert "seed" not in api_request

    def test_to_elevenlabs_request_with_prompt(self):
        """Test conversion to ElevenLabs API format with prompt."""
        request = MusicGenerationRequest(
            prompt="Dramatic tension building",
            duration_ms=30000,
        )
        api_request = request.to_elevenlabs_request()
        assert api_request["prompt"] == "Dramatic tension building"
        assert api_request["music_length_ms"] == 30000
        assert api_request["force_instrumental"] is True

    def test_to_elevenlabs_request_with_sections(self):
        """Test conversion with composition sections."""
        request = MusicGenerationRequest(
            duration_ms=30000,
            mood=MusicMood.EPIC,
            genre=MusicGenre.ORCHESTRAL,
            sections=[
                CompositionSection(
                    name="intro",
                    duration_ms=10000,
                ),
                CompositionSection(
                    name="climax",
                    duration_ms=20000,
                    intensity="high",
                ),
            ],
        )
        api_request = request.to_elevenlabs_request()
        assert "composition_plan" in api_request
        assert len(api_request["composition_plan"]["sections"]) == 2


class TestCompositionSection:
    """Tests for CompositionSection dataclass."""

    def test_section_creation(self):
        """Test creating a composition section."""
        section = CompositionSection(
            name="build",
            duration_ms=10000,
            style="tense and building",
            intensity="medium",
        )
        assert section.name == "build"
        assert section.duration_ms == 10000
        assert section.style == "tense and building"
        assert section.intensity == "medium"

    def test_section_minimal(self):
        """Test section with minimal parameters."""
        section = CompositionSection(
            name="climax",
            duration_ms=15000,
        )
        assert section.name == "climax"
        assert section.duration_ms == 15000
        assert section.style is None
        assert section.intensity is None
