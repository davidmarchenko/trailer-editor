"""Tests for assembly models."""

import pytest

from video_editor.models.assembly import (
    AssemblyProgress,
    AssemblyResult,
    AssemblySpec,
    AudioSpec,
    ClipSpec,
    TransitionType,
)


class TestTransitionType:
    """Tests for TransitionType enum."""

    def test_all_transition_types(self):
        """Test that all transition types exist."""
        assert TransitionType.CUT.value == "cut"
        assert TransitionType.FADE.value == "fade"
        assert TransitionType.CROSSFADE.value == "crossfade"
        assert TransitionType.FADE_WHITE.value == "fade_white"

    def test_transition_from_string(self):
        """Test creating transition from string value."""
        assert TransitionType("cut") == TransitionType.CUT
        assert TransitionType("crossfade") == TransitionType.CROSSFADE


class TestClipSpec:
    """Tests for ClipSpec dataclass."""

    def test_clip_creation_minimal(self):
        """Test creating a clip with minimal parameters."""
        clip = ClipSpec(source_path="/path/to/video.mp4")
        assert clip.source_path == "/path/to/video.mp4"
        assert clip.start_time == 0.0
        assert clip.duration is None
        assert clip.end_time is None
        assert clip.transition == TransitionType.CUT
        assert clip.transition_duration == 0.5
        assert clip.speed == 1.0

    def test_clip_creation_full(self):
        """Test creating a clip with all parameters."""
        clip = ClipSpec(
            source_path="/path/to/video.mp4",
            start_time=5.0,
            duration=10.0,
            end_time=None,
            transition=TransitionType.CROSSFADE,
            transition_duration=1.0,
            speed=1.5,
        )
        assert clip.source_path == "/path/to/video.mp4"
        assert clip.start_time == 5.0
        assert clip.duration == 10.0
        assert clip.transition == TransitionType.CROSSFADE
        assert clip.transition_duration == 1.0
        assert clip.speed == 1.5

    def test_clip_with_end_time(self):
        """Test clip with end_time instead of duration."""
        clip = ClipSpec(
            source_path="/path/to/video.mp4",
            start_time=5.0,
            end_time=15.0,
        )
        assert clip.start_time == 5.0
        assert clip.end_time == 15.0
        assert clip.duration is None


class TestAudioSpec:
    """Tests for AudioSpec dataclass."""

    def test_audio_creation_minimal(self):
        """Test creating audio spec with minimal parameters."""
        audio = AudioSpec(source_path="/path/to/audio.mp3")
        assert audio.source_path == "/path/to/audio.mp3"
        assert audio.volume == 1.0
        assert audio.fade_in == 0.0
        assert audio.fade_out == 0.0
        assert audio.start_time == 0.0

    def test_audio_creation_full(self):
        """Test creating audio spec with all parameters."""
        audio = AudioSpec(
            source_path="/path/to/audio.mp3",
            volume=0.8,
            fade_in=1.0,
            fade_out=2.0,
            start_time=5.0,
            end_time=30.0,
        )
        assert audio.volume == 0.8
        assert audio.fade_in == 1.0
        assert audio.fade_out == 2.0
        assert audio.start_time == 5.0
        assert audio.end_time == 30.0


class TestAssemblySpec:
    """Tests for AssemblySpec dataclass."""

    def test_assembly_spec_minimal(self):
        """Test creating assembly spec with minimal parameters."""
        clips = [ClipSpec(source_path="/path/to/clip.mp4")]
        spec = AssemblySpec(
            clips=clips,
            output_path="/path/to/output.mp4",
        )
        assert len(spec.clips) == 1
        assert spec.output_path == "/path/to/output.mp4"
        assert spec.audio is None
        assert spec.resolution is None
        assert spec.fps is None

    def test_assembly_spec_full(self):
        """Test creating assembly spec with all parameters."""
        clips = [
            ClipSpec(source_path="/path/to/clip1.mp4", transition=TransitionType.CUT),
            ClipSpec(source_path="/path/to/clip2.mp4", transition=TransitionType.CROSSFADE),
        ]
        audio = AudioSpec(source_path="/path/to/music.mp3", volume=0.7)
        spec = AssemblySpec(
            clips=clips,
            audio=audio,
            output_path="/path/to/output.mp4",
            resolution=(1920, 1080),
            fps=30.0,
            video_codec="libx264",
            audio_codec="aac",
            preset="medium",
            fade_in=0.5,
            fade_out=1.0,
        )
        assert len(spec.clips) == 2
        assert spec.audio is not None
        assert spec.audio.volume == 0.7
        assert spec.resolution == (1920, 1080)
        assert spec.fps == 30.0
        assert spec.video_codec == "libx264"
        assert spec.preset == "medium"
        assert spec.fade_in == 0.5
        assert spec.fade_out == 1.0

    def test_assembly_spec_defaults(self):
        """Test assembly spec default values."""
        spec = AssemblySpec(
            clips=[ClipSpec(source_path="/path/to/clip.mp4")],
            output_path="/path/to/output.mp4",
        )
        assert spec.video_codec == "libx264"
        assert spec.audio_codec == "aac"
        assert spec.preset == "medium"
        assert spec.fade_in == 0.0
        assert spec.fade_out == 0.0


class TestAssemblyProgress:
    """Tests for AssemblyProgress dataclass."""

    def test_progress_creation(self):
        """Test creating assembly progress."""
        progress = AssemblyProgress(
            stage="trimming",
            progress=0.5,
            message="Trimming clip 2/4",
            current_clip=1,
            total_clips=4,
        )
        assert progress.stage == "trimming"
        assert progress.progress == 0.5
        assert progress.message == "Trimming clip 2/4"
        assert progress.current_clip == 1
        assert progress.total_clips == 4

    def test_progress_defaults(self):
        """Test progress default values."""
        progress = AssemblyProgress(
            stage="preparing",
            progress=0.0,
        )
        assert progress.message == ""
        assert progress.current_clip is None
        assert progress.total_clips == 0


class TestAssemblyResult:
    """Tests for AssemblyResult dataclass."""

    def test_result_success(self):
        """Test successful assembly result."""
        result = AssemblyResult(
            success=True,
            output_path="/path/to/output.mp4",
            duration=30.5,
            file_size=10485760,  # 10MB
        )
        assert result.success is True
        assert result.output_path == "/path/to/output.mp4"
        assert result.duration == 30.5
        assert result.file_size == 10485760
        assert result.error is None

    def test_result_failure(self):
        """Test failed assembly result."""
        result = AssemblyResult(
            success=False,
            error="FFmpeg failed: Input file not found",
        )
        assert result.success is False
        assert result.error == "FFmpeg failed: Input file not found"
        assert result.output_path is None
        assert result.duration == 0.0

    def test_result_defaults(self):
        """Test result default values."""
        result = AssemblyResult(success=True)
        assert result.output_path is None
        assert result.duration == 0.0
        assert result.file_size == 0
        assert result.error is None
