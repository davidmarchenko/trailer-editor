"""Tests for music analysis service."""

import pytest
import numpy as np
from unittest.mock import patch, MagicMock

from video_editor.services.music_analysis_service import (
    MusicAnalysisService,
    MusicAnalysisError,
)
from video_editor.models.music import MusicAnalysis


class TestMusicAnalysisService:
    """Tests for MusicAnalysisService."""

    @pytest.mark.asyncio
    async def test_connect_and_backend(self):
        """Test connecting and checking backend."""
        service = MusicAnalysisService()
        try:
            await service.connect()
            # Backend should be essentia or librosa if connected successfully
            assert service.backend in ["essentia", "librosa"]
        except MusicAnalysisError:
            # No backend available - this is expected in test environments
            # without essentia or librosa installed
            assert service.backend is None

    @pytest.mark.asyncio
    async def test_close(self):
        """Test closing service."""
        service = MusicAnalysisService()
        await service.close()  # Should not raise


class TestMusicAnalysisResult:
    """Tests for music analysis result methods."""

    @pytest.fixture
    def analysis(self):
        """Create a test analysis."""
        from tests.conftest import create_mock_analysis
        return create_mock_analysis()

    def test_analysis_get_beats_in_range(self, analysis):
        """Test getting beats within a time range."""
        beats = analysis.get_beats_in_range(0.0, 5.0)
        assert len(beats) > 0
        for beat in beats:
            assert 0.0 <= beat.timestamp <= 5.0

    def test_analysis_get_beats_empty_range(self, analysis):
        """Test getting beats in empty range."""
        beats = analysis.get_beats_in_range(100.0, 101.0)
        assert len(beats) == 0

    def test_analysis_get_downbeats_in_range(self, analysis):
        """Test getting downbeats within a time range."""
        downbeats = analysis.get_downbeats_in_range(0.0, 10.0)
        assert len(downbeats) > 0
        for db in downbeats:
            assert 0.0 <= db <= 10.0

    def test_analysis_get_segment_at(self, analysis):
        """Test getting segment at specific timestamp."""
        # Test in middle of first segment
        segment = analysis.get_segment_at(3.0)
        assert segment is not None
        assert segment.name == "intro"

        # Test in middle of last segment
        segment = analysis.get_segment_at(27.0)
        assert segment is not None
        assert segment.name == "outro"

    def test_analysis_get_segment_at_exact_boundary(self, analysis):
        """Test getting segment at exact boundary."""
        # At segment boundary, should get the segment starting there
        segment_duration = 30.0 / 4  # 7.5 seconds per segment
        segment = analysis.get_segment_at(segment_duration)
        assert segment is not None
        # Should be 'build' (second segment) due to exclusive upper bound
        assert segment.name == "build"

    def test_analysis_get_segment_at_end(self, analysis):
        """Test getting segment at track end."""
        segment = analysis.get_segment_at(30.0)
        assert segment is not None
        assert segment.name == "outro"

    def test_analysis_get_energy_at(self, analysis):
        """Test getting energy at timestamp."""
        energy = analysis.get_energy_at(15.0)
        assert 0.0 <= energy <= 1.0

    def test_analysis_get_energy_at_boundaries(self, analysis):
        """Test energy at track boundaries."""
        # Start
        energy_start = analysis.get_energy_at(0.0)
        assert energy_start >= 0.0

        # End (should handle gracefully)
        energy_end = analysis.get_energy_at(30.0)
        assert energy_end >= 0.0

    def test_analysis_find_nearest_cut_point(self, analysis):
        """Test finding nearest cut point."""
        # Find cut point near a downbeat
        cut = analysis.find_nearest_cut_point(2.0, tolerance=1.0)
        assert cut is not None

    def test_analysis_find_nearest_cut_point_exact_match(self, analysis):
        """Test finding cut point with exact match."""
        # Use a known downbeat
        if analysis.downbeats:
            target = analysis.downbeats[0]
            cut = analysis.find_nearest_cut_point(target, tolerance=0.1)
            assert abs(cut - target) < 0.1

    def test_analysis_find_nearest_cut_point_no_match(self, analysis):
        """Test finding cut point with no match in tolerance."""
        # Very tight tolerance at non-cut-point
        cut = analysis.find_nearest_cut_point(0.123, tolerance=0.001)
        # Should return target or very close
        assert abs(cut - 0.123) <= 0.001 or cut == 0.123


class TestAnalysisEdgeCases:
    """Tests for edge cases in music analysis."""

    def test_empty_energy_curve(self):
        """Test get_energy_at with empty energy curve."""
        from video_editor.models.music import MusicAnalysis, Beat, MusicSegment

        analysis = MusicAnalysis(
            duration=30.0,
            tempo=120.0,
            time_signature="4/4",
            beats=[],
            downbeats=[],
            segments=[],
            energy_curve=[],  # Empty
            cut_points=[],
        )
        # Should return default value
        energy = analysis.get_energy_at(15.0)
        assert energy == 0.5  # Default

    def test_single_energy_point(self):
        """Test energy interpolation with single point."""
        from video_editor.models.music import MusicAnalysis

        analysis = MusicAnalysis(
            duration=30.0,
            tempo=120.0,
            time_signature="4/4",
            beats=[],
            downbeats=[],
            segments=[],
            energy_curve=[(15.0, 0.7)],  # Single point
            cut_points=[],
        )
        # At the point
        energy = analysis.get_energy_at(15.0)
        assert energy == 0.7

    def test_empty_segments(self):
        """Test get_segment_at with no segments."""
        from video_editor.models.music import MusicAnalysis

        analysis = MusicAnalysis(
            duration=30.0,
            tempo=120.0,
            time_signature="4/4",
            beats=[],
            downbeats=[],
            segments=[],  # Empty
            energy_curve=[],
            cut_points=[],
        )
        segment = analysis.get_segment_at(15.0)
        assert segment is None

    def test_empty_cut_points(self):
        """Test find_nearest_cut_point with no cut points."""
        from video_editor.models.music import MusicAnalysis

        analysis = MusicAnalysis(
            duration=30.0,
            tempo=120.0,
            time_signature="4/4",
            beats=[],
            downbeats=[],
            segments=[],
            energy_curve=[],
            cut_points=[],  # Empty
        )
        # Should return target when no cut points
        cut = analysis.find_nearest_cut_point(15.0, tolerance=1.0)
        assert cut == 15.0
