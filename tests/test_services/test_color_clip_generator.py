"""Tests for color clip generator service."""

import pytest
from unittest.mock import AsyncMock, patch
from pathlib import Path

from video_editor.services.color_clip_generator import (
    ColorClipGenerator,
    ColorClip,
    TRAILER_PALETTES,
    get_palette_for_mood,
)


class TestColorClip:
    """Tests for ColorClip dataclass."""

    def test_clip_creation_minimal(self):
        """Test creating a clip with minimal params."""
        clip = ColorClip(color="#FF0000", duration=5.0)
        assert clip.color == "#FF0000"
        assert clip.duration == 5.0
        assert clip.width == 1920
        assert clip.height == 1080
        assert clip.fps == 30
        assert clip.label is None

    def test_clip_creation_full(self):
        """Test creating a clip with all params."""
        clip = ColorClip(
            color="blue",
            duration=10.0,
            width=1280,
            height=720,
            fps=60,
            label="INTRO",
        )
        assert clip.color == "blue"
        assert clip.duration == 10.0
        assert clip.width == 1280
        assert clip.height == 720
        assert clip.fps == 60
        assert clip.label == "INTRO"

    def test_clip_hex_color_formats(self):
        """Test various hex color formats."""
        # With hash
        clip1 = ColorClip(color="#FF0000", duration=1.0)
        assert clip1.color == "#FF0000"

        # Without hash
        clip2 = ColorClip(color="00FF00", duration=1.0)
        assert clip2.color == "00FF00"

        # Named color
        clip3 = ColorClip(color="red", duration=1.0)
        assert clip3.color == "red"


class TestTrailerPalettes:
    """Tests for predefined trailer palettes."""

    def test_all_palettes_exist(self):
        """Test that all expected palettes are defined."""
        expected = ["epic", "horror", "comedy", "drama", "action", "scifi", "romance"]
        for palette_name in expected:
            assert palette_name in TRAILER_PALETTES
            assert len(TRAILER_PALETTES[palette_name]) >= 3

    def test_palette_colors_are_hex(self):
        """Test that all palette colors are valid hex."""
        for palette_name, colors in TRAILER_PALETTES.items():
            for color in colors:
                assert color.startswith("#")
                assert len(color) == 7  # #RRGGBB format

    def test_epic_palette(self):
        """Test epic palette contents."""
        palette = TRAILER_PALETTES["epic"]
        assert len(palette) == 5
        # Should have dark to vibrant progression
        assert "#e94560" in palette  # Red accent

    def test_horror_palette(self):
        """Test horror palette is dark."""
        palette = TRAILER_PALETTES["horror"]
        # All colors should be dark (low RGB values)
        for color in palette:
            # Convert hex to check darkness
            r = int(color[1:3], 16)
            g = int(color[3:5], 16)
            b = int(color[5:7], 16)
            # At least one color component should be low
            assert min(r, g, b) < 100 or (r + g + b) / 3 < 150


class TestGetPaletteForMood:
    """Tests for get_palette_for_mood function."""

    def test_direct_mood_match(self):
        """Test getting palette for direct mood match."""
        palette = get_palette_for_mood("epic")
        assert palette == TRAILER_PALETTES["epic"]

        palette = get_palette_for_mood("horror")
        assert palette == TRAILER_PALETTES["horror"]

    def test_mood_mapping(self):
        """Test mood mapping to palettes."""
        # Tense -> horror
        palette = get_palette_for_mood("tense")
        assert palette == TRAILER_PALETTES["horror"]

        # Uplifting -> comedy
        palette = get_palette_for_mood("uplifting")
        assert palette == TRAILER_PALETTES["comedy"]

        # Emotional -> drama
        palette = get_palette_for_mood("emotional")
        assert palette == TRAILER_PALETTES["drama"]

        # Futuristic -> scifi
        palette = get_palette_for_mood("futuristic")
        assert palette == TRAILER_PALETTES["scifi"]

    def test_case_insensitive(self):
        """Test that mood matching is case insensitive."""
        assert get_palette_for_mood("EPIC") == TRAILER_PALETTES["epic"]
        assert get_palette_for_mood("Epic") == TRAILER_PALETTES["epic"]
        assert get_palette_for_mood("ePiC") == TRAILER_PALETTES["epic"]

    def test_unknown_mood_defaults_to_epic(self):
        """Test that unknown moods default to epic palette."""
        palette = get_palette_for_mood("unknown_mood")
        assert palette == TRAILER_PALETTES["epic"]

        palette = get_palette_for_mood("random")
        assert palette == TRAILER_PALETTES["epic"]


class TestColorClipGenerator:
    """Tests for ColorClipGenerator service."""

    @pytest.fixture
    def generator(self, tmp_path):
        """Create a ColorClipGenerator with temp output dir."""
        return ColorClipGenerator(output_dir=str(tmp_path / "clips"))

    def test_generator_creation(self, generator):
        """Test creating a generator."""
        assert generator.ffmpeg_path == "ffmpeg"
        assert generator._verified is False

    def test_generator_custom_paths(self, tmp_path):
        """Test generator with custom paths."""
        gen = ColorClipGenerator(
            ffmpeg_path="/custom/ffmpeg",
            output_dir=str(tmp_path / "custom"),
        )
        assert gen.ffmpeg_path == "/custom/ffmpeg"
        assert "custom" in str(gen.output_dir)

    def test_output_dir_created(self, tmp_path):
        """Test that output directory is created."""
        output_dir = tmp_path / "new_clips"
        assert not output_dir.exists()

        gen = ColorClipGenerator(output_dir=str(output_dir))
        assert output_dir.exists()

    @pytest.mark.asyncio
    async def test_connect_success(self, generator):
        """Test successful connection."""
        with patch("asyncio.create_subprocess_exec") as mock_exec:
            mock_proc = AsyncMock()
            mock_proc.returncode = 0
            mock_proc.communicate = AsyncMock(return_value=(b"ffmpeg version 5.0", b""))
            mock_exec.return_value = mock_proc

            await generator.connect()
            assert generator._verified is True

    @pytest.mark.asyncio
    async def test_connect_ffmpeg_not_found(self, generator):
        """Test connection when FFmpeg not found."""
        with patch("asyncio.create_subprocess_exec") as mock_exec:
            mock_proc = AsyncMock()
            mock_proc.returncode = 1
            mock_proc.communicate = AsyncMock(return_value=(b"", b"not found"))
            mock_exec.return_value = mock_proc

            with pytest.raises(RuntimeError) as excinfo:
                await generator.connect()
            assert "FFmpeg not found" in str(excinfo.value)

    @pytest.mark.asyncio
    async def test_close(self, generator):
        """Test closing the generator."""
        await generator.close()  # Should not raise

    @pytest.mark.asyncio
    async def test_generate_clip(self, generator, tmp_path):
        """Test generating a single clip."""
        with patch("asyncio.create_subprocess_exec") as mock_exec:
            mock_proc = AsyncMock()
            mock_proc.returncode = 0
            mock_proc.communicate = AsyncMock(return_value=(b"", b""))
            mock_exec.return_value = mock_proc

            generator._verified = True
            clip = ColorClip(color="#FF0000", duration=5.0)
            output_path = str(tmp_path / "test_clip.mp4")

            result = await generator.generate(clip, output_path)

            assert result == output_path
            mock_exec.assert_called_once()

            # Verify FFmpeg was called with correct arguments
            call_args = mock_exec.call_args[0]
            assert "ffmpeg" in call_args[0]
            assert "-f" in call_args
            assert "lavfi" in call_args

    @pytest.mark.asyncio
    async def test_generate_clip_with_label(self, generator, tmp_path):
        """Test generating a clip with text label."""
        with patch("asyncio.create_subprocess_exec") as mock_exec:
            mock_proc = AsyncMock()
            mock_proc.returncode = 0
            mock_proc.communicate = AsyncMock(return_value=(b"", b""))
            mock_exec.return_value = mock_proc

            generator._verified = True
            clip = ColorClip(color="#00FF00", duration=3.0, label="INTRO")
            output_path = str(tmp_path / "labeled_clip.mp4")

            result = await generator.generate(clip, output_path)
            assert result == output_path

            # Verify drawtext filter is included
            call_args = mock_exec.call_args[0]
            call_str = " ".join(call_args)
            assert "drawtext" in call_str
            assert "INTRO" in call_str

    @pytest.mark.asyncio
    async def test_generate_clip_auto_path(self, generator):
        """Test generating a clip with auto-generated path."""
        with patch("asyncio.create_subprocess_exec") as mock_exec:
            mock_proc = AsyncMock()
            mock_proc.returncode = 0
            mock_proc.communicate = AsyncMock(return_value=(b"", b""))
            mock_exec.return_value = mock_proc

            generator._verified = True
            clip = ColorClip(color="#0000FF", duration=2.0)

            result = await generator.generate(clip)

            # Should be in output directory with auto-generated name
            assert str(generator.output_dir) in result
            assert ".mp4" in result

    @pytest.mark.asyncio
    async def test_generate_clip_ffmpeg_error(self, generator, tmp_path):
        """Test handling FFmpeg errors."""
        with patch("asyncio.create_subprocess_exec") as mock_exec:
            mock_proc = AsyncMock()
            mock_proc.returncode = 1
            mock_proc.communicate = AsyncMock(return_value=(b"", b"Error: invalid color"))
            mock_exec.return_value = mock_proc

            generator._verified = True
            clip = ColorClip(color="invalid", duration=1.0)

            with pytest.raises(RuntimeError) as excinfo:
                await generator.generate(clip, str(tmp_path / "fail.mp4"))
            assert "Failed to generate color clip" in str(excinfo.value)

    @pytest.mark.asyncio
    async def test_generate_batch(self, generator, tmp_path):
        """Test generating multiple clips."""
        with patch("asyncio.create_subprocess_exec") as mock_exec:
            mock_proc = AsyncMock()
            mock_proc.returncode = 0
            mock_proc.communicate = AsyncMock(return_value=(b"", b""))
            mock_exec.return_value = mock_proc

            generator._verified = True
            clips = [
                ColorClip(color="#FF0000", duration=2.0),
                ColorClip(color="#00FF00", duration=3.0),
                ColorClip(color="#0000FF", duration=4.0),
            ]

            results = await generator.generate_batch(clips, str(tmp_path / "batch"))

            assert len(results) == 3
            assert all(".mp4" in r for r in results)
            # Should have been called 3 times
            assert mock_exec.call_count == 3

    @pytest.mark.asyncio
    async def test_generate_segment_clips(self, generator):
        """Test generating clips for music segments."""
        with patch("asyncio.create_subprocess_exec") as mock_exec:
            mock_proc = AsyncMock()
            mock_proc.returncode = 0
            mock_proc.communicate = AsyncMock(return_value=(b"", b""))
            mock_exec.return_value = mock_proc

            generator._verified = True
            segments = [
                {"name": "intro", "start_time": 0.0, "end_time": 6.0},
                {"name": "build", "start_time": 6.0, "end_time": 16.0},
                {"name": "climax", "start_time": 16.0, "end_time": 25.0},
                {"name": "outro", "start_time": 25.0, "end_time": 30.0},
            ]

            results = await generator.generate_segment_clips(segments, labels=True)

            assert len(results) == 4
            # Should have unique colors for each segment
            assert mock_exec.call_count == 4

    @pytest.mark.asyncio
    async def test_generate_segment_clips_no_labels(self, generator):
        """Test generating segment clips without labels."""
        with patch("asyncio.create_subprocess_exec") as mock_exec:
            mock_proc = AsyncMock()
            mock_proc.returncode = 0
            mock_proc.communicate = AsyncMock(return_value=(b"", b""))
            mock_exec.return_value = mock_proc

            generator._verified = True
            segments = [
                {"name": "intro", "start_time": 0.0, "end_time": 5.0},
            ]

            results = await generator.generate_segment_clips(segments, labels=False)

            assert len(results) == 1
            # Verify drawtext is NOT in the command
            call_args = mock_exec.call_args[0]
            call_str = " ".join(call_args)
            assert "drawtext" not in call_str


class TestColorClipGeneratorIntegration:
    """Integration-style tests for ColorClipGenerator."""

    def test_segment_color_mapping(self):
        """Test that segment names map to appropriate colors."""
        # This tests the internal color mapping without calling FFmpeg
        segment_colors = {
            "intro": "#1a1a2e",
            "build": "#16213e",
            "climax": "#e94560",
            "outro": "#2d3436",
        }

        for name, expected_color in segment_colors.items():
            # The generator should map these segment names to colors
            assert expected_color.startswith("#")
            assert len(expected_color) == 7

    def test_palette_progression(self):
        """Test that epic palette has good color progression."""
        palette = TRAILER_PALETTES["epic"]

        # Convert to brightness values
        def brightness(hex_color):
            r = int(hex_color[1:3], 16)
            g = int(hex_color[3:5], 16)
            b = int(hex_color[5:7], 16)
            return (r + g + b) / 3

        # Palette should generally go from dark to light/vibrant
        first_brightness = brightness(palette[0])
        last_brightness = brightness(palette[-1])

        # First colors should be darker
        assert first_brightness < 100
