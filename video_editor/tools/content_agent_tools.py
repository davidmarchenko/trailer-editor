"""Tools for spawning and managing Content Agents.

These tools handle footage generation by coordinating Content Agents:
- Single scene generation
- Batch generation with parallelization
- Agent availability checks

All tools follow best practices:
- Namespaced with 'footage_' prefix
- Category and tags for tool search
- Actionable error messages with hints
"""

from typing import Optional

import structlog

from video_editor.tools.base import BaseTool, ToolCategory
from video_editor.services.content_agent_manager import (
    ContentAgentManager,
    SceneBrief,
    AgentStatus,
)

logger = structlog.get_logger(__name__)


class GenerateFootageTool(BaseTool):
    """Generate footage for a scene using Content Agent."""

    def __init__(self, manager: ContentAgentManager):
        self._manager = manager

    @property
    def name(self) -> str:
        return "footage_generate"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.FOOTAGE

    @property
    def tags(self) -> list[str]:
        return ["generate", "create", "scene", "shots", "video", "content-agent", "ai"]

    @property
    def description(self) -> str:
        return """Generate video footage for a scene using Content Agent.

Spawns a Content Agent to create video clips based on a scene description.
The Content Agent handles: context lookup, shot planning, keyframes, and video generation.

Use this for complex scenes needing multiple shots. Use footage_generate_batch for multiple independent scenes."""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "scene_id": {
                    "type": "string",
                    "description": "Unique identifier for this scene",
                },
                "description": {
                    "type": "string",
                    "description": "Natural language description of the scene to generate",
                },
                "duration_seconds": {
                    "type": "number",
                    "description": "Target duration for the scene",
                },
                "shot_types": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of shot types needed (e.g., 'wide', 'close_up', 'medium')",
                },
                "key_moments": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Key moments or actions to capture",
                },
                "style": {
                    "type": "string",
                    "description": "Style reference or description",
                },
                "character_id": {
                    "type": "string",
                    "description": "Character ID for context (if using Neo4J)",
                },
                "world_name": {
                    "type": "string",
                    "description": "World name for context (if using Neo4J)",
                },
            },
            "required": ["scene_id", "description"],
        }

    async def execute(
        self,
        scene_id: str,
        description: str,
        duration_seconds: Optional[float] = None,
        shot_types: Optional[list[str]] = None,
        key_moments: Optional[list[str]] = None,
        style: Optional[str] = None,
        character_id: Optional[str] = None,
        world_name: Optional[str] = None,
    ) -> dict:
        """Generate footage for the scene."""
        if not self._manager.is_available:
            return {
                "success": False,
                "scene_id": scene_id,
                "error": "Content Agent is not installed. Cannot generate real footage.",
                "hint": "Use placeholder_generate or placeholder_generate_batch instead to create labeled color clips for preview/animatic mode.",
            }

        brief = SceneBrief(
            scene_id=scene_id,
            description=description,
            duration_seconds=duration_seconds,
            shot_types=shot_types or [],
            key_moments=key_moments or [],
            style=style,
            character_id=character_id,
            world_name=world_name,
        )

        logger.info("generate_footage.starting", scene_id=scene_id)

        result = await self._manager.generate_footage(brief)

        if result.status == AgentStatus.COMPLETED:
            logger.info(
                "footage_generate.success",
                scene_id=scene_id,
                video_count=len(result.video_paths),
                duration=result.duration,
            )
            return {
                "success": True,
                "scene_id": scene_id,
                "video_paths": result.video_paths,
                "duration_seconds": result.duration,
                "manifest": result.manifest,
                "message": f"Generated {len(result.video_paths)} video clips totaling {result.duration:.1f}s",
            }
        else:
            logger.error("footage_generate.failed", scene_id=scene_id, error=result.error)
            return {
                "success": False,
                "scene_id": scene_id,
                "error": result.error,
                "hint": "Check footage_check_available to verify Content Agent is installed. Simplify the scene description if generation fails.",
            }


class GenerateFootageBatchTool(BaseTool):
    """Generate footage for multiple scenes in parallel."""

    def __init__(self, manager: ContentAgentManager):
        self._manager = manager

    @property
    def name(self) -> str:
        return "footage_generate_batch"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.FOOTAGE

    @property
    def tags(self) -> list[str]:
        return ["generate", "batch", "parallel", "multiple", "scenes", "concurrent"]

    @property
    def description(self) -> str:
        return """Generate video footage for multiple scenes in parallel.

Spawns multiple Content Agents to generate footage concurrently.
More efficient than calling footage_generate multiple times.
Respects concurrency limits to avoid overloading the system."""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "scenes": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "scene_id": {"type": "string"},
                            "description": {"type": "string"},
                            "duration_seconds": {"type": "number"},
                            "shot_types": {"type": "array", "items": {"type": "string"}},
                            "key_moments": {"type": "array", "items": {"type": "string"}},
                            "style": {"type": "string"},
                        },
                        "required": ["scene_id", "description"],
                    },
                    "description": "List of scenes to generate",
                },
            },
            "required": ["scenes"],
        }

    async def execute(self, scenes: list[dict]) -> dict:
        """Generate footage for multiple scenes."""
        if not self._manager.is_available:
            return {
                "success": False,
                "error": "Content Agent is not installed. Cannot generate real footage.",
                "hint": "Use placeholder_generate or placeholder_generate_batch instead to create labeled color clips for preview/animatic mode.",
                "scene_count": len(scenes),
            }

        briefs = [
            SceneBrief(
                scene_id=s["scene_id"],
                description=s["description"],
                duration_seconds=s.get("duration_seconds"),
                shot_types=s.get("shot_types", []),
                key_moments=s.get("key_moments", []),
                style=s.get("style"),
            )
            for s in scenes
        ]

        logger.info("footage_generate_batch.starting", scene_count=len(briefs))

        results = await self._manager.generate_footage_batch(briefs)

        successful = [r for r in results if r.status == AgentStatus.COMPLETED]
        failed = [r for r in results if r.status == AgentStatus.FAILED]

        logger.info(
            "footage_generate_batch.complete",
            successful=len(successful),
            failed=len(failed),
        )

        response = {
            "success": len(failed) == 0,
            "total_scenes": len(scenes),
            "successful": len(successful),
            "failed": len(failed),
            "results": [
                {
                    "scene_id": r.scene_id,
                    "status": r.status.value,
                    "video_paths": r.video_paths,
                    "duration_seconds": r.duration,
                    "error": r.error,
                }
                for r in results
            ],
            "total_duration": sum(r.duration for r in successful),
        }

        if failed:
            response["hint"] = f"{len(failed)} scenes failed. Review individual errors. Try regenerating failed scenes with footage_generate."

        return response


class CheckContentAgentTool(BaseTool):
    """Check if Content Agent is available."""

    def __init__(self, manager: ContentAgentManager):
        self._manager = manager

    @property
    def name(self) -> str:
        return "footage_check_available"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.FOOTAGE

    @property
    def tags(self) -> list[str]:
        return ["check", "status", "available", "health", "content-agent"]

    @property
    def description(self) -> str:
        return """Check if Content Agent is available for footage generation.

Returns availability status and active instance count.
Run this before footage_generate to verify the system is ready."""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {},
            "required": [],
        }

    async def execute(self, **kwargs) -> dict:
        is_available = self._manager.is_available
        instances = self._manager.list_instances()

        response = {
            "available": is_available,
            "active_instances": len([i for i in instances if i["status"] == "running"]),
            "total_instances": len(instances),
            "message": (
                "Content Agent is available for footage generation"
                if is_available
                else "Content Agent not available - will use mock footage"
            ),
        }

        if not is_available:
            response["hint"] = "Install Content Agent: pip install -e '../Content Agent'"

        return response
