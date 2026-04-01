"""Video Editor Agent - the main orchestrator."""

from .core import VideoEditorAgent
from .prompts import SYSTEM_PROMPT

__all__ = ["VideoEditorAgent", "SYSTEM_PROMPT"]
