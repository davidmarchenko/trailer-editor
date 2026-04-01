"""Tests for audio mixer service."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from video_editor.services.audio_mixer import (
    AudioMixer,
    AudioTrack,
    AudioEffect,
    AudioEffectType,
    MixSpec,
    SoundEffect,
    VolumePoint,
)


class TestVolumePoint:
    """Tests for VolumePoint dataclass."""

    def test_volume_point_creation(self):
        """Test creating a volume point."""
        point = VolumePoint(timestamp=5.0, volume=0.8)
        assert point.timestamp == 5.0
        assert point.volume == 0.8
        assert point.curve == "linear"

    def test_volume_point_with_curve(self):
        """Test volume point with custom curve."""
        point = VolumePoint(timestamp=10.0, volume=1.2, curve="exponential")
        assert point.curve == "exponential"


class TestAudioEffect:
    """Tests for AudioEffect dataclass."""

    def test_compressor_filter(self):
        """Test compressor FFmpeg filter generation."""
        effect = AudioEffect(
            effect_type=AudioEffectType.COMPRESSOR,
            params={"threshold": -20, "ratio": 4, "attack": 5, "release": 100, "makeup": 4},
        )
        filter_str = effect.to_ffmpeg_filter()
        assert "acompressor" in filter_str
        assert "threshold=-20dB" in filter_str
        assert "ratio=4" in filter_str

    def test_compressor_defaults(self):
        """Test compressor with default params."""
        effect = AudioEffect(effect_type=AudioEffectType.COMPRESSOR)
        filter_str = effect.to_ffmpeg_filter()
        assert "acompressor" in filter_str

    def test_limiter_filter(self):
        """Test limiter FFmpeg filter generation."""
        effect = AudioEffect(
            effect_type=AudioEffectType.LIMITER,
            params={"limit": -1},
        )
        filter_str = effect.to_ffmpeg_filter()
        assert "alimiter" in filter_str
        assert "limit=-1dB" in filter_str

    def test_lowpass_filter(self):
        """Test low-pass filter generation."""
        effect = AudioEffect(
            effect_type=AudioEffectType.LOW_PASS,
            params={"frequency": 1000},
        )
        filter_str = effect.to_ffmpeg_filter()
        assert "lowpass" in filter_str
        assert "f=1000" in filter_str

    def test_highpass_filter(self):
        """Test high-pass filter generation."""
        effect = AudioEffect(
            effect_type=AudioEffectType.HIGH_PASS,
            params={"frequency": 80},
        )
        filter_str = effect.to_ffmpeg_filter()
        assert "highpass" in filter_str
        assert "f=80" in filter_str

    def test_reverb_filter(self):
        """Test reverb FFmpeg filter generation."""
        effect = AudioEffect(
            effect_type=AudioEffectType.REVERB,
            params={"wet": 0.3, "delay_ms": 60, "decay": 0.4},
        )
        filter_str = effect.to_ffmpeg_filter()
        assert "aecho" in filter_str

    def test_eq_filter(self):
        """Test EQ FFmpeg filter generation."""
        effect = AudioEffect(
            effect_type=AudioEffectType.EQ,
            params={"low_gain": 2, "mid_gain": 0, "high_gain": 1},
        )
        filter_str = effect.to_ffmpeg_filter()
        assert "equalizer" in filter_str

    def test_eq_filter_no_changes(self):
        """Test EQ with all gains at 0."""
        effect = AudioEffect(
            effect_type=AudioEffectType.EQ,
            params={"low_gain": 0, "mid_gain": 0, "high_gain": 0},
        )
        filter_str = effect.to_ffmpeg_filter()
        assert filter_str == "anull"


class TestAudioTrack:
    """Tests for AudioTrack dataclass."""

    def test_track_creation_minimal(self):
        """Test creating a track with minimal params."""
        track = AudioTrack(source_path="/path/to/audio.mp3")
        assert track.source_path == "/path/to/audio.mp3"
        assert track.name == "audio"
        assert track.volume_envelope == []
        assert track.effects == []
        assert track.start_time == 0.0
        assert track.fade_in == 0.0
        assert track.fade_out == 0.0

    def test_track_creation_full(self):
        """Test creating a track with all params."""
        envelope = [
            VolumePoint(timestamp=0.0, volume=0.5),
            VolumePoint(timestamp=10.0, volume=1.0),
        ]
        effects = [
            AudioEffect(AudioEffectType.COMPRESSOR),
        ]
        track = AudioTrack(
            source_path="/path/to/audio.mp3",
            name="music",
            volume_envelope=envelope,
            effects=effects,
            start_time=1.0,
            trim_start=5.0,
            trim_end=35.0,
            fade_in=0.5,
            fade_out=1.0,
        )
        assert track.name == "music"
        assert len(track.volume_envelope) == 2
        assert len(track.effects) == 1
        assert track.trim_start == 5.0
        assert track.trim_end == 35.0

    def test_get_volume_at_empty_envelope(self):
        """Test getting volume with no envelope."""
        track = AudioTrack(source_path="/path/to/audio.mp3")
        assert track.get_volume_at(5.0) == 1.0

    def test_get_volume_at_single_point(self):
        """Test getting volume with single point envelope."""
        track = AudioTrack(
            source_path="/path/to/audio.mp3",
            volume_envelope=[VolumePoint(timestamp=5.0, volume=0.8)],
        )
        # Before point
        assert track.get_volume_at(2.0) == 0.8
        # At point
        assert track.get_volume_at(5.0) == 0.8
        # After point
        assert track.get_volume_at(10.0) == 0.8

    def test_get_volume_at_interpolation(self):
        """Test volume interpolation between points."""
        track = AudioTrack(
            source_path="/path/to/audio.mp3",
            volume_envelope=[
                VolumePoint(timestamp=0.0, volume=0.5),
                VolumePoint(timestamp=10.0, volume=1.0),
            ],
        )
        # At start
        assert track.get_volume_at(0.0) == 0.5
        # At end
        assert track.get_volume_at(10.0) == 1.0
        # Midpoint (should be interpolated)
        assert track.get_volume_at(5.0) == 0.75

    def test_get_volume_at_multiple_points(self):
        """Test volume with multiple envelope points."""
        track = AudioTrack(
            source_path="/path/to/audio.mp3",
            volume_envelope=[
                VolumePoint(timestamp=0.0, volume=0.5),
                VolumePoint(timestamp=5.0, volume=1.0),
                VolumePoint(timestamp=10.0, volume=0.7),
            ],
        )
        assert track.get_volume_at(0.0) == 0.5
        assert track.get_volume_at(5.0) == 1.0
        assert track.get_volume_at(10.0) == 0.7
        # Between first two points
        assert track.get_volume_at(2.5) == 0.75


class TestSoundEffect:
    """Tests for SoundEffect dataclass."""

    def test_sound_effect_creation(self):
        """Test creating a sound effect."""
        sfx = SoundEffect(
            source_path="/path/to/whoosh.wav",
            timestamp=5.0,
            volume=0.8,
            fade_in=0.1,
            fade_out=0.2,
        )
        assert sfx.source_path == "/path/to/whoosh.wav"
        assert sfx.timestamp == 5.0
        assert sfx.volume == 0.8
        assert sfx.fade_in == 0.1
        assert sfx.fade_out == 0.2

    def test_sound_effect_defaults(self):
        """Test sound effect default values."""
        sfx = SoundEffect(source_path="/path/to/impact.wav", timestamp=10.0)
        assert sfx.volume == 1.0
        assert sfx.fade_in == 0.0
        assert sfx.fade_out == 0.0


class TestMixSpec:
    """Tests for MixSpec dataclass."""

    def test_mix_spec_minimal(self):
        """Test creating a mix spec with minimal params."""
        music = AudioTrack(source_path="/path/to/music.mp3")
        spec = MixSpec(music_track=music)
        assert spec.music_track == music
        assert spec.sound_effects == []
        assert spec.master_effects == []
        assert spec.output_path == ""
        assert spec.duration is None

    def test_mix_spec_full(self):
        """Test creating a full mix spec."""
        music = AudioTrack(source_path="/path/to/music.mp3")
        sfx = [SoundEffect(source_path="/path/to/whoosh.wav", timestamp=5.0)]
        master = [AudioEffect(AudioEffectType.LIMITER)]

        spec = MixSpec(
            music_track=music,
            sound_effects=sfx,
            master_effects=master,
            output_path="/path/to/output.wav",
            duration=30.0,
        )
        assert len(spec.sound_effects) == 1
        assert len(spec.master_effects) == 1
        assert spec.output_path == "/path/to/output.wav"
        assert spec.duration == 30.0


class TestAudioMixer:
    """Tests for AudioMixer service."""

    @pytest.fixture
    def mixer(self):
        """Create an AudioMixer instance."""
        return AudioMixer()

    def test_mixer_creation(self, mixer):
        """Test creating a mixer."""
        assert mixer.ffmpeg_path == "ffmpeg"
        assert mixer._verified is False

    def test_mixer_custom_ffmpeg_path(self):
        """Test mixer with custom FFmpeg path."""
        mixer = AudioMixer(ffmpeg_path="/usr/local/bin/ffmpeg")
        assert mixer.ffmpeg_path == "/usr/local/bin/ffmpeg"

    @pytest.mark.asyncio
    async def test_connect_success(self, mixer):
        """Test successful connection."""
        with patch("asyncio.create_subprocess_exec") as mock_exec:
            mock_proc = AsyncMock()
            mock_proc.returncode = 0
            mock_proc.communicate = AsyncMock(return_value=(b"ffmpeg version 5.0", b""))
            mock_exec.return_value = mock_proc

            await mixer.connect()
            assert mixer._verified is True

    @pytest.mark.asyncio
    async def test_connect_ffmpeg_not_found(self, mixer):
        """Test connection when FFmpeg not found."""
        with patch("asyncio.create_subprocess_exec") as mock_exec:
            mock_proc = AsyncMock()
            mock_proc.returncode = 1
            mock_proc.communicate = AsyncMock(return_value=(b"", b"not found"))
            mock_exec.return_value = mock_proc

            with pytest.raises(RuntimeError) as excinfo:
                await mixer.connect()
            assert "FFmpeg not found" in str(excinfo.value)

    @pytest.mark.asyncio
    async def test_close(self, mixer):
        """Test closing the mixer."""
        await mixer.close()  # Should not raise

    def test_build_volume_expression_empty(self, mixer):
        """Test building volume expression with no points."""
        expr = mixer._build_volume_expression([])
        assert expr == "1.0"

    def test_build_volume_expression_single_point(self, mixer):
        """Test building volume expression with single point."""
        points = [VolumePoint(timestamp=5.0, volume=0.8)]
        expr = mixer._build_volume_expression(points)
        assert "0.8" in expr

    def test_build_volume_expression_two_points(self, mixer):
        """Test building volume expression with two points."""
        points = [
            VolumePoint(timestamp=0.0, volume=0.5),
            VolumePoint(timestamp=10.0, volume=1.0),
        ]
        expr = mixer._build_volume_expression(points)
        # Should contain interpolation logic
        assert "if" in expr
        assert "lt" in expr
        assert "0.5" in expr
        assert "1.0" in expr

    def test_create_trailer_envelope(self, mixer):
        """Test creating trailer-style volume envelope."""
        segments = [
            {"name": "intro", "start_time": 0.0, "end_time": 6.0},
            {"name": "build", "start_time": 6.0, "end_time": 16.0},
            {"name": "climax", "start_time": 16.0, "end_time": 25.0},
            {"name": "outro", "start_time": 25.0, "end_time": 30.0},
        ]
        envelope = mixer.create_trailer_envelope(30.0, segments)

        assert len(envelope) > 0
        # Check that volumes vary appropriately
        volumes = [p.volume for p in envelope]
        assert min(volumes) < 1.0  # Some points below unity
        assert max(volumes) >= 1.0  # Climax at or above unity

    def test_create_trailer_master_chain(self, mixer):
        """Test creating trailer master effects chain."""
        chain = mixer.create_trailer_master_chain()

        assert len(chain) >= 3
        effect_types = [e.effect_type for e in chain]
        assert AudioEffectType.HIGH_PASS in effect_types
        assert AudioEffectType.COMPRESSOR in effect_types
        assert AudioEffectType.LIMITER in effect_types


class TestAudioEffectType:
    """Tests for AudioEffectType enum."""

    def test_all_effect_types_exist(self):
        """Test that all effect types are defined."""
        assert AudioEffectType.COMPRESSOR.value == "compressor"
        assert AudioEffectType.LIMITER.value == "limiter"
        assert AudioEffectType.LOW_PASS.value == "lowpass"
        assert AudioEffectType.HIGH_PASS.value == "highpass"
        assert AudioEffectType.REVERB.value == "reverb"
        assert AudioEffectType.DELAY.value == "delay"
        assert AudioEffectType.EQ.value == "eq"
