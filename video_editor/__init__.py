"""Video Editor Agent - Orchestrates trailer creation using Content Agents."""

__version__ = "0.1.0"

from .agent import VideoEditorAgent, SYSTEM_PROMPT
from .agent.core import TrailerBrief, TrailerResult

__all__ = [
    "VideoEditorAgent",
    "SYSTEM_PROMPT",
    "TrailerBrief",
    "TrailerResult",
]
