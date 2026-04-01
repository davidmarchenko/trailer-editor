"""Base tool class and registry for tool use."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class ToolCategory(Enum):
    """Tool categories for namespacing and search."""

    MUSIC = "music"
    VIDEO = "video"
    FOOTAGE = "footage"
    META = "meta"


@dataclass
class ToolDefinition:
    """Tool definition schema with metadata for search."""

    name: str
    description: str
    input_schema: dict
    category: Optional[ToolCategory] = None
    tags: list[str] = field(default_factory=list)

    def to_anthropic_format(self) -> dict:
        """Convert to Anthropic API format."""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }

    def to_openai_tool(self) -> dict:
        """Convert to OpenAI/Groq tool format."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.input_schema,
            },
        }

    def to_search_result(self) -> dict:
        """Convert to search result format (concise)."""
        return {
            "name": self.name,
            "category": self.category.value if self.category else None,
            "tags": self.tags,
            "description": self.description[:100] + "..." if len(self.description) > 100 else self.description,
        }


class BaseTool(ABC):
    """Abstract base class for all tools.

    Best practices (per Anthropic's agent tool guidelines):
    - Clear, descriptive names with category prefixes
    - Semantic parameter names (user_id not user)
    - Actionable error messages with hints
    - Response format control for token efficiency
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Tool name used in API calls. Use category prefix (e.g., music_generate)."""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Tool description for the model. Be explicit about capabilities and limitations."""
        pass

    @property
    @abstractmethod
    def input_schema(self) -> dict:
        """JSON schema for tool input parameters."""
        pass

    @property
    def category(self) -> Optional[ToolCategory]:
        """Tool category for namespacing and search. Override in subclasses."""
        return None

    @property
    def tags(self) -> list[str]:
        """Tags for tool search. Override in subclasses."""
        return []

    @abstractmethod
    async def execute(self, **kwargs) -> dict:
        """Execute the tool with given parameters."""
        pass

    def get_definition(self) -> ToolDefinition:
        """Get the tool definition with metadata."""
        return ToolDefinition(
            name=self.name,
            description=self.description,
            input_schema=self.input_schema,
            category=self.category,
            tags=self.tags,
        )

    def to_anthropic_format(self) -> dict:
        """Convert to Anthropic API tool format."""
        return self.get_definition().to_anthropic_format()

    def to_openai_tool(self) -> dict:
        """Convert to OpenAI/Groq tool format."""
        return self.get_definition().to_openai_tool()

    def matches_search(self, query: str) -> bool:
        """Check if tool matches a search query."""
        query_lower = query.lower()
        return bool(
            query_lower in self.name.lower()
            or query_lower in self.description.lower()
            or any(query_lower in tag.lower() for tag in self.tags)
            or (self.category and query_lower in self.category.value.lower())
        )


class ToolRegistry:
    """Registry for managing available tools.

    Supports:
    - Tool registration and lookup
    - Search by query, category, or tags
    - Multiple API format exports (Anthropic, OpenAI)
    """

    def __init__(self):
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        """Register a tool."""
        self._tools[tool.name] = tool

    def get(self, name: str) -> BaseTool:
        """Get a tool by name."""
        if name not in self._tools:
            raise KeyError(f"Tool not found: {name}")
        return self._tools[name]

    def search(
        self,
        query: Optional[str] = None,
        category: Optional[ToolCategory] = None,
        tags: Optional[list[str]] = None,
    ) -> list[ToolDefinition]:
        """Search tools by query, category, or tags.

        Args:
            query: Text to search in name, description, and tags
            category: Filter by tool category
            tags: Filter by any matching tag

        Returns:
            List of matching ToolDefinitions
        """
        results = []

        for tool in self._tools.values():
            # Category filter
            if category and tool.category != category:
                continue

            # Tags filter (any match)
            if tags and not any(t in tool.tags for t in tags):
                continue

            # Query filter
            if query and not tool.matches_search(query):
                continue

            results.append(tool.get_definition())

        return results

    def get_by_category(self, category: ToolCategory) -> list[BaseTool]:
        """Get all tools in a category."""
        return [t for t in self._tools.values() if t.category == category]

    def list_categories(self) -> dict[str, int]:
        """List all categories with tool counts."""
        counts: dict[str, int] = {}
        for tool in self._tools.values():
            cat = tool.category.value if tool.category else "uncategorized"
            counts[cat] = counts.get(cat, 0) + 1
        return counts

    def get_all_definitions(self, format: str = "anthropic") -> list[dict]:
        """Get all tool definitions for the requested API format."""
        format = format.lower()
        if format == "anthropic":
            return [tool.to_anthropic_format() for tool in self._tools.values()]
        if format == "openai":
            return [tool.to_openai_tool() for tool in self._tools.values()]
        raise ValueError(f"Unsupported tool format: {format}")

    async def execute(self, name: str, input_data: dict) -> dict:
        """Execute a tool by name."""
        tool = self.get(name)
        return await tool.execute(**input_data)

    def __iter__(self):
        return iter(self._tools.values())

    def __len__(self):
        return len(self._tools)
