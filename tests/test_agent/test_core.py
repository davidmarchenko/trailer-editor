"""Tests for Video Editor Agent core."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from dataclasses import dataclass

from video_editor.agent.core import (
    VideoEditorAgent,
    TrailerBrief,
    TrailerResult,
)
from video_editor.agent.prompts import SYSTEM_PROMPT
from video_editor.config import Config


class TestTrailerBrief:
    """Tests for TrailerBrief dataclass."""

    def test_brief_creation_minimal(self):
        """Test creating a brief with minimal parameters."""
        brief = TrailerBrief(
            title="My Trailer",
            description="A thrilling adventure",
        )
        assert brief.title == "My Trailer"
        assert brief.description == "A thrilling adventure"
        assert brief.duration_seconds == 30  # Default
        assert brief.music_mood is None
        assert brief.music_genre is None
        assert brief.output_path == "./output/trailer.mp4"

    def test_brief_creation_full(self):
        """Test creating a brief with all parameters."""
        brief = TrailerBrief(
            title="Epic Adventure",
            description="A hero's journey",
            duration_seconds=45,
            music_mood="epic",
            music_genre="orchestral",
            music_path="/path/to/music.mp3",
            style="cinematic",
            aspect_ratio="21:9",
            scenes=[{"scene_id": "s1", "description": "Opening"}],
            output_path="/custom/output.mp4",
        )
        assert brief.duration_seconds == 45
        assert brief.music_mood == "epic"
        assert brief.music_path == "/path/to/music.mp3"
        assert brief.style == "cinematic"
        assert len(brief.scenes) == 1


class TestTrailerResult:
    """Tests for TrailerResult dataclass."""

    def test_result_success(self):
        """Test successful trailer result."""
        result = TrailerResult(
            success=True,
            output_path="/path/to/trailer.mp4",
            duration=30.5,
            music_path="/path/to/music.mp3",
            scene_count=4,
            messages=["Step 1 complete", "Step 2 complete"],
        )
        assert result.success is True
        assert result.output_path == "/path/to/trailer.mp4"
        assert result.duration == 30.5
        assert result.scene_count == 4
        assert len(result.messages) == 2
        assert result.error is None

    def test_result_failure(self):
        """Test failed trailer result."""
        result = TrailerResult(
            success=False,
            error="FFmpeg not found",
            messages=["Starting...", "Error occurred"],
        )
        assert result.success is False
        assert result.error == "FFmpeg not found"
        assert result.output_path is None

    def test_result_defaults(self):
        """Test result default values."""
        result = TrailerResult(success=True)
        assert result.output_path is None
        assert result.duration == 0.0
        assert result.error is None
        assert result.music_path is None
        assert result.scene_count == 0
        assert result.messages == []


class TestSystemPrompt:
    """Tests for system prompt."""

    def test_system_prompt_exists(self):
        """Test that system prompt is defined."""
        assert SYSTEM_PROMPT is not None
        assert len(SYSTEM_PROMPT) > 0

    def test_system_prompt_contains_key_concepts(self):
        """Test that system prompt contains key concepts."""
        prompt = SYSTEM_PROMPT.lower()
        assert "music" in prompt
        assert "trailer" in prompt
        assert "workflow" in prompt

    def test_system_prompt_mentions_tools(self):
        """Test that system prompt mentions tool categories."""
        assert "music_" in SYSTEM_PROMPT
        assert "video_" in SYSTEM_PROMPT
        assert "footage_" in SYSTEM_PROMPT

    def test_system_prompt_reasonable_length(self):
        """Test that system prompt is reasonably sized (not too verbose)."""
        lines = SYSTEM_PROMPT.strip().split("\n")
        # Should be under 100 lines (concise per best practices)
        assert len(lines) < 100


class TestVideoEditorAgent:
    """Tests for VideoEditorAgent."""

    @pytest.fixture
    def mock_config(self):
        """Create a mock config."""
        return Config(
            elevenlabs_api_key="test_key",
            music_output_dir="/tmp/music",
        )

    def test_agent_creation(self, mock_config):
        """Test creating an agent."""
        agent = VideoEditorAgent(config=mock_config)
        assert agent.config == mock_config
        assert agent.llm_client is None
        assert agent._tools is None  # Not connected yet

    def test_agent_with_llm_client(self, mock_config):
        """Test creating agent with LLM client."""
        mock_llm = MagicMock()
        agent = VideoEditorAgent(config=mock_config, llm_client=mock_llm)
        assert agent.llm_client == mock_llm

    def test_get_system_prompt(self, mock_config):
        """Test getting system prompt."""
        agent = VideoEditorAgent(config=mock_config)
        prompt = agent.get_system_prompt()
        assert prompt == SYSTEM_PROMPT

    def test_tools_not_available_before_connect(self, mock_config):
        """Test that tools are not available before connect."""
        agent = VideoEditorAgent(config=mock_config)
        with pytest.raises(RuntimeError) as excinfo:
            _ = agent.tools
        assert "not connected" in str(excinfo.value).lower()


class TestVideoEditorAgentConnected:
    """Tests for connected VideoEditorAgent."""

    @pytest.fixture
    async def connected_agent(
        self,
        mock_music_gen_service,
        mock_music_analysis_service,
        mock_assembly_service,
        mock_content_manager,
    ):
        """Create a connected agent with mock services."""
        config = Config(
            elevenlabs_api_key="test_key",
            music_output_dir="/tmp/music",
        )
        agent = VideoEditorAgent(config=config)

        # Inject mock services
        agent._music_gen = mock_music_gen_service
        agent._music_analysis = mock_music_analysis_service
        agent._assembly = mock_assembly_service
        agent._content_manager = mock_content_manager

        # Create tool registry
        agent._tools = agent._create_tool_registry()

        return agent

    @pytest.mark.asyncio
    async def test_tools_available_after_connect(self, connected_agent):
        """Test that tools are available after connect."""
        tools = connected_agent.tools
        assert len(tools) > 0

    @pytest.mark.asyncio
    async def test_tool_registry_has_all_tools(self, connected_agent):
        """Test that registry has all expected tools."""
        tools = connected_agent.tools
        tool_names = [t.name for t in tools]

        # Music tools
        assert "music_generate" in tool_names
        assert "music_analyze" in tool_names
        assert "music_get_cut_points" in tool_names
        assert "music_sync_shots" in tool_names
        assert "music_list_options" in tool_names

        # Video tools
        assert "video_assemble" in tool_names
        assert "video_get_duration" in tool_names
        assert "video_get_info" in tool_names
        assert "video_trim" in tool_names

        # Footage tools
        assert "footage_generate" in tool_names
        assert "footage_generate_batch" in tool_names
        assert "footage_check_available" in tool_names

        # Meta tools
        assert "search_tools" in tool_names

    @pytest.mark.asyncio
    async def test_tool_count(self, connected_agent):
        """Test total tool count."""
        tools = connected_agent.tools
        assert len(tools) == 13  # 5 music + 4 video + 3 footage + 1 meta


class TestVideoEditorAgentDeterministicPipeline:
    """Tests for deterministic (non-LLM) pipeline."""

    @pytest.fixture
    async def agent_with_mocks(
        self,
        mock_music_gen_service,
        mock_music_analysis_service,
        mock_assembly_service,
        mock_content_manager,
    ):
        """Create agent with all mock services for deterministic pipeline."""
        config = Config(
            elevenlabs_api_key="test_key",
            music_output_dir="/tmp/music",
        )
        agent = VideoEditorAgent(config=config)

        # Inject mock services
        agent._music_gen = mock_music_gen_service
        agent._music_analysis = mock_music_analysis_service
        agent._assembly = mock_assembly_service
        agent._content_manager = mock_content_manager
        agent._tools = agent._create_tool_registry()

        return agent

    @pytest.mark.asyncio
    async def test_create_trailer_deterministic_with_scenes(self, agent_with_mocks):
        """Test deterministic pipeline with provided scenes."""
        brief = TrailerBrief(
            title="Test Trailer",
            description="A test trailer",
            duration_seconds=30,
            music_mood="epic",
            music_genre="cinematic",
            scenes=[
                {"scene_id": "s1", "description": "Opening shot"},
                {"scene_id": "s2", "description": "Action scene"},
            ],
            output_path="/tmp/test_trailer.mp4",
        )

        result = await agent_with_mocks.create_trailer(brief)

        assert result.success is True
        assert result.output_path == "/tmp/test_trailer.mp4"
        assert len(result.messages) > 0

    @pytest.mark.asyncio
    async def test_create_trailer_with_existing_music(self, agent_with_mocks):
        """Test pipeline with existing music file."""
        brief = TrailerBrief(
            title="Test Trailer",
            description="A test trailer",
            music_path="/tmp/existing_music.mp3",  # Use existing music
            scenes=[{"scene_id": "s1", "description": "Scene 1"}],
            output_path="/tmp/test_trailer.mp4",
        )

        result = await agent_with_mocks.create_trailer(brief)

        assert result.success is True
        # Should not have called music generation
        assert agent_with_mocks._music_gen.generate_called is False

    @pytest.mark.asyncio
    async def test_shots_for_segment(self, agent_with_mocks):
        """Test _shots_for_segment helper."""
        assert "wide" in agent_with_mocks._shots_for_segment("intro")
        assert "dynamic" in agent_with_mocks._shots_for_segment("climax")
        # outro has wide and medium shots
        assert "wide" in agent_with_mocks._shots_for_segment("outro")
        assert "medium" in agent_with_mocks._shots_for_segment("outro")
        # decline segment has slow shots
        assert "slow" in agent_with_mocks._shots_for_segment("decline")
        # Unknown segment returns default
        assert agent_with_mocks._shots_for_segment("unknown") == ["medium"]


class TestVideoEditorAgentClose:
    """Tests for agent cleanup."""

    @pytest.mark.asyncio
    async def test_close_with_services(
        self,
        mock_music_gen_service,
        mock_music_analysis_service,
        mock_assembly_service,
        mock_content_manager,
    ):
        """Test closing agent properly cleans up services."""
        config = Config(
            elevenlabs_api_key="test_key",
            music_output_dir="/tmp/music",
        )
        agent = VideoEditorAgent(config=config)

        # Inject mock services
        agent._music_gen = mock_music_gen_service
        agent._music_analysis = mock_music_analysis_service
        agent._assembly = mock_assembly_service
        agent._content_manager = mock_content_manager

        # Close should not raise
        await agent.close()

    @pytest.mark.asyncio
    async def test_close_without_services(self):
        """Test closing agent when services not initialized."""
        config = Config(
            elevenlabs_api_key="test_key",
            music_output_dir="/tmp/music",
        )
        agent = VideoEditorAgent(config=config)

        # Close should not raise even without services
        await agent.close()
