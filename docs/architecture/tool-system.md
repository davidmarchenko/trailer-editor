# Tool System Architecture

This document describes how the tool system works internally.

## Overview

The tool system enables the LLM to execute operations by:
1. Describing available tools via JSON schemas
2. Receiving tool calls from the LLM
3. Executing tools and returning results
4. Allowing the LLM to reason about results

## BaseTool

All tools inherit from `BaseTool`:

```python
from abc import ABC, abstractmethod
from enum import Enum

class ToolCategory(Enum):
    MUSIC = "music"
    SFX = "sfx"
    VIDEO = "video"
    FOOTAGE = "footage"
    PLACEHOLDER = "placeholder"
    MULTIMODAL = "multimodal"
    META = "meta"

class BaseTool(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        """Tool name used in API calls."""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Tool description for LLM."""
        pass

    @property
    @abstractmethod
    def input_schema(self) -> dict:
        """JSON Schema for tool inputs."""
        pass

    @property
    def category(self) -> ToolCategory:
        """Tool category for organization."""
        return ToolCategory.META

    @property
    def tags(self) -> list[str]:
        """Tags for tool search."""
        return []

    @abstractmethod
    async def execute(self, **kwargs) -> dict:
        """Execute the tool and return results."""
        pass

    def get_definition(self) -> dict:
        """Get tool definition for LLM API."""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }
```

## Tool Registry

The `ToolRegistry` manages all tools:

```python
class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        """Register a tool."""
        self._tools[tool.name] = tool

    def get(self, name: str) -> BaseTool | None:
        """Get a tool by name."""
        return self._tools.get(name)

    async def execute(self, name: str, params: dict) -> dict:
        """Execute a tool by name."""
        tool = self.get(name)
        if not tool:
            return {"success": False, "error": f"Unknown tool: {name}"}
        try:
            return await tool.execute(**params)
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_all_definitions(self) -> list[dict]:
        """Get all tool definitions for LLM."""
        return [t.get_definition() for t in self._tools.values()]

    def search(self, query: str, category: str = None) -> list[dict]:
        """Search tools by keyword."""
        results = []
        query_lower = query.lower()
        for tool in self._tools.values():
            if category and tool.category.value != category:
                continue
            # Search in name, description, and tags
            searchable = f"{tool.name} {tool.description} {' '.join(tool.tags)}"
            if query_lower in searchable.lower():
                results.append({
                    "name": tool.name,
                    "description": tool.description,
                    "category": tool.category.value,
                    "tags": tool.tags,
                })
        return results
```

## Input Schema

Tools define their inputs using JSON Schema:

```python
@property
def input_schema(self) -> dict:
    return {
        "type": "object",
        "properties": {
            "audio_path": {
                "type": "string",
                "description": "Path to the audio file"
            },
            "start_time": {
                "type": "number",
                "description": "Start time in seconds",
                "minimum": 0
            },
            "end_time": {
                "type": "number",
                "description": "End time in seconds"
            }
        },
        "required": ["audio_path", "start_time", "end_time"]
    }
```

The schema is sent to the LLM, which uses it to:
- Understand what parameters are needed
- Validate its own tool calls
- Generate correct parameter types

## Tool Execution

### From LLM to Tool

```
LLM Response
    │
    │  content: [
    │    {type: "tool_use", name: "music_analyze", input: {...}}
    │  ]
    │
    ▼
Agent parses tool_use blocks
    │
    ▼
ToolRegistry.execute("music_analyze", {...})
    │
    ▼
AnalyzeMusicTool.execute(**params)
    │
    ▼
MusicAnalysisService.analyze(audio_path)
    │
    ▼
Return {success: true, tempo: 120, beats: [...], ...}
```

### Result Back to LLM

```python
# Tool result sent back to LLM as a message
{
    "role": "user",
    "content": [
        {
            "type": "tool_result",
            "tool_use_id": "toolu_abc123",
            "content": json.dumps(result)
        }
    ]
}
```

The LLM sees the result and decides what to do next.

## Implementing a Tool

### Step 1: Define the Tool Class

```python
class MyNewTool(BaseTool):
    def __init__(self, my_service: MyService):
        self._service = my_service

    @property
    def name(self) -> str:
        return "my_tool_name"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["my", "tool", "keywords"]

    @property
    def description(self) -> str:
        return """One-line description.

        Detailed explanation of what the tool does.
        When to use it, what it returns.
        """

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "param1": {
                    "type": "string",
                    "description": "What this param does"
                },
                "param2": {
                    "type": "number",
                    "default": 10,
                    "description": "Optional param with default"
                }
            },
            "required": ["param1"]
        }

    async def execute(self, param1: str, param2: int = 10) -> dict:
        try:
            result = await self._service.do_something(param1, param2)
            return {
                "success": True,
                "output": result,
            }
        except MyServiceError as e:
            return {
                "success": False,
                "error": str(e),
                "hint": "Try checking the input format"
            }
```

### Step 2: Register the Tool

In `video_editor/tools/__init__.py`:

```python
def create_tools(services: Services) -> ToolRegistry:
    registry = ToolRegistry()

    # ... existing tools ...

    # Register new tool
    registry.register(MyNewTool(services.my_service))

    return registry
```

### Step 3: Create the Service (if needed)

In `video_editor/services/my_service.py`:

```python
class MyService:
    async def do_something(self, param1: str, param2: int) -> str:
        # Implementation
        pass
```

## Best Practices

### Naming

- Use category prefix: `music_`, `video_`, `footage_`, etc.
- Use verb_noun format: `music_analyze`, `video_trim`
- Be specific: `music_get_beat_times` not `get_beats`

### Descriptions

- First line: One-sentence summary
- Then: Detailed explanation
- Include: When to use, what it returns
- Mention: Related tools

### Input Schema

- Use descriptive parameter names
- Include `description` for every property
- Set `minimum`/`maximum` for numbers
- Use `enum` for limited options
- Mark only truly required params as `required`

### Return Values

Always return a dict with:
- `success: bool` - Did it work?
- Error case: `error: str`, optionally `hint: str`
- Success case: Tool-specific data

### Error Handling

```python
async def execute(self, **kwargs) -> dict:
    try:
        # Validate inputs
        if not kwargs.get("audio_path"):
            return {
                "success": False,
                "error": "audio_path is required",
                "hint": "Provide the path to an audio file"
            }

        # Execute
        result = await self._service.operation()

        return {"success": True, "data": result}

    except SpecificError as e:
        return {
            "success": False,
            "error": f"Operation failed: {e}",
            "hint": "Check that the file exists and is valid"
        }
    except Exception as e:
        # Catch-all for unexpected errors
        logger.exception("Unexpected error in tool")
        return {
            "success": False,
            "error": f"Unexpected error: {e}"
        }
```

## Tool Categories

| Category | Prefix | Purpose |
|----------|--------|---------|
| MUSIC | `music_` | Music generation, analysis, editing |
| SFX | `sfx_` | Sound effects |
| VIDEO | `video_` | Video assembly and manipulation |
| FOOTAGE | `footage_` | Content generation |
| PLACEHOLDER | `placeholder_` | Preview clip generation |
| MULTIMODAL | - | AI-powered review |
| META | - | Tool discovery, validation |

## Related

- [Architecture Overview](overview.md) - System design
- [Adding Tools](../development/adding-tools.md) - Step-by-step guide
- [Tool Index](../reference/tool-index.md) - All available tools
