# Adding New Tools

This guide walks through creating a new tool for the Trailer Editor Agent.

## Prerequisites

- Understanding of [Tool System Architecture](../architecture/tool-system.md)
- Python async/await knowledge
- Familiarity with JSON Schema

## Step-by-Step Guide

### Step 1: Plan Your Tool

Before writing code, answer:

1. **What does this tool do?**
   - Single, focused operation
   - Clear inputs and outputs

2. **Which category does it belong to?**
   - `MUSIC`, `SFX`, `VIDEO`, `FOOTAGE`, `PLACEHOLDER`, `MULTIMODAL`, `META`

3. **What service does it need?**
   - Existing service or new service required?

4. **What are the parameters?**
   - Required vs optional
   - Types and constraints

### Step 2: Create the Tool Class

Create or edit a file in `video_editor/tools/`:

```python
# video_editor/tools/music_tools.py

from video_editor.tools.base import BaseTool, ToolCategory

class MyNewMusicTool(BaseTool):
    """Brief description of what this tool does."""

    def __init__(self, music_service: MusicService):
        self._service = music_service

    @property
    def name(self) -> str:
        return "music_my_operation"  # category_verb_noun format

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["keyword1", "keyword2", "searchable", "terms"]

    @property
    def description(self) -> str:
        return """Short one-line description.

Detailed explanation of what this tool does and when to use it.
Include information about:
- What inputs are expected
- What the tool returns
- When to use this vs similar tools
- Any important notes or limitations

Example use case: Describe a scenario where this tool is useful."""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Path to the input audio file"
                },
                "threshold": {
                    "type": "number",
                    "minimum": 0.0,
                    "maximum": 1.0,
                    "default": 0.5,
                    "description": "Detection threshold (0-1). Higher = stricter."
                },
                "mode": {
                    "type": "string",
                    "enum": ["fast", "accurate"],
                    "default": "accurate",
                    "description": "Processing mode"
                }
            },
            "required": ["audio_path"]
        }

    async def execute(
        self,
        audio_path: str,
        threshold: float = 0.5,
        mode: str = "accurate"
    ) -> dict:
        """Execute the tool."""
        try:
            # Validate inputs
            if not audio_path:
                return {
                    "success": False,
                    "error": "audio_path is required",
                    "hint": "Provide the path to an audio file"
                }

            # Call the service
            result = await self._service.my_operation(
                audio_path=audio_path,
                threshold=threshold,
                mode=mode
            )

            # Return success response
            return {
                "success": True,
                "data": result.data,
                "count": result.count,
                # Include any relevant output fields
            }

        except FileNotFoundError:
            return {
                "success": False,
                "error": f"Audio file not found: {audio_path}",
                "hint": "Check that the file path is correct"
            }
        except MusicServiceError as e:
            return {
                "success": False,
                "error": f"Processing failed: {e}",
                "hint": "Try a different threshold or mode"
            }
        except Exception as e:
            logger.exception("Unexpected error in music_my_operation")
            return {
                "success": False,
                "error": f"Unexpected error: {e}"
            }
```

### Step 3: Create or Update the Service

If your tool needs new functionality, add it to a service:

```python
# video_editor/services/music_service.py

class MusicService:
    async def my_operation(
        self,
        audio_path: str,
        threshold: float,
        mode: str
    ) -> MyOperationResult:
        """
        Perform the operation.

        Args:
            audio_path: Path to audio file
            threshold: Detection threshold
            mode: Processing mode

        Returns:
            MyOperationResult with data and count

        Raises:
            MusicServiceError: If processing fails
        """
        # Implementation here
        pass
```

### Step 4: Register the Tool

Add the tool to the registry in `video_editor/tools/__init__.py`:

```python
def create_music_tools(
    music_service: MusicService,
    # ... other services
) -> list[BaseTool]:
    return [
        # ... existing tools
        MyNewMusicTool(music_service),
    ]
```

### Step 5: Test the Tool

#### Unit Test

```python
# tests/tools/test_music_tools.py

import pytest
from video_editor.tools.music_tools import MyNewMusicTool

@pytest.fixture
def mock_service():
    service = Mock()
    service.my_operation = AsyncMock(return_value=MockResult())
    return service

@pytest.fixture
def tool(mock_service):
    return MyNewMusicTool(mock_service)

@pytest.mark.asyncio
async def test_execute_success(tool, mock_service):
    result = await tool.execute(
        audio_path="test.wav",
        threshold=0.5
    )
    assert result["success"] is True
    assert "data" in result

@pytest.mark.asyncio
async def test_execute_missing_path(tool):
    result = await tool.execute(audio_path="")
    assert result["success"] is False
    assert "error" in result
```

#### Integration Test

```python
@pytest.mark.asyncio
async def test_tool_in_agent():
    agent = VideoEditorAgent(config=test_config)
    await agent.connect()

    result = await agent.tools.execute(
        "music_my_operation",
        {"audio_path": "test_files/sample.wav"}
    )
    assert result["success"] is True
```

### Step 6: Document the Tool

Add documentation in the appropriate file under `docs/tools/`:

```markdown
## music_my_operation

Brief description of what it does.

### Use Cases

- When to use this tool
- Example scenarios

### Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| audio_path | string | Yes | - | Path to audio |
| threshold | number | No | 0.5 | Detection threshold |
| mode | string | No | "accurate" | Processing mode |

### Output

\```json
{
  "success": true,
  "data": [...],
  "count": 10
}
\```

### Example

\```json
{
  "tool": "music_my_operation",
  "audio_path": "output/music/track.wav",
  "threshold": 0.7
}
\```
```

## Best Practices

### Naming

```python
# Good: Clear, follows convention
name = "music_detect_builds"
name = "music_duck_at"
name = "video_get_duration"

# Bad: Unclear or inconsistent
name = "detectBuilds"
name = "duck_music"
name = "getDuration"
```

### Descriptions

```python
# Good: Detailed with context
description = """Detect build-up sections in music where energy is increasing.

A build-up is a section where instruments, volume, or tempo gradually increase,
creating anticipation before a climax or drop. Use this to find ideal places
for accelerating cuts.

Returns start time, end time, and peak time for each detected build.

Related tools:
- music_detect_impacts: Find the impact moments at the end of builds
- music_get_cuts: Get cut points that account for build sections"""

# Bad: Too brief
description = "Finds builds in music"
```

### Input Schema

```python
# Good: Complete with constraints
"threshold": {
    "type": "number",
    "minimum": 0.0,
    "maximum": 1.0,
    "default": 0.5,
    "description": "Detection sensitivity. Lower values detect more builds."
}

# Bad: Missing information
"threshold": {
    "type": "number"
}
```

### Error Handling

```python
# Good: Specific errors with hints
return {
    "success": False,
    "error": "Audio file not found: /path/to/file.wav",
    "hint": "Check that the file exists and the path is correct"
}

# Bad: Generic error
return {
    "success": False,
    "error": "Error"
}
```

### Return Values

```python
# Good: Consistent structure, useful data
return {
    "success": True,
    "builds": [
        {"start": 10.0, "end": 20.0, "peak": 20.0, "intensity": 0.85}
    ],
    "total_builds": 1,
    "analysis_time": 0.5
}

# Bad: Inconsistent or missing fields
return {
    "result": [10.0, 20.0]
}
```

## Common Patterns

### Optional Output Path

```python
async def execute(self, audio_path: str, output_path: str = None) -> dict:
    if output_path is None:
        # Generate default path
        output_path = self._get_default_output_path(audio_path)

    # ... process and save to output_path

    return {
        "success": True,
        "output_path": output_path  # Always return the actual path used
    }
```

### Service Injection

```python
class MyTool(BaseTool):
    def __init__(self, service_a: ServiceA, service_b: ServiceB):
        self._service_a = service_a
        self._service_b = service_b
```

### Async Operations

```python
async def execute(self, **kwargs) -> dict:
    # Run independent operations in parallel
    result_a, result_b = await asyncio.gather(
        self._service.operation_a(),
        self._service.operation_b()
    )
```

## Checklist

Before submitting a new tool:

- [ ] Tool has clear, focused purpose
- [ ] Name follows `category_verb_noun` convention
- [ ] Description is detailed with use cases
- [ ] Input schema has all constraints and defaults
- [ ] Error handling returns helpful hints
- [ ] Service logic is separated from tool logic
- [ ] Unit tests pass
- [ ] Documentation added
- [ ] Tool registered in `__init__.py`

## Related

- [Tool System Architecture](../architecture/tool-system.md)
- [Adding Services](adding-services.md)
- [Tool Index](../reference/tool-index.md)
