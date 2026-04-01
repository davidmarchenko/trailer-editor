"""Tests for content agent tools."""

import pytest

from video_editor.tools.base import ToolCategory
from video_editor.tools.content_agent_tools import (
    CheckContentAgentTool,
    GenerateFootageBatchTool,
    GenerateFootageTool,
)


class TestGenerateFootageTool:
    """Tests for GenerateFootageTool."""

    def test_tool_properties(self, mock_content_manager):
        """Test tool name, category, and tags."""
        tool = GenerateFootageTool(mock_content_manager)
        assert tool.name == "footage_generate"
        assert tool.category == ToolCategory.FOOTAGE
        assert "generate" in tool.tags
        assert "scene" in tool.tags
        assert "content-agent" in tool.tags

    def test_tool_description(self, mock_content_manager):
        """Test tool description contains key info."""
        tool = GenerateFootageTool(mock_content_manager)
        desc = tool.description
        assert "Content Agent" in desc
        assert "footage" in desc.lower()

    def test_input_schema(self, mock_content_manager):
        """Test tool input schema."""
        tool = GenerateFootageTool(mock_content_manager)
        schema = tool.input_schema
        assert "scene_id" in schema["properties"]
        assert "description" in schema["properties"]
        assert "duration_seconds" in schema["properties"]
        assert "shot_types" in schema["properties"]
        assert "style" in schema["properties"]
        assert "scene_id" in schema["required"]
        assert "description" in schema["required"]

    @pytest.mark.asyncio
    async def test_execute_basic(self, mock_content_manager):
        """Test basic footage generation."""
        tool = GenerateFootageTool(mock_content_manager)
        result = await tool.execute(
            scene_id="scene_001",
            description="A hero walking through a forest",
        )
        assert result["success"] is True
        assert result["scene_id"] == "scene_001"
        assert "video_paths" in result
        assert len(result["video_paths"]) > 0
        assert mock_content_manager.generate_called is True

    @pytest.mark.asyncio
    async def test_execute_with_options(self, mock_content_manager):
        """Test footage generation with all options."""
        tool = GenerateFootageTool(mock_content_manager)
        result = await tool.execute(
            scene_id="scene_002",
            description="Epic battle scene",
            duration_seconds=10.0,
            shot_types=["wide", "close_up", "action"],
            key_moments=["sword clash", "hero victory"],
            style="cinematic dark fantasy",
        )
        assert result["success"] is True
        assert "duration_seconds" in result
        assert "message" in result


class TestGenerateFootageBatchTool:
    """Tests for GenerateFootageBatchTool."""

    def test_tool_properties(self, mock_content_manager):
        """Test tool name, category, and tags."""
        tool = GenerateFootageBatchTool(mock_content_manager)
        assert tool.name == "footage_generate_batch"
        assert tool.category == ToolCategory.FOOTAGE
        assert "batch" in tool.tags
        assert "parallel" in tool.tags

    def test_input_schema(self, mock_content_manager):
        """Test tool input schema."""
        tool = GenerateFootageBatchTool(mock_content_manager)
        schema = tool.input_schema
        assert "scenes" in schema["properties"]
        assert schema["properties"]["scenes"]["type"] == "array"
        assert "scenes" in schema["required"]

    @pytest.mark.asyncio
    async def test_execute_multiple_scenes(self, mock_content_manager):
        """Test batch footage generation."""
        tool = GenerateFootageBatchTool(mock_content_manager)
        result = await tool.execute(
            scenes=[
                {"scene_id": "scene_001", "description": "Opening shot"},
                {"scene_id": "scene_002", "description": "Action sequence"},
                {"scene_id": "scene_003", "description": "Closing shot"},
            ]
        )
        assert result["success"] is True
        assert result["total_scenes"] == 3
        assert result["successful"] == 3
        assert result["failed"] == 0
        assert len(result["results"]) == 3
        assert "total_duration" in result

    @pytest.mark.asyncio
    async def test_execute_single_scene(self, mock_content_manager):
        """Test batch with single scene."""
        tool = GenerateFootageBatchTool(mock_content_manager)
        result = await tool.execute(
            scenes=[
                {"scene_id": "scene_001", "description": "Solo scene"},
            ]
        )
        assert result["success"] is True
        assert result["total_scenes"] == 1


class TestCheckContentAgentTool:
    """Tests for CheckContentAgentTool."""

    def test_tool_properties(self, mock_content_manager):
        """Test tool name, category, and tags."""
        tool = CheckContentAgentTool(mock_content_manager)
        assert tool.name == "footage_check_available"
        assert tool.category == ToolCategory.FOOTAGE
        assert "check" in tool.tags
        assert "status" in tool.tags

    def test_input_schema(self, mock_content_manager):
        """Test tool input schema (no inputs required)."""
        tool = CheckContentAgentTool(mock_content_manager)
        schema = tool.input_schema
        assert schema["type"] == "object"
        assert schema["required"] == []

    @pytest.mark.asyncio
    async def test_execute_available(self, mock_content_manager):
        """Test checking when Content Agent is available."""
        tool = CheckContentAgentTool(mock_content_manager)
        result = await tool.execute()
        assert result["available"] is True
        assert result["active_instances"] == 1
        assert "message" in result
        assert "available" in result["message"].lower()

    @pytest.mark.asyncio
    async def test_execute_unavailable(self, mock_content_manager):
        """Test checking when Content Agent is unavailable."""
        mock_content_manager.is_available = False
        tool = CheckContentAgentTool(mock_content_manager)
        result = await tool.execute()
        assert result["available"] is False
        assert "hint" in result
        assert "pip install" in result["hint"]
