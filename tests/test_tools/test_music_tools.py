"""Tests for music tools."""

import pytest

from video_editor.tools.base import ToolCategory
from video_editor.tools.music_tools import (
    AnalyzeMusicTool,
    CheckMusicServiceTool,
    GenerateMusicTool,
    GetCutPointsTool,
    ListMusicMoodsTool,
    SyncShotsToMusicTool,
)
from video_editor.models.music import MusicMood, MusicGenre


class TestGenerateMusicTool:
    """Tests for GenerateMusicTool."""

    def test_tool_properties(self, mock_music_gen_service):
        """Test tool name, category, and tags."""
        tool = GenerateMusicTool(mock_music_gen_service)
        assert tool.name == "music_generate"
        assert tool.category == ToolCategory.MUSIC
        assert "generate" in tool.tags
        assert "elevenlabs" in tool.tags

    def test_tool_description(self, mock_music_gen_service):
        """Test tool description contains key info."""
        tool = GenerateMusicTool(mock_music_gen_service)
        desc = tool.description
        assert "Generate" in desc
        assert "music" in desc.lower()
        assert "mood" in desc.lower()

    def test_input_schema(self, mock_music_gen_service):
        """Test tool input schema."""
        tool = GenerateMusicTool(mock_music_gen_service)
        schema = tool.input_schema
        assert schema["type"] == "object"
        assert "prompt" in schema["properties"]
        assert "mood" in schema["properties"]
        assert "genre" in schema["properties"]
        assert "duration_seconds" in schema["properties"]
        assert "structure" in schema["properties"]

    @pytest.mark.asyncio
    async def test_execute_with_mood_genre(self, mock_music_gen_service):
        """Test generating music with mood and genre."""
        tool = GenerateMusicTool(mock_music_gen_service)
        result = await tool.execute(
            mood="epic",
            genre="cinematic",
            duration_seconds=30,
        )
        assert result["success"] is True
        assert "track_id" in result
        assert "file_path" in result
        assert result["duration_seconds"] == 30.0
        assert mock_music_gen_service.generate_called is True

    @pytest.mark.asyncio
    async def test_execute_with_prompt(self, mock_music_gen_service):
        """Test generating music with text prompt."""
        tool = GenerateMusicTool(mock_music_gen_service)
        result = await tool.execute(
            prompt="Epic orchestral trailer music",
            duration_seconds=30,
        )
        assert result["success"] is True
        assert mock_music_gen_service.generate_called is True

    @pytest.mark.asyncio
    async def test_execute_default_values(self, mock_music_gen_service):
        """Test generating music with defaults."""
        tool = GenerateMusicTool(mock_music_gen_service)
        result = await tool.execute()
        assert result["success"] is True
        # Should use defaults (epic, cinematic, 30s)
        assert result["duration_seconds"] == 30.0


class TestAnalyzeMusicTool:
    """Tests for AnalyzeMusicTool."""

    def test_tool_properties(self, mock_music_analysis_service):
        """Test tool name, category, and tags."""
        tool = AnalyzeMusicTool(mock_music_analysis_service)
        assert tool.name == "music_analyze"
        assert tool.category == ToolCategory.MUSIC
        assert "analyze" in tool.tags
        assert "tempo" in tool.tags
        assert "beats" in tool.tags

    def test_input_schema(self, mock_music_analysis_service):
        """Test tool input schema."""
        tool = AnalyzeMusicTool(mock_music_analysis_service)
        schema = tool.input_schema
        assert "audio_path" in schema["properties"]
        assert "response_format" in schema["properties"]
        assert "audio_path" in schema["required"]

    @pytest.mark.asyncio
    async def test_execute_concise(self, mock_music_analysis_service):
        """Test analyzing music with concise response."""
        tool = AnalyzeMusicTool(mock_music_analysis_service)
        result = await tool.execute(
            audio_path="/tmp/test.mp3",
            response_format="concise",
        )
        assert result["success"] is True
        assert "tempo_bpm" in result
        assert "segments" in result
        assert "sample_downbeats" in result
        assert "all_downbeats" not in result  # Concise doesn't include all
        assert mock_music_analysis_service.analyze_called is True

    @pytest.mark.asyncio
    async def test_execute_detailed(self, mock_music_analysis_service):
        """Test analyzing music with detailed response."""
        tool = AnalyzeMusicTool(mock_music_analysis_service)
        result = await tool.execute(
            audio_path="/tmp/test.mp3",
            response_format="detailed",
        )
        assert result["success"] is True
        assert "all_downbeats" in result
        assert "cut_points" in result
        assert "time_signature" in result
        assert "key" in result


class TestGetCutPointsTool:
    """Tests for GetCutPointsTool."""

    def test_tool_properties(self, mock_music_analysis_service):
        """Test tool name, category, and tags."""
        tool = GetCutPointsTool(mock_music_analysis_service)
        assert tool.name == "music_get_cut_points"
        assert tool.category == ToolCategory.MUSIC
        assert "cut" in tool.tags
        assert "edit" in tool.tags

    def test_input_schema(self, mock_music_analysis_service):
        """Test tool input schema."""
        tool = GetCutPointsTool(mock_music_analysis_service)
        schema = tool.input_schema
        assert "audio_path" in schema["properties"]
        assert "start_time" in schema["properties"]
        assert "end_time" in schema["properties"]
        assert "max_points" in schema["properties"]

    @pytest.mark.asyncio
    async def test_execute(self, mock_music_analysis_service):
        """Test getting cut points."""
        tool = GetCutPointsTool(mock_music_analysis_service)
        result = await tool.execute(
            audio_path="/tmp/test.mp3",
            start_time=5.0,
            end_time=15.0,
            max_points=5,
        )
        assert result["success"] is True
        assert "cut_points" in result
        assert "range" in result
        assert result["range"]["start"] == 5.0
        assert result["range"]["end"] == 15.0


class TestSyncShotsToMusicTool:
    """Tests for SyncShotsToMusicTool."""

    def test_tool_properties(self, mock_music_analysis_service):
        """Test tool name, category, and tags."""
        tool = SyncShotsToMusicTool(mock_music_analysis_service)
        assert tool.name == "music_sync_shots"
        assert tool.category == ToolCategory.MUSIC
        assert "sync" in tool.tags
        assert "shots" in tool.tags

    def test_input_schema(self, mock_music_analysis_service):
        """Test tool input schema."""
        tool = SyncShotsToMusicTool(mock_music_analysis_service)
        schema = tool.input_schema
        assert "audio_path" in schema["properties"]
        assert "shot_durations" in schema["properties"]
        assert "shot_count" in schema["properties"]

    @pytest.mark.asyncio
    async def test_execute_with_shot_count(self, mock_music_analysis_service):
        """Test syncing with shot count."""
        tool = SyncShotsToMusicTool(mock_music_analysis_service)
        result = await tool.execute(
            audio_path="/tmp/test.mp3",
            shot_count=4,
        )
        assert result["success"] is True
        assert "synced_shots" in result
        assert result["total_shots"] == 4
        assert len(result["synced_shots"]) == 4

    @pytest.mark.asyncio
    async def test_execute_with_shot_durations(self, mock_music_analysis_service):
        """Test syncing with shot durations."""
        tool = SyncShotsToMusicTool(mock_music_analysis_service)
        result = await tool.execute(
            audio_path="/tmp/test.mp3",
            shot_durations=[5.0, 8.0, 10.0, 7.0],
        )
        assert result["success"] is True
        assert "synced_shots" in result
        assert len(result["synced_shots"]) == 4
        # Each shot should have segment and energy info
        for shot in result["synced_shots"]:
            assert "segment" in shot
            assert "energy" in shot

    @pytest.mark.asyncio
    async def test_execute_missing_params(self, mock_music_analysis_service):
        """Test error when missing required params."""
        tool = SyncShotsToMusicTool(mock_music_analysis_service)
        result = await tool.execute(audio_path="/tmp/test.mp3")
        assert result["success"] is False
        assert "error" in result
        assert "hint" in result


class TestListMusicMoodsTool:
    """Tests for ListMusicMoodsTool."""

    def test_tool_properties(self):
        """Test tool name, category, and tags."""
        tool = ListMusicMoodsTool()
        assert tool.name == "music_list_options"
        assert tool.category == ToolCategory.MUSIC
        assert "list" in tool.tags
        assert "options" in tool.tags

    def test_input_schema(self):
        """Test tool input schema (no inputs required)."""
        tool = ListMusicMoodsTool()
        schema = tool.input_schema
        assert schema["type"] == "object"
        assert schema["required"] == []

    @pytest.mark.asyncio
    async def test_execute(self):
        """Test listing music options."""
        tool = ListMusicMoodsTool()
        result = await tool.execute()

        # Check moods
        assert "moods" in result
        assert len(result["moods"]) == 10  # All MusicMood values
        mood_values = [m["value"] for m in result["moods"]]
        assert "epic" in mood_values
        assert "tense" in mood_values

        # Check genres
        assert "genres" in result
        assert len(result["genres"]) == 9  # All MusicGenre values
        genre_values = [g["value"] for g in result["genres"]]
        assert "cinematic" in genre_values
        assert "orchestral" in genre_values

        # Check structures
        assert "structures" in result
        structure_values = [s["value"] for s in result["structures"]]
        assert "build_to_climax" in structure_values
        assert "constant_energy" in structure_values

        # Check recommendation
        assert "recommendation" in result


class TestGenerateMusicToolAceStep:
    """Tests for GenerateMusicTool with ACE-Step backend."""

    def test_ace_step_tags(self, mock_music_gen_service):
        """Test that ace_step backend name appears in tags."""
        tool = GenerateMusicTool(mock_music_gen_service, backend_name="ace_step")
        assert "ace_step" in tool.tags
        assert "elevenlabs" not in tool.tags

    def test_ace_step_description(self, mock_music_gen_service):
        """Test that ace_step description includes ACE-Step specific info."""
        tool = GenerateMusicTool(mock_music_gen_service, backend_name="ace_step")
        desc = tool.description
        assert "ace_step" in desc
        assert "bpm" in desc
        assert "key_scale" in desc
        assert "inference_steps" in desc
        assert "seed" in desc
        assert "10 seconds" in desc

    def test_ace_step_schema_has_extra_params(self, mock_music_gen_service):
        """Test that ace_step schema includes extra parameters."""
        tool = GenerateMusicTool(mock_music_gen_service, backend_name="ace_step")
        schema = tool.input_schema
        assert "bpm" in schema["properties"]
        assert "key_scale" in schema["properties"]
        assert "inference_steps" in schema["properties"]
        assert "seed" in schema["properties"]

    def test_elevenlabs_schema_no_extra_params(self, mock_music_gen_service):
        """Test that elevenlabs schema does NOT include ACE-Step params."""
        tool = GenerateMusicTool(mock_music_gen_service, backend_name="elevenlabs")
        schema = tool.input_schema
        assert "bpm" not in schema["properties"]
        assert "key_scale" not in schema["properties"]
        assert "inference_steps" not in schema["properties"]
        assert "seed" not in schema["properties"]

    @pytest.mark.asyncio
    async def test_execute_passes_ace_step_params(self, mock_music_gen_service):
        """Test that ACE-Step params are passed to MusicGenerationRequest."""
        tool = GenerateMusicTool(mock_music_gen_service, backend_name="ace_step")
        result = await tool.execute(
            prompt="Epic music",
            duration_seconds=30,
            bpm=120,
            key_scale="C major",
            inference_steps=16,
            seed=42,
        )
        assert result["success"] is True
        req = mock_music_gen_service.last_request
        assert req.bpm == 120
        assert req.key_scale == "C major"
        assert req.inference_steps == 16
        assert req.seed == 42


class TestCheckMusicServiceTool:
    """Tests for CheckMusicServiceTool."""

    def test_tool_properties(self, mock_music_gen_service):
        """Test tool name, category, and tags."""
        tool = CheckMusicServiceTool(mock_music_gen_service, backend_name="ace_step")
        assert tool.name == "music_check_available"
        assert tool.category == ToolCategory.MUSIC
        assert "check" in tool.tags
        assert "health" in tool.tags
        assert "ace_step" in tool.tags

    def test_input_schema(self, mock_music_gen_service):
        """Test tool input schema (no inputs required)."""
        tool = CheckMusicServiceTool(mock_music_gen_service)
        schema = tool.input_schema
        assert schema["type"] == "object"
        assert schema["required"] == []

    @pytest.mark.asyncio
    async def test_execute_available(self, mock_music_gen_service):
        """Test health check returns available."""
        tool = CheckMusicServiceTool(mock_music_gen_service, backend_name="mock")
        result = await tool.execute()
        assert result["available"] is True
        assert result["backend"] == "mock"
        assert "available" in result["message"]

    @pytest.mark.asyncio
    async def test_execute_description_mentions_backend(self, mock_music_gen_service):
        """Test description mentions the backend name."""
        tool = CheckMusicServiceTool(mock_music_gen_service, backend_name="ace_step")
        assert "ace_step" in tool.description
