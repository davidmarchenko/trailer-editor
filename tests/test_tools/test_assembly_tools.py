"""Tests for assembly tools."""

import pytest

from video_editor.tools.base import ToolCategory
from video_editor.tools.assembly_tools import (
    AssembleTrailerTool,
    GetVideoDurationTool,
    GetVideoInfoTool,
    TrimVideoTool,
)
from video_editor.models.assembly import TransitionType


class TestAssembleTrailerTool:
    """Tests for AssembleTrailerTool."""

    def test_tool_properties(self, mock_assembly_service):
        """Test tool name, category, and tags."""
        tool = AssembleTrailerTool(mock_assembly_service)
        assert tool.name == "video_assemble"
        assert tool.category == ToolCategory.VIDEO
        assert "assemble" in tool.tags
        assert "trailer" in tool.tags
        assert "ffmpeg" in tool.tags

    def test_tool_description(self, mock_assembly_service):
        """Test tool description contains key info."""
        tool = AssembleTrailerTool(mock_assembly_service)
        desc = tool.description
        assert "Assemble" in desc
        assert "clips" in desc.lower()
        assert "music" in desc.lower()

    def test_input_schema(self, mock_assembly_service):
        """Test tool input schema."""
        tool = AssembleTrailerTool(mock_assembly_service)
        schema = tool.input_schema
        assert "clips" in schema["properties"]
        assert "music_path" in schema["properties"]
        assert "output_path" in schema["properties"]
        assert "fade_in" in schema["properties"]
        assert "fade_out" in schema["properties"]
        assert "clips" in schema["required"]
        assert "output_path" in schema["required"]

    @pytest.mark.asyncio
    async def test_execute_basic(self, mock_assembly_service):
        """Test basic assembly."""
        tool = AssembleTrailerTool(mock_assembly_service)
        result = await tool.execute(
            clips=[
                {"source_path": "/tmp/clip1.mp4"},
                {"source_path": "/tmp/clip2.mp4"},
            ],
            output_path="/tmp/output.mp4",
        )
        assert result["success"] is True
        assert result["output_path"] == "/tmp/output.mp4"
        assert "duration_seconds" in result
        assert mock_assembly_service.assemble_called is True

    @pytest.mark.asyncio
    async def test_execute_with_music(self, mock_assembly_service):
        """Test assembly with music."""
        tool = AssembleTrailerTool(mock_assembly_service)
        result = await tool.execute(
            clips=[
                {"source_path": "/tmp/clip1.mp4", "transition": "crossfade"},
                {"source_path": "/tmp/clip2.mp4"},
            ],
            music_path="/tmp/music.mp3",
            music_volume=0.8,
            music_fade_in=1.0,
            music_fade_out=2.0,
            output_path="/tmp/output.mp4",
        )
        assert result["success"] is True
        # Verify audio spec was passed
        spec = mock_assembly_service.last_spec
        assert spec.audio is not None
        assert spec.audio.source_path == "/tmp/music.mp3"
        assert spec.audio.volume == 0.8

    @pytest.mark.asyncio
    async def test_execute_with_transitions(self, mock_assembly_service):
        """Test assembly with transitions."""
        tool = AssembleTrailerTool(mock_assembly_service)
        result = await tool.execute(
            clips=[
                {"source_path": "/tmp/clip1.mp4", "transition": "cut"},
                {"source_path": "/tmp/clip2.mp4", "transition": "crossfade", "transition_duration": 1.0},
                {"source_path": "/tmp/clip3.mp4", "transition": "fade"},
            ],
            output_path="/tmp/output.mp4",
        )
        assert result["success"] is True
        spec = mock_assembly_service.last_spec
        assert len(spec.clips) == 3
        assert spec.clips[0].transition == TransitionType.CUT
        assert spec.clips[1].transition == TransitionType.CROSSFADE

    @pytest.mark.asyncio
    async def test_execute_with_fades(self, mock_assembly_service):
        """Test assembly with video fades."""
        tool = AssembleTrailerTool(mock_assembly_service)
        result = await tool.execute(
            clips=[{"source_path": "/tmp/clip1.mp4"}],
            output_path="/tmp/output.mp4",
            fade_in=0.5,
            fade_out=1.0,
        )
        assert result["success"] is True
        spec = mock_assembly_service.last_spec
        assert spec.fade_in == 0.5
        assert spec.fade_out == 1.0


class TestGetVideoDurationTool:
    """Tests for GetVideoDurationTool."""

    def test_tool_properties(self, mock_assembly_service):
        """Test tool name, category, and tags."""
        tool = GetVideoDurationTool(mock_assembly_service)
        assert tool.name == "video_get_duration"
        assert tool.category == ToolCategory.VIDEO
        assert "duration" in tool.tags

    def test_input_schema(self, mock_assembly_service):
        """Test tool input schema."""
        tool = GetVideoDurationTool(mock_assembly_service)
        schema = tool.input_schema
        assert "video_path" in schema["properties"]
        assert "video_path" in schema["required"]

    @pytest.mark.asyncio
    async def test_execute(self, mock_assembly_service):
        """Test getting video duration."""
        tool = GetVideoDurationTool(mock_assembly_service)
        result = await tool.execute(video_path="/tmp/test.mp4")
        assert result["success"] is True
        assert "duration_seconds" in result
        assert result["duration_seconds"] == 10.0  # Mock returns 10.0


class TestGetVideoInfoTool:
    """Tests for GetVideoInfoTool."""

    def test_tool_properties(self, mock_assembly_service):
        """Test tool name, category, and tags."""
        tool = GetVideoInfoTool(mock_assembly_service)
        assert tool.name == "video_get_info"
        assert tool.category == ToolCategory.VIDEO
        assert "info" in tool.tags
        assert "resolution" in tool.tags

    def test_input_schema(self, mock_assembly_service):
        """Test tool input schema."""
        tool = GetVideoInfoTool(mock_assembly_service)
        schema = tool.input_schema
        assert "video_path" in schema["properties"]
        assert "video_path" in schema["required"]

    @pytest.mark.asyncio
    async def test_execute(self, mock_assembly_service):
        """Test getting video info."""
        tool = GetVideoInfoTool(mock_assembly_service)
        result = await tool.execute(video_path="/tmp/test.mp4")
        assert result["success"] is True
        assert result["width"] == 1920
        assert result["height"] == 1080
        assert result["fps"] == 30.0
        assert result["duration_seconds"] == 10.0
        assert result["resolution"] == "1920x1080"


class TestTrimVideoTool:
    """Tests for TrimVideoTool."""

    def test_tool_properties(self, mock_assembly_service):
        """Test tool name, category, and tags."""
        tool = TrimVideoTool(mock_assembly_service)
        assert tool.name == "video_trim"
        assert tool.category == ToolCategory.VIDEO
        assert "trim" in tool.tags
        assert "cut" in tool.tags

    def test_input_schema(self, mock_assembly_service):
        """Test tool input schema."""
        tool = TrimVideoTool(mock_assembly_service)
        schema = tool.input_schema
        assert "input_path" in schema["properties"]
        assert "output_path" in schema["properties"]
        assert "start_time" in schema["properties"]
        assert "duration" in schema["properties"]
        assert "end_time" in schema["properties"]
        assert "input_path" in schema["required"]
        assert "output_path" in schema["required"]

    @pytest.mark.asyncio
    async def test_execute_with_duration(self, mock_assembly_service):
        """Test trimming with duration."""
        tool = TrimVideoTool(mock_assembly_service)
        result = await tool.execute(
            input_path="/tmp/input.mp4",
            output_path="/tmp/output.mp4",
            start_time=5.0,
            duration=10.0,
        )
        assert result["success"] is True
        assert result["output_path"] == "/tmp/output.mp4"
        spec = mock_assembly_service.last_spec
        assert spec.clips[0].start_time == 5.0
        assert spec.clips[0].duration == 10.0

    @pytest.mark.asyncio
    async def test_execute_with_end_time(self, mock_assembly_service):
        """Test trimming with end time."""
        tool = TrimVideoTool(mock_assembly_service)
        result = await tool.execute(
            input_path="/tmp/input.mp4",
            output_path="/tmp/output.mp4",
            start_time=5.0,
            end_time=15.0,
        )
        assert result["success"] is True
        spec = mock_assembly_service.last_spec
        assert spec.clips[0].start_time == 5.0
        assert spec.clips[0].end_time == 15.0
