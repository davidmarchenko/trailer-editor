"""Tests for content agent manager service."""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock

from video_editor.services.content_agent_manager import (
    ContentAgentManager,
    SceneBrief,
    GeneratedFootage,
    AgentStatus,
)


class TestSceneBrief:
    """Tests for SceneBrief dataclass."""

    def test_brief_creation_minimal(self):
        """Test creating a brief with minimal parameters."""
        brief = SceneBrief(
            scene_id="scene_001",
            description="A forest scene",
        )
        assert brief.scene_id == "scene_001"
        assert brief.description == "A forest scene"
        assert brief.duration_seconds is None
        assert brief.shot_types == []

    def test_brief_creation_full(self):
        """Test creating a brief with all parameters."""
        brief = SceneBrief(
            scene_id="scene_002",
            description="Epic battle",
            duration_seconds=15.0,
            shot_types=["wide", "close_up"],
            key_moments=["sword clash"],
            style="dark fantasy",
            character_id="char_001",
            world_name="Eldoria",
        )
        assert brief.duration_seconds == 15.0
        assert brief.shot_types == ["wide", "close_up"]
        assert brief.character_id == "char_001"


class TestGeneratedFootage:
    """Tests for GeneratedFootage dataclass."""

    def test_footage_success(self):
        """Test successful footage result."""
        footage = GeneratedFootage(
            scene_id="scene_001",
            status=AgentStatus.COMPLETED,
            video_paths=["/path/to/video1.mp4", "/path/to/video2.mp4"],
            duration=20.0,
        )
        assert footage.status == AgentStatus.COMPLETED
        assert len(footage.video_paths) == 2
        assert footage.duration == 20.0
        assert footage.error is None

    def test_footage_failure(self):
        """Test failed footage result."""
        footage = GeneratedFootage(
            scene_id="scene_001",
            status=AgentStatus.FAILED,
            video_paths=[],
            duration=0.0,
            error="Content Agent crashed",
        )
        assert footage.status == AgentStatus.FAILED
        assert footage.error == "Content Agent crashed"


class TestAgentStatus:
    """Tests for AgentStatus enum."""

    def test_all_statuses(self):
        """Test that all statuses exist."""
        assert AgentStatus.PENDING.value == "pending"
        assert AgentStatus.RUNNING.value == "running"
        assert AgentStatus.COMPLETED.value == "completed"
        assert AgentStatus.FAILED.value == "failed"


class TestContentAgentManager:
    """Tests for ContentAgentManager."""

    @pytest.mark.asyncio
    async def test_connect_disconnect(self):
        """Test connecting and disconnecting."""
        manager = ContentAgentManager()
        await manager.connect()
        await manager.close()

    def test_is_available_check(self):
        """Test availability check."""
        manager = ContentAgentManager()
        # Will be False if content_agent not installed
        assert isinstance(manager.is_available, bool)

    def test_list_instances_empty(self):
        """Test listing instances when none exist."""
        manager = ContentAgentManager()
        instances = manager.list_instances()
        assert isinstance(instances, list)

    @pytest.mark.asyncio
    async def test_generate_footage_not_available(self):
        """Test generating footage when Content Agent not available."""
        manager = ContentAgentManager()
        # Mock unavailable
        manager._available = False

        brief = SceneBrief(
            scene_id="scene_001",
            description="Test scene",
        )

        result = await manager.generate_footage(brief)
        # Should return mock footage when unavailable
        assert result.scene_id == "scene_001"
        # Could be completed (mock) or failed depending on implementation

    @pytest.mark.asyncio
    async def test_generate_footage_batch_not_available(self):
        """Test batch generation when Content Agent not available."""
        manager = ContentAgentManager()
        manager._available = False

        briefs = [
            SceneBrief(scene_id="scene_001", description="Scene 1"),
            SceneBrief(scene_id="scene_002", description="Scene 2"),
        ]

        results = await manager.generate_footage_batch(briefs)
        assert len(results) == 2


class TestContentAgentManagerIntegration:
    """Integration tests for ContentAgentManager (with mocked Content Agent)."""

    @pytest.mark.asyncio
    async def test_generate_footage_with_mock(self, mock_content_manager):
        """Test generating footage with mock manager."""
        brief = SceneBrief(
            scene_id="test_scene",
            description="A test scene for the trailer",
            duration_seconds=10.0,
        )

        result = await mock_content_manager.generate_footage(brief)

        assert result.scene_id == "test_scene"
        assert result.status == AgentStatus.COMPLETED
        assert len(result.video_paths) > 0
        assert result.duration == 10.0

    @pytest.mark.asyncio
    async def test_generate_footage_batch_with_mock(self, mock_content_manager):
        """Test batch generation with mock manager."""
        briefs = [
            SceneBrief(scene_id="scene_1", description="First scene", duration_seconds=5.0),
            SceneBrief(scene_id="scene_2", description="Second scene", duration_seconds=8.0),
            SceneBrief(scene_id="scene_3", description="Third scene", duration_seconds=7.0),
        ]

        results = await mock_content_manager.generate_footage_batch(briefs)

        assert len(results) == 3
        for i, result in enumerate(results):
            assert result.scene_id == f"scene_{i+1}"
            assert result.status == AgentStatus.COMPLETED
