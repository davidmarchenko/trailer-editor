"""LLM client implementations for the Video Editor Agent."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Literal, Optional
import json
import uuid

import anthropic
import structlog

logger = structlog.get_logger(__name__)


@dataclass
class LLMResponse:
    """Response from an LLM generation call."""

    stop_reason: str  # "end_turn", "tool_use", "max_tokens"
    content: list[dict[str, Any]]  # Content blocks
    usage: dict[str, int] = field(default_factory=dict)
    # Provider-specific raw content for preserving state (e.g., Gemini thought signatures)
    _raw_content: Any = None

    def get_text(self) -> str:
        """Extract text content from response."""
        texts = []
        for block in self.content:
            if block.get("type") == "text":
                texts.append(block.get("text", ""))
        return "\n".join(texts)

    def get_tool_uses(self) -> list[dict]:
        """Extract tool use blocks from response."""
        return [b for b in self.content if b.get("type") == "tool_use"]


class BaseLLMClient(ABC):
    """Abstract base class for LLM clients."""

    tool_format: Literal["anthropic", "openai"] = "anthropic"

    @abstractmethod
    def generate(
        self,
        *,
        system_prompt: str,
        messages: list[dict],
        tools: list[dict],
        model: str,
        max_tokens: int = 8192,
    ) -> LLMResponse:
        """Generate a response from the LLM.

        Args:
            system_prompt: System instructions for the model
            messages: Conversation history
            tools: Tool definitions in provider format
            model: Model identifier
            max_tokens: Maximum tokens to generate

        Returns:
            LLMResponse with content and metadata
        """
        pass


class AnthropicLLMClient(BaseLLMClient):
    """Anthropic Claude client implementation with fallback support."""

    tool_format = "anthropic"

    def __init__(self, api_keys: list[str]):
        """Initialize with one or more API keys.

        Args:
            api_keys: List of API keys (primary first, then backups)
        """
        if not api_keys:
            raise ValueError("At least one API key is required")

        self.api_keys = api_keys
        self.current_key_index = 0
        self._init_client()

    def _init_client(self):
        """Initialize the Anthropic client with the current key."""
        self.client = anthropic.Anthropic(api_key=self.api_keys[self.current_key_index])
        logger.info(
            "anthropic_client.initialized",
            key_index=self.current_key_index + 1,
            total_keys=len(self.api_keys),
        )

    def _try_fallback(self) -> bool:
        """Try to switch to the next API key.

        Returns:
            True if fallback succeeded, False if no more keys available
        """
        if self.current_key_index + 1 < len(self.api_keys):
            self.current_key_index += 1
            logger.warning(
                "anthropic_client.fallback",
                new_key_index=self.current_key_index + 1,
                total_keys=len(self.api_keys),
            )
            self._init_client()
            return True
        return False

    def generate(
        self,
        *,
        system_prompt: str,
        messages: list[dict],
        tools: list[dict],
        model: str,
        max_tokens: int = 8192,
    ) -> LLMResponse:
        """Generate using Anthropic API with automatic fallback."""
        last_error = None

        # Try each key until one works
        attempts = len(self.api_keys) - self.current_key_index
        for attempt in range(attempts):
            try:
                response = self.client.messages.create(
                    model=model,
                    max_tokens=max_tokens,
                    system=system_prompt,
                    messages=messages,
                    tools=tools if tools else anthropic.NOT_GIVEN,
                )

                # Convert response to canonical format
                content = []
                for block in response.content:
                    if block.type == "text":
                        content.append({"type": "text", "text": block.text})
                    elif block.type == "tool_use":
                        content.append({
                            "type": "tool_use",
                            "id": block.id,
                            "name": block.name,
                            "input": block.input,
                        })

                return LLMResponse(
                    stop_reason=response.stop_reason,
                    content=content,
                    usage={
                        "input_tokens": response.usage.input_tokens,
                        "output_tokens": response.usage.output_tokens,
                    },
                )

            except anthropic.RateLimitError as e:
                logger.warning("anthropic_client.rate_limit", error=str(e))
                last_error = e
                if not self._try_fallback():
                    raise

            except anthropic.AuthenticationError as e:
                logger.error("anthropic_client.auth_error", error=str(e))
                last_error = e
                if not self._try_fallback():
                    raise

            except anthropic.APIError as e:
                logger.error("anthropic_client.api_error", error=str(e))
                raise

        # Should not reach here, but just in case
        raise last_error


class GeminiLLMClient(BaseLLMClient):
    """Google Gemini 3 client implementation using the Chat API.

    Uses Gemini's Chat API which automatically handles thought signatures
    for multi-turn function calling. Translates between Anthropic-style
    message format and Gemini format.
    """

    tool_format = "anthropic"  # We accept Anthropic format and translate internally

    # Model mapping: short names -> full model IDs
    MODEL_MAP = {
        "gemini-3-pro": "gemini-3-pro-preview",
        "gemini-3-flash": "gemini-3-flash-preview",
        "gemini-2.5-pro": "gemini-2.5-pro-preview-05-06",
        "gemini-2.5-flash": "gemini-2.5-flash-preview-05-20",
        # Allow full model IDs too
        "gemini-3-pro-preview": "gemini-3-pro-preview",
        "gemini-3-flash-preview": "gemini-3-flash-preview",
    }

    def __init__(self, api_keys: list[str], thinking_budget: Optional[int] = None):
        """Initialize with one or more API keys.

        Args:
            api_keys: List of API keys (primary first, then backups)
            thinking_budget: Optional token budget for extended thinking (0-24576)
        """
        if not api_keys:
            raise ValueError("At least one API key is required")

        self.api_keys = api_keys
        self.current_key_index = 0
        self.thinking_budget = thinking_budget
        self._client = None
        self._chat = None  # Chat session for automatic thought signature handling
        self._chat_config_hash = None  # Track config to know when to recreate chat
        self._init_client()

    def _init_client(self):
        """Initialize the Gemini client with the current key."""
        try:
            from google import genai
            self._client = genai.Client(api_key=self.api_keys[self.current_key_index])
            self._chat = None  # Reset chat on client change
            logger.info(
                "gemini_client.initialized",
                key_index=self.current_key_index + 1,
                total_keys=len(self.api_keys),
            )
        except ImportError:
            raise ImportError(
                "google-genai package not installed. "
                "Install with: pip install google-genai"
            )

    def _try_fallback(self) -> bool:
        """Try to switch to the next API key."""
        if self.current_key_index + 1 < len(self.api_keys):
            self.current_key_index += 1
            logger.warning(
                "gemini_client.fallback",
                new_key_index=self.current_key_index + 1,
                total_keys=len(self.api_keys),
            )
            self._init_client()
            return True
        return False

    def _convert_tools_to_gemini(self, tools: list[dict]) -> list[dict]:
        """Convert Anthropic-style tool definitions to Gemini function declarations.

        Anthropic format:
        {
            "name": "tool_name",
            "description": "...",
            "input_schema": {
                "type": "object",
                "properties": {...},
                "required": [...]
            }
        }

        Gemini format (function declaration):
        {
            "name": "tool_name",
            "description": "...",
            "parameters": {
                "type": "object",
                "properties": {...},
                "required": [...]
            }
        }

        Note: Gemini only allows enums on STRING type properties. For integer
        enums, we convert them to string type with stringified enum values.
        """
        import copy

        def fix_enums_for_gemini(schema: dict) -> dict:
            """Recursively fix enums for Gemini compatibility.

            Gemini only allows enum on STRING type. If we have an integer
            with enum, convert it to string type with string enum values.
            """
            if not isinstance(schema, dict):
                return schema

            result = {}
            for key, value in schema.items():
                if isinstance(value, dict):
                    # Check if this is a property with integer enum
                    if value.get("type") == "integer" and "enum" in value:
                        # Convert to string type with string enum values
                        new_value = dict(value)
                        new_value["type"] = "string"
                        new_value["enum"] = [str(v) for v in value["enum"]]
                        # Add a note in description that it was originally an integer
                        desc = new_value.get("description", "")
                        if desc:
                            new_value["description"] = f"{desc} (numeric value as string)"
                        result[key] = fix_enums_for_gemini(new_value)
                    else:
                        result[key] = fix_enums_for_gemini(value)
                elif isinstance(value, list):
                    result[key] = [
                        fix_enums_for_gemini(item) if isinstance(item, dict) else item
                        for item in value
                    ]
                else:
                    result[key] = value
            return result

        gemini_tools = []
        for tool in tools:
            gemini_tool = {
                "name": tool["name"],
                "description": tool.get("description", ""),
            }
            if "input_schema" in tool:
                # Deep copy and fix enums
                schema = copy.deepcopy(tool["input_schema"])
                gemini_tool["parameters"] = fix_enums_for_gemini(schema)
            gemini_tools.append(gemini_tool)
        return gemini_tools


    def _convert_response_to_llm_response(self, response) -> LLMResponse:
        """Convert Gemini response to our canonical LLMResponse format.

        Stores raw Gemini content to preserve thought signatures for multi-turn.
        """
        content = []
        stop_reason = "end_turn"
        raw_content = None

        # Check if we have candidates
        if not response.candidates:
            return LLMResponse(
                stop_reason="error",
                content=[{"type": "text", "text": "No response generated"}],
                usage={}
            )

        candidate = response.candidates[0]

        # Store raw content for thought signature preservation
        if hasattr(candidate, 'content') and candidate.content:
            raw_content = candidate.content

        # Determine stop reason
        finish_reason = getattr(candidate, 'finish_reason', None)
        if finish_reason:
            # Map Gemini finish reasons to our format
            reason_str = str(finish_reason).lower()
            if 'stop' in reason_str:
                stop_reason = "end_turn"
            elif 'tool' in reason_str or 'function' in reason_str:
                stop_reason = "tool_use"
            elif 'length' in reason_str or 'max' in reason_str:
                stop_reason = "max_tokens"
            else:
                stop_reason = "end_turn"

        # Extract content from parts
        if raw_content:
            for part in raw_content.parts:
                # Text content
                if hasattr(part, 'text') and part.text:
                    content.append({
                        "type": "text",
                        "text": part.text
                    })

                # Function call (tool use)
                if hasattr(part, 'function_call') and part.function_call:
                    fc = part.function_call
                    # Convert args to dict if needed
                    args = fc.args
                    if hasattr(args, 'items'):
                        args = dict(args)
                    elif isinstance(args, str):
                        try:
                            args = json.loads(args)
                        except json.JSONDecodeError:
                            args = {}

                    content.append({
                        "type": "tool_use",
                        "id": f"toolu_{uuid.uuid4().hex[:24]}",
                        "name": fc.name,
                        "input": args
                    })
                    stop_reason = "tool_use"

        # Extract usage if available
        usage = {}
        if hasattr(response, 'usage_metadata') and response.usage_metadata:
            um = response.usage_metadata
            if hasattr(um, 'prompt_token_count'):
                usage["input_tokens"] = um.prompt_token_count
            if hasattr(um, 'candidates_token_count'):
                usage["output_tokens"] = um.candidates_token_count

        return LLMResponse(
            stop_reason=stop_reason,
            content=content,
            usage=usage,
            _raw_content=raw_content,
        )

    def generate(
        self,
        *,
        system_prompt: str,
        messages: list[dict],
        tools: list[dict],
        model: str,
        max_tokens: int = 8192,
    ) -> LLMResponse:
        """Generate using Gemini API.

        Uses generate_content with full history. Preserves raw Gemini content
        in responses so thought signatures are automatically maintained when
        the content is passed back.
        """
        from google import genai
        from google.genai import types

        # Map model name
        model_id = self.MODEL_MAP.get(model, model)
        if not model_id.startswith("gemini"):
            model_id = "gemini-3-pro-preview"
            logger.warning(
                "gemini_client.model_override",
                requested=model,
                using=model_id
            )

        last_error = None
        # Retry at least 3 times for server errors, plus once per remaining API key
        max_attempts = max(3, len(self.api_keys) - self.current_key_index)

        for attempt in range(max_attempts):
            try:
                # Build tools list
                gemini_tools = None
                if tools:
                    gemini_functions = self._convert_tools_to_gemini(tools)
                    gemini_tools = [types.Tool(function_declarations=gemini_functions)]

                # Build config
                config = types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    max_output_tokens=max_tokens,
                    tools=gemini_tools,
                )

                # Convert messages to Gemini contents
                contents = self._build_contents(messages)

                # Make the request
                response = self._client.models.generate_content(
                    model=model_id,
                    contents=contents,
                    config=config,
                )

                return self._convert_response_to_llm_response(response)

            except Exception as e:
                error_str = str(e).lower()
                logger.debug("gemini_client.error", error=str(e), attempt=attempt + 1)
                last_error = e

                # Check for rate limit or auth errors - try fallback key
                if 'rate' in error_str or 'quota' in error_str:
                    if not self._try_fallback():
                        raise
                elif 'auth' in error_str or 'api key' in error_str or 'invalid' in error_str:
                    if not self._try_fallback():
                        raise
                # Server errors (500, 503) - retry with backoff
                elif '500' in error_str or '503' in error_str or 'internal' in error_str or 'unavailable' in error_str:
                    if attempt < max_attempts - 1:
                        import time
                        wait_time = (2 ** attempt) + 1  # 2s, 5s, 9s
                        logger.info("gemini_client.retrying", wait_seconds=wait_time, attempt=attempt + 1)
                        time.sleep(wait_time)
                        continue
                    else:
                        raise
                else:
                    raise

        raise last_error

    def _build_contents(self, messages: list[dict]) -> list:
        """Build Gemini contents from messages.

        If a message has _gemini_content attached (from a previous response),
        use it directly to preserve thought signatures.
        """
        from google.genai import types

        contents = []

        for msg in messages:
            role = msg["role"]
            content = msg["content"]
            gemini_role = "model" if role == "assistant" else "user"

            # Check if we have raw Gemini content stored (preserves thought signatures)
            if "_gemini_content" in msg:
                contents.append(msg["_gemini_content"])
                continue

            # Otherwise, convert from our format
            if isinstance(content, str):
                contents.append(types.Content(
                    role=gemini_role,
                    parts=[types.Part.from_text(text=content)]
                ))
            elif isinstance(content, list):
                parts = []
                for block in content:
                    if isinstance(block, str):
                        parts.append(types.Part.from_text(text=block))
                    elif block.get("type") == "text":
                        text = block.get("text", "").strip()
                        if text:
                            parts.append(types.Part.from_text(text=text))
                    elif block.get("type") == "tool_use":
                        parts.append(types.Part.from_function_call(
                            name=block["name"],
                            args=block["input"]
                        ))
                    elif block.get("type") == "tool_result":
                        parts.append(types.Part.from_function_response(
                            name=block.get("name", "unknown"),
                            response={"result": block["content"]}
                        ))

                if parts:
                    contents.append(types.Content(role=gemini_role, parts=parts))

        return contents


def create_llm_client(
    api_key: str | list[str],
    provider: str = "anthropic",
    **kwargs,
) -> BaseLLMClient:
    """Factory function to create an LLM client.

    Args:
        api_key: API key or list of keys (primary first, then backups)
        provider: Provider name ("anthropic", "gemini")
        **kwargs: Additional provider-specific options
            - thinking_budget (int): For Gemini 2.5+, token budget for thinking (0-24576)

    Returns:
        Configured LLM client instance
    """
    # Normalize to list
    if isinstance(api_key, str):
        api_keys = [api_key]
    else:
        api_keys = [k for k in api_key if k]  # Filter out empty strings

    if not api_keys:
        raise ValueError("At least one API key is required")

    if provider == "anthropic":
        return AnthropicLLMClient(api_keys)
    elif provider == "gemini":
        thinking_budget = kwargs.get("thinking_budget")
        return GeminiLLMClient(api_keys, thinking_budget=thinking_budget)
    else:
        raise ValueError(f"Unsupported provider: {provider}. Supported: anthropic, gemini")
