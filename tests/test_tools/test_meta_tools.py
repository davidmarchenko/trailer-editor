"""Tests for meta tools."""

import pytest

from video_editor.tools.base import BaseTool, ToolCategory, ToolRegistry
from video_editor.tools.meta_tools import SearchToolsTool


class MockTool(BaseTool):
    """A mock tool for testing search functionality."""

    def __init__(
        self,
        name: str,
        description: str = "A mock tool",
        category: ToolCategory = None,
        tags: list[str] = None,
    ):
        self._name = name
        self._description = description
        self._category = category
        self._tags = tags or []

    @property
    def name(self) -> str:
        return self._name

    @property
    def description(self) -> str:
        return self._description

    @property
    def input_schema(self) -> dict:
        return {"type": "object", "properties": {}}

    @property
    def category(self) -> ToolCategory:
        return self._category

    @property
    def tags(self) -> list[str]:
        return self._tags

    async def execute(self, **kwargs) -> dict:
        return {"success": True}


@pytest.fixture
def populated_registry():
    """Create a registry with various tools for testing."""
    registry = ToolRegistry()

    # Music tools
    registry.register(MockTool(
        name="music_generate",
        description="Generate instrumental music for trailers",
        category=ToolCategory.MUSIC,
        tags=["generate", "create", "elevenlabs"],
    ))
    registry.register(MockTool(
        name="music_analyze",
        description="Analyze music for tempo and beats",
        category=ToolCategory.MUSIC,
        tags=["analyze", "tempo", "beats"],
    ))
    registry.register(MockTool(
        name="music_sync_shots",
        description="Sync shot timings to music beats",
        category=ToolCategory.MUSIC,
        tags=["sync", "shots", "timing"],
    ))

    # Video tools
    registry.register(MockTool(
        name="video_assemble",
        description="Assemble clips into final video",
        category=ToolCategory.VIDEO,
        tags=["assemble", "combine", "ffmpeg"],
    ))
    registry.register(MockTool(
        name="video_trim",
        description="Trim video to specific time range",
        category=ToolCategory.VIDEO,
        tags=["trim", "cut", "extract"],
    ))

    # Footage tools
    registry.register(MockTool(
        name="footage_generate",
        description="Generate footage using Content Agent",
        category=ToolCategory.FOOTAGE,
        tags=["generate", "scene", "ai"],
    ))

    return registry


class TestSearchToolsTool:
    """Tests for SearchToolsTool."""

    def test_tool_properties(self, populated_registry):
        """Test tool name, category, and tags."""
        tool = SearchToolsTool(populated_registry)
        assert tool.name == "search_tools"
        assert tool.category == ToolCategory.META
        assert "search" in tool.tags
        assert "find" in tool.tags

    def test_tool_description(self, populated_registry):
        """Test tool description contains usage examples."""
        tool = SearchToolsTool(populated_registry)
        desc = tool.description
        assert "search" in desc.lower()
        assert "query" in desc.lower()
        assert "category" in desc.lower()

    def test_input_schema(self, populated_registry):
        """Test tool input schema."""
        tool = SearchToolsTool(populated_registry)
        schema = tool.input_schema
        assert "query" in schema["properties"]
        assert "category" in schema["properties"]
        assert "list_all" in schema["properties"]
        # None required
        assert schema["required"] == []

    @pytest.mark.asyncio
    async def test_search_by_query(self, populated_registry):
        """Test searching by query string."""
        tool = SearchToolsTool(populated_registry)
        result = await tool.execute(query="generate")

        assert result["success"] is True
        assert result["matches"] == 2  # music_generate and footage_generate
        names = [t["name"] for t in result["tools"]]
        assert "music_generate" in names
        assert "footage_generate" in names

    @pytest.mark.asyncio
    async def test_search_by_category(self, populated_registry):
        """Test searching by category."""
        tool = SearchToolsTool(populated_registry)
        result = await tool.execute(category="music")

        assert result["success"] is True
        assert result["matches"] == 3  # All music tools
        for t in result["tools"]:
            assert t["category"] == "music"

    @pytest.mark.asyncio
    async def test_search_by_category_and_query(self, populated_registry):
        """Test searching with both category and query."""
        tool = SearchToolsTool(populated_registry)
        result = await tool.execute(query="generate", category="music")

        assert result["success"] is True
        assert result["matches"] == 1  # Only music_generate
        assert result["tools"][0]["name"] == "music_generate"

    @pytest.mark.asyncio
    async def test_list_all(self, populated_registry):
        """Test listing all tools."""
        tool = SearchToolsTool(populated_registry)
        result = await tool.execute(list_all=True)

        assert result["success"] is True
        assert result["total_tools"] == 6
        assert "categories" in result
        assert result["categories"]["music"] == 3
        assert result["categories"]["video"] == 2
        assert result["categories"]["footage"] == 1

    @pytest.mark.asyncio
    async def test_search_no_results(self, populated_registry):
        """Test search with no matching results."""
        tool = SearchToolsTool(populated_registry)
        result = await tool.execute(query="nonexistent_tool")

        assert result["success"] is True
        assert result["matches"] == 0
        assert result["tools"] == []
        assert "hint" in result

    @pytest.mark.asyncio
    async def test_search_invalid_category(self, populated_registry):
        """Test search with invalid category."""
        tool = SearchToolsTool(populated_registry)
        result = await tool.execute(category="invalid_category")

        assert result["success"] is False
        assert "error" in result
        assert "Invalid category" in result["error"]
        assert "hint" in result

    @pytest.mark.asyncio
    async def test_search_case_insensitive(self, populated_registry):
        """Test that search is case insensitive."""
        tool = SearchToolsTool(populated_registry)

        # Search with uppercase
        result = await tool.execute(query="GENERATE")
        assert result["matches"] == 2

        # Search with mixed case
        result = await tool.execute(query="Generate")
        assert result["matches"] == 2

    @pytest.mark.asyncio
    async def test_result_format(self, populated_registry):
        """Test that results have expected format."""
        tool = SearchToolsTool(populated_registry)
        result = await tool.execute(query="trim")

        assert result["success"] is True
        assert result["matches"] == 1
        tool_result = result["tools"][0]
        assert "name" in tool_result
        assert "category" in tool_result
        assert "tags" in tool_result
        assert "description" in tool_result

    @pytest.mark.asyncio
    async def test_description_truncation(self, populated_registry):
        """Test that long descriptions are truncated in results."""
        # Add a tool with a very long description
        populated_registry.register(MockTool(
            name="verbose_tool",
            description="A" * 200,  # 200 character description
            category=ToolCategory.META,
        ))

        tool = SearchToolsTool(populated_registry)
        result = await tool.execute(query="verbose")

        assert result["matches"] == 1
        desc = result["tools"][0]["description"]
        # Should be truncated to ~100 chars + "..."
        assert len(desc) <= 103

    @pytest.mark.asyncio
    async def test_empty_registry(self):
        """Test search on empty registry."""
        empty_registry = ToolRegistry()
        tool = SearchToolsTool(empty_registry)

        result = await tool.execute(query="anything")
        assert result["success"] is True
        assert result["matches"] == 0

        result = await tool.execute(list_all=True)
        assert result["total_tools"] == 0
