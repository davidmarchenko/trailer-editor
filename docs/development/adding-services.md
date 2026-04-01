# Adding New Services

This guide covers creating new services for the Trailer Editor Agent.

## What Are Services?

Services encapsulate business logic and external integrations. Tools are thin wrappers that call services.

```
Tool (LLM interface) → Service (implementation) → External API/Library
```

## When to Create a Service

Create a new service when:
- Adding integration with an external API
- Adding complex business logic
- Functionality will be shared across multiple tools
- Operations need configuration or state

## Service Structure

### Basic Service

```python
# video_editor/services/my_service.py

import structlog
from dataclasses import dataclass
from typing import Optional

logger = structlog.get_logger(__name__)

# Custom exceptions
class MyServiceError(Exception):
    """Base exception for MyService."""
    pass

class MyServiceConfigError(MyServiceError):
    """Configuration error."""
    pass

class MyServiceOperationError(MyServiceError):
    """Operation failed."""
    pass

# Result dataclasses
@dataclass
class OperationResult:
    """Result of an operation."""
    data: list
    count: int
    duration: float

# Service class
class MyService:
    """Service for doing X.

    This service handles:
    - Thing 1
    - Thing 2

    Requires:
    - Dependency A
    - Dependency B
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        config_option: int = 10,
    ):
        """Initialize the service.

        Args:
            api_key: API key for external service (optional)
            config_option: Configuration value
        """
        self._api_key = api_key
        self._config_option = config_option
        self._client = None

    async def connect(self) -> None:
        """Initialize connections/clients."""
        if self._api_key:
            self._client = await self._create_client()
        logger.info("my_service.connected")

    async def close(self) -> None:
        """Clean up resources."""
        if self._client:
            await self._client.close()
        logger.info("my_service.closed")

    async def _create_client(self):
        """Create API client."""
        # Implementation
        pass

    async def operation_a(
        self,
        input_path: str,
        threshold: float = 0.5,
    ) -> OperationResult:
        """Perform operation A.

        Args:
            input_path: Path to input file
            threshold: Detection threshold

        Returns:
            OperationResult with processed data

        Raises:
            MyServiceOperationError: If operation fails
            FileNotFoundError: If input file not found
        """
        logger.info("my_service.operation_a.start", input_path=input_path)

        try:
            # Validate input
            if not Path(input_path).exists():
                raise FileNotFoundError(f"File not found: {input_path}")

            # Do the work
            start_time = time.time()
            result = await self._process(input_path, threshold)
            duration = time.time() - start_time

            logger.info(
                "my_service.operation_a.complete",
                input_path=input_path,
                count=len(result),
                duration=duration,
            )

            return OperationResult(
                data=result,
                count=len(result),
                duration=duration,
            )

        except FileNotFoundError:
            raise
        except Exception as e:
            logger.error("my_service.operation_a.failed", error=str(e))
            raise MyServiceOperationError(f"Operation failed: {e}") from e

    async def _process(self, input_path: str, threshold: float) -> list:
        """Internal processing method."""
        # Implementation
        pass
```

### Service with External API

```python
class ExternalAPIService:
    """Service that wraps an external API."""

    def __init__(self, api_key: str, base_url: str = "https://api.my-service.example.com"):
        self._api_key = api_key
        self._base_url = base_url
        self._client: Optional[httpx.AsyncClient] = None

    async def connect(self) -> None:
        """Create HTTP client."""
        self._client = httpx.AsyncClient(
            base_url=self._base_url,
            headers={"Authorization": f"Bearer {self._api_key}"},
            timeout=30.0,
        )

    async def close(self) -> None:
        """Close HTTP client."""
        if self._client:
            await self._client.aclose()

    async def api_operation(self, data: dict) -> dict:
        """Call external API."""
        if not self._client:
            raise MyServiceConfigError("Service not connected")

        response = await self._client.post("/endpoint", json=data)
        response.raise_for_status()
        return response.json()
```

### Service with Mock Implementation

```python
class MyService:
    """Service with mock mode for testing."""

    def __init__(self, api_key: Optional[str] = None, mock: bool = False):
        self._api_key = api_key
        self._mock = mock

    async def operation(self, input_path: str) -> OperationResult:
        if self._mock:
            return self._mock_operation(input_path)
        return await self._real_operation(input_path)

    def _mock_operation(self, input_path: str) -> OperationResult:
        """Return mock data for testing."""
        return OperationResult(
            data=["mock", "data"],
            count=2,
            duration=0.1,
        )

    async def _real_operation(self, input_path: str) -> OperationResult:
        """Real implementation."""
        # Implementation
        pass
```

## Registering Services

### Add to Services Container

```python
# video_editor/services/__init__.py

@dataclass
class Services:
    """Container for all services."""
    music_generation: MusicGenerationService
    music_analysis: MusicAnalysisService
    my_service: MyService  # Add new service

    @classmethod
    async def create(cls, config: Config) -> "Services":
        """Create and connect all services."""
        my_service = MyService(
            api_key=config.my_api_key,
            config_option=config.my_option,
        )
        await my_service.connect()

        return cls(
            music_generation=...,
            music_analysis=...,
            my_service=my_service,
        )

    async def close(self) -> None:
        """Close all services."""
        await self.my_service.close()
        # ... close others
```

### Use in Agent

```python
# video_editor/agent/core.py

class VideoEditorAgent:
    async def connect(self):
        self._services = await Services.create(self.config)
        self._tools = create_tools(self._services)
```

## Best Practices

### Logging

```python
import structlog
logger = structlog.get_logger(__name__)

# Log at appropriate levels
logger.debug("my_service.detail", data=data)  # Verbose details
logger.info("my_service.operation.start")      # Normal operations
logger.warning("my_service.retry", attempt=2)  # Recoverable issues
logger.error("my_service.failed", error=str(e)) # Errors
```

### Error Handling

```python
# Define specific exceptions
class MyServiceError(Exception):
    """Base exception."""

class MyServiceConfigError(MyServiceError):
    """Configuration/setup errors."""

class MyServiceOperationError(MyServiceError):
    """Runtime operation errors."""

class MyServiceTimeoutError(MyServiceError):
    """Timeout errors."""

# Raise appropriate exceptions
def validate_config(self):
    if not self._api_key:
        raise MyServiceConfigError("API key required")

async def operation(self):
    try:
        result = await asyncio.wait_for(self._do_work(), timeout=30)
    except asyncio.TimeoutError:
        raise MyServiceTimeoutError("Operation timed out after 30s")
```

### Resource Management

```python
class MyService:
    async def connect(self) -> None:
        """Acquire resources."""
        self._client = await create_client()
        self._temp_dir = Path(tempfile.mkdtemp())

    async def close(self) -> None:
        """Release resources."""
        if self._client:
            await self._client.close()
        if self._temp_dir and self._temp_dir.exists():
            shutil.rmtree(self._temp_dir)
```

### Configuration

```python
# Use dataclass for config
@dataclass
class MyServiceConfig:
    api_key: str
    timeout: float = 30.0
    max_retries: int = 3
    output_dir: Path = Path("./output")

class MyService:
    def __init__(self, config: MyServiceConfig):
        self._config = config
```

### Testing

```python
# tests/services/test_my_service.py

import pytest
from video_editor.services.my_service import MyService

@pytest.fixture
def service():
    return MyService(api_key="test", mock=True)

@pytest.mark.asyncio
async def test_operation(service):
    result = await service.operation("test.wav")
    assert result.count > 0

@pytest.mark.asyncio
async def test_operation_file_not_found(service):
    with pytest.raises(FileNotFoundError):
        await service.operation("nonexistent.wav")
```

## Patterns

### Retry Logic

```python
async def operation_with_retry(
    self,
    input_path: str,
    max_retries: int = 3,
) -> OperationResult:
    """Operation with automatic retry."""
    last_error = None

    for attempt in range(max_retries):
        try:
            return await self._operation(input_path)
        except MyServiceOperationError as e:
            last_error = e
            if attempt < max_retries - 1:
                wait_time = (2 ** attempt) + 1
                logger.warning(
                    "my_service.retry",
                    attempt=attempt + 1,
                    wait=wait_time,
                )
                await asyncio.sleep(wait_time)

    raise last_error
```

### Caching

```python
class CachingService:
    def __init__(self):
        self._cache: dict[str, OperationResult] = {}

    async def operation(self, input_path: str) -> OperationResult:
        cache_key = self._get_cache_key(input_path)

        if cache_key in self._cache:
            logger.debug("my_service.cache_hit", key=cache_key)
            return self._cache[cache_key]

        result = await self._operation(input_path)
        self._cache[cache_key] = result
        return result

    def _get_cache_key(self, input_path: str) -> str:
        # Hash based on file content or path + mtime
        stat = Path(input_path).stat()
        return f"{input_path}:{stat.st_mtime}"
```

### Background Processing

```python
class BackgroundService:
    def __init__(self):
        self._tasks: set[asyncio.Task] = set()

    async def start_background_operation(self, input_path: str) -> str:
        """Start operation in background, return task ID."""
        task_id = str(uuid.uuid4())
        task = asyncio.create_task(self._operation(input_path))
        task.add_done_callback(lambda t: self._tasks.discard(t))
        self._tasks.add(task)
        return task_id

    async def close(self):
        """Cancel all background tasks."""
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
```

## Checklist

Before submitting a new service:

- [ ] Service has clear, single responsibility
- [ ] Configuration via constructor parameters
- [ ] `connect()` and `close()` methods for lifecycle
- [ ] Custom exceptions for error handling
- [ ] Structured logging throughout
- [ ] Result dataclasses for return values
- [ ] Mock mode for testing (if applicable)
- [ ] Unit tests with good coverage
- [ ] Registered in Services container
- [ ] Documentation added

## Related

- [Architecture Overview](../architecture/overview.md)
- [Adding Tools](adding-tools.md)
- [Tool System](../architecture/tool-system.md)
