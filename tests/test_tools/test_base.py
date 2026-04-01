"""Tests for base tool classes."""

import pytest

from video_editor.tools.base import (
    BaseTool,
    ToolCategory,
    ToolDefinition,
    ToolRegistry,
)


class TestToolCategory:
    """Tests for ToolCategory enum."""

    def test_all_categories(self):
        """Test that all categories exist."""
        assert ToolCategory.MUSIC.value == "music"
        assert ToolCategory.VIDEO.value == "video"
        assert ToolCategory.FOOTAGE.value == "footage"
        assert ToolCategory.META.value == "meta"


class TestToolDefinition:
    """Tests for ToolDefinition dataclass."""

    def test_definition_creation(self):
        """Test creating a tool definition."""
        definition = ToolDefinition(
            name="test_tool",
            description="A test tool",
            input_schema={"type": "object", "properties": {}},
            category=ToolCategory.MUSIC,
            tags=["test", "example"],
        )
        assert definition.name == "test_tool"
        assert definition.description == "A test tool"
        assert definition.category == ToolCategory.MUSIC
        assert definition.tags == ["test", "example"]

    def test_to_anthropic_format(self):
        """Test conversion to Anthropic API format."""
        definition = ToolDefinition(
            name="my_tool",
            description="Does something useful",
            input_schema={
                "type": "object",
                "properties": {"param1": {"type": "string"}},
                "required": ["param1"],
            },
        )
        anthropic = definition.to_anthropic_format()
        assert anthropic["name"] == "my_tool"
        assert anthropic["description"] == "Does something useful"
        assert anthropic["input_schema"]["type"] == "object"

    def test_to_openai_tool(self):
        """Test conversion to OpenAI/Groq tool format."""
        definition = ToolDefinition(
            name="my_tool",
            description="Does something useful",
            input_schema={
                "type": "object",
                "properties": {"param1": {"type": "string"}},
            },
        )
        openai = definition.to_openai_tool()
        assert openai["type"] == "function"
        assert openai["function"]["name"] == "my_tool"
        assert openai["function"]["description"] == "Does something useful"

    def test_to_search_result(self):
        """Test conversion to search result format."""
        definition = ToolDefinition(
            name="music_generate",
            description="A very long description that goes on and on and describes many features of this wonderful tool that generates music for trailers",
            input_schema={"type": "object"},
            category=ToolCategory.MUSIC,
            tags=["generate", "music"],
        )
        result = definition.to_search_result()
        assert result["name"] == "music_generate"
        assert result["category"] == "music"
        assert result["tags"] == ["generate", "music"]
        # Description should be truncated
        assert len(result["description"]) <= 103  # 100 + "..."


class MockTool(BaseTool):
    """A mock tool for testing."""

    def __init__(self, name: str = "mock_tool", category: ToolCategory = None):
        self._name = name
        self._category = category

    @property
    def name(self) -> str:
        return self._name

    @property
    def description(self) -> str:
        return "A mock tool for testing purposes"

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "input_value": {"type": "string", "description": "Test input"},
            },
            "required": ["input_value"],
        }

    @property
    def category(self) -> ToolCategory:
        return self._category

    @property
    def tags(self) -> list[str]:
        return ["mock", "test"]

    async def execute(self, input_value: str = "", **kwargs) -> dict:
        return {"success": True, "result": f"Processed: {input_value}"}


class TestBaseTool:
    """Tests for BaseTool abstract class."""

    def test_get_definition(self):
        """Test getting tool definition."""
        tool = MockTool(category=ToolCategory.MUSIC)
        definition = tool.get_definition()
        assert definition.name == "mock_tool"
        assert definition.category == ToolCategory.MUSIC
        assert definition.tags == ["mock", "test"]

    def test_to_anthropic_format(self):
        """Test tool conversion to Anthropic format."""
        tool = MockTool()
        anthropic = tool.to_anthropic_format()
        assert anthropic["name"] == "mock_tool"
        assert "input_schema" in anthropic

    def test_to_openai_tool(self):
        """Test tool conversion to OpenAI format."""
        tool = MockTool()
        openai = tool.to_openai_tool()
        assert openai["type"] == "function"
        assert openai["function"]["name"] == "mock_tool"

    def test_matches_search_by_name(self):
        """Test search matching by name."""
        tool = MockTool(name="music_generate")
        assert tool.matches_search("music") is True
        assert tool.matches_search("generate") is True
        assert tool.matches_search("video") is False

    def test_matches_search_by_description(self):
        """Test search matching by description."""
        tool = MockTool()
        assert tool.matches_search("testing") is True
        assert tool.matches_search("purposes") is True

    def test_matches_search_by_tags(self):
        """Test search matching by tags."""
        tool = MockTool()
        assert tool.matches_search("mock") is True
        assert tool.matches_search("test") is True
        assert tool.matches_search("unknown") is False

    def test_matches_search_by_category(self):
        """Test search matching by category."""
        tool = MockTool(category=ToolCategory.VIDEO)
        assert tool.matches_search("video") is True
        assert tool.matches_search("music") is False

    def test_matches_search_case_insensitive(self):
        """Test search is case insensitive."""
        tool = MockTool(name="Music_Generate", category=ToolCategory.MUSIC)
        assert tool.matches_search("MUSIC") is True
        assert tool.matches_search("music") is True
        assert tool.matches_search("Music") is True

    @pytest.mark.asyncio
    async def test_execute(self):
        """Test tool execution."""
        tool = MockTool()
        result = await tool.execute(input_value="test")
        assert result["success"] is True
        assert result["result"] == "Processed: test"


class TestToolRegistry:
    """Tests for ToolRegistry class."""

    def test_register_and_get(self):
        """Test registering and retrieving a tool."""
        registry = ToolRegistry()
        tool = MockTool(name="my_tool")
        registry.register(tool)

        retrieved = registry.get("my_tool")
        assert retrieved is tool

    def test_get_nonexistent_tool(self):
        """Test getting a tool that doesn't exist."""
        registry = ToolRegistry()
        with pytest.raises(KeyError) as excinfo:
            registry.get("nonexistent")
        assert "Tool not found: nonexistent" in str(excinfo.value)

    def test_search_by_query(self):
        """Test searching tools by query."""
        registry = ToolRegistry()
        registry.register(MockTool(name="music_generate", category=ToolCategory.MUSIC))
        registry.register(MockTool(name="video_trim", category=ToolCategory.VIDEO))

        results = registry.search(query="music")
        assert len(results) == 1
        assert results[0].name == "music_generate"

    def test_search_by_category(self):
        """Test searching tools by category."""
        registry = ToolRegistry()
        registry.register(MockTool(name="music_generate", category=ToolCategory.MUSIC))
        registry.register(MockTool(name="music_analyze", category=ToolCategory.MUSIC))
        registry.register(MockTool(name="video_trim", category=ToolCategory.VIDEO))

        results = registry.search(category=ToolCategory.MUSIC)
        assert len(results) == 2
        names = [r.name for r in results]
        assert "music_generate" in names
        assert "music_analyze" in names

    def test_search_combined_filters(self):
        """Test searching with multiple filters."""
        registry = ToolRegistry()
        registry.register(MockTool(name="music_generate", category=ToolCategory.MUSIC))
        registry.register(MockTool(name="music_analyze", category=ToolCategory.MUSIC))
        registry.register(MockTool(name="video_trim", category=ToolCategory.VIDEO))

        # Category + query
        results = registry.search(query="generate", category=ToolCategory.MUSIC)
        assert len(results) == 1
        assert results[0].name == "music_generate"

    def test_search_no_results(self):
        """Test search with no matching results."""
        registry = ToolRegistry()
        registry.register(MockTool(name="music_generate", category=ToolCategory.MUSIC))

        results = registry.search(query="nonexistent")
        assert len(results) == 0

    def test_get_by_category(self):
        """Test getting all tools in a category."""
        registry = ToolRegistry()
        music1 = MockTool(name="music_generate", category=ToolCategory.MUSIC)
        music2 = MockTool(name="music_analyze", category=ToolCategory.MUSIC)
        video1 = MockTool(name="video_trim", category=ToolCategory.VIDEO)

        registry.register(music1)
        registry.register(music2)
        registry.register(video1)

        music_tools = registry.get_by_category(ToolCategory.MUSIC)
        assert len(music_tools) == 2
        assert music1 in music_tools
        assert music2 in music_tools

    def test_list_categories(self):
        """Test listing all categories with counts."""
        registry = ToolRegistry()
        registry.register(MockTool(name="music_generate", category=ToolCategory.MUSIC))
        registry.register(MockTool(name="music_analyze", category=ToolCategory.MUSIC))
        registry.register(MockTool(name="video_trim", category=ToolCategory.VIDEO))
        registry.register(MockTool(name="no_category", category=None))

        categories = registry.list_categories()
        assert categories["music"] == 2
        assert categories["video"] == 1
        assert categories["uncategorized"] == 1

    def test_get_all_definitions_anthropic(self):
        """Test getting all definitions in Anthropic format."""
        registry = ToolRegistry()
        registry.register(MockTool(name="tool1"))
        registry.register(MockTool(name="tool2"))

        definitions = registry.get_all_definitions(format="anthropic")
        assert len(definitions) == 2
        assert all("input_schema" in d for d in definitions)

    def test_get_all_definitions_openai(self):
        """Test getting all definitions in OpenAI format."""
        registry = ToolRegistry()
        registry.register(MockTool(name="tool1"))
        registry.register(MockTool(name="tool2"))

        definitions = registry.get_all_definitions(format="openai")
        assert len(definitions) == 2
        assert all(d["type"] == "function" for d in definitions)

    def test_get_all_definitions_invalid_format(self):
        """Test getting definitions with invalid format."""
        registry = ToolRegistry()
        registry.register(MockTool(name="tool1"))

        with pytest.raises(ValueError) as excinfo:
            registry.get_all_definitions(format="invalid")
        assert "Unsupported tool format" in str(excinfo.value)

    @pytest.mark.asyncio
    async def test_execute(self):
        """Test executing a tool through the registry."""
        registry = ToolRegistry()
        registry.register(MockTool(name="my_tool"))

        result = await registry.execute("my_tool", {"input_value": "hello"})
        assert result["success"] is True
        assert result["result"] == "Processed: hello"

    def test_iteration(self):
        """Test iterating over registry."""
        registry = ToolRegistry()
        tool1 = MockTool(name="tool1")
        tool2 = MockTool(name="tool2")
        registry.register(tool1)
        registry.register(tool2)

        tools = list(registry)
        assert len(tools) == 2
        assert tool1 in tools
        assert tool2 in tools

    def test_length(self):
        """Test registry length."""
        registry = ToolRegistry()
        assert len(registry) == 0

        registry.register(MockTool(name="tool1"))
        assert len(registry) == 1

        registry.register(MockTool(name="tool2"))
        assert len(registry) == 2
