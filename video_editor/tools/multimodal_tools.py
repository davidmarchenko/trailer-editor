"""Multimodal analysis tools using Gemini's native audio/video understanding.

These tools leverage Gemini's ability to actually watch videos and listen to audio,
providing "human-like" analysis that complements algorithmic tools.

Only available when using Gemini as the LLM provider.
"""

from typing import Optional

import structlog

from video_editor.tools.base import BaseTool, ToolCategory

logger = structlog.get_logger(__name__)


class AudioListenTool(BaseTool):
    """Listen to audio and provide human-like analysis.

    Unlike algorithmic music analysis, this tool actually "listens" to the music
    and describes what it hears - mood, structure, key moments, lyrics, etc.
    """

    def __init__(self, multimodal_service):
        self._service = multimodal_service

    @property
    def name(self) -> str:
        return "audio_listen"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["audio", "listen", "music", "mood", "multimodal", "gemini"]

    @property
    def description(self) -> str:
        return """Listen to a music track and describe what you hear.

This uses AI to actually LISTEN to the music (like a human would) rather than
just analyzing waveforms. It provides insights that algorithmic analysis can't:

- The "vibe" and emotional feel of the track
- Where the energy peaks and valleys are
- What sections would work best for specific trailer moments
- Whether there are lyrics and what they're about
- Recommended sections for a trailer

**When to use:**
- At the START of music analysis, before algorithmic tools
- To get a "human" perspective on the track
- When algorithmic analysis isn't capturing the feel you want
- To understand lyrics and vocal sections

**Complements (don't replace):**
- `music_analyze` - still useful for precise BPM/beat data
- `music_detect_builds` - confirms energy builds
- `music_get_phrases` - precise phrase boundaries

**Example workflow:**
1. `audio_listen(audio_path)` → Get overall feel and key moments
2. `music_analyze(audio_path)` → Get precise timing data
3. Combine insights for best section selection

Returns structured analysis including:
- Overall description and mood
- Song structure with timestamps
- Key moments for trailer use
- Vocal/lyrics information
- Recommended sections for a 60s trailer"""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Path to the audio file (mp3, wav, etc.)",
                },
                "focus": {
                    "type": "string",
                    "enum": ["structure", "mood", "trailer_moments", "lyrics"],
                    "description": "Optional focus area for the analysis",
                },
            },
            "required": ["audio_path"],
        }

    async def execute(
        self,
        audio_path: str,
        focus: Optional[str] = None,
    ) -> dict:
        if not self._service.is_available:
            return {
                "success": False,
                "error": "Multimodal analysis requires Gemini. This feature is not available with other LLM providers.",
                "hint": "Set LLM_PROVIDER=gemini in your .env file to enable this feature.",
            }

        try:
            result = await self._service.listen_to_audio(audio_path, focus)

            return {
                "success": True,
                "description": result.description,
                "mood": result.mood,
                "structure": result.structure,
                "key_moments": result.key_moments,
                "lyrics_detected": result.lyrics_detected,
                "lyrics_summary": result.lyrics_summary,
                "recommended_sections": result.recommended_sections,
                "raw_analysis": result.raw_response,
            }

        except Exception as e:
            logger.error("audio_listen.error", error=str(e))
            return {
                "success": False,
                "error": str(e),
            }


class VideoAnalyzeClipTool(BaseTool):
    """Watch a video clip and describe its contents.

    Uses AI to actually WATCH the video and describe what's happening,
    the mood, action level, and how it could be used in a trailer.
    """

    def __init__(self, multimodal_service):
        self._service = multimodal_service

    @property
    def name(self) -> str:
        return "video_analyze_clip"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.VIDEO

    @property
    def tags(self) -> list[str]:
        return ["video", "analyze", "clip", "footage", "multimodal", "gemini"]

    @property
    def description(self) -> str:
        return """Watch a video clip and describe what's in it.

This uses AI to actually WATCH the video (like a human would) and provide
insights about the content, mood, and best use in a trailer.

**When to use:**
- After generating footage, to understand what was created
- When working with existing footage you're not familiar with
- To match clips to the right moments in your trailer
- To understand the "feel" of a clip beyond just its duration

**Returns:**
- Description of what's happening
- Visual mood/tone
- Action level (low/medium/high)
- Key moments with timestamps
- Suggested trailer use
- Technical observations

**Example:**
```python
video_analyze_clip(video_path="clips/action_scene.mp4")
# Returns: "High-energy chase scene through city streets.
#           Mood: Tense and urgent. Action: HIGH.
#           Best for: Action montage or climax sequence."
```"""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "video_path": {
                    "type": "string",
                    "description": "Path to the video file",
                },
                "context": {
                    "type": "string",
                    "description": "Optional context about the project (genre, style, etc.)",
                },
            },
            "required": ["video_path"],
        }

    async def execute(
        self,
        video_path: str,
        context: Optional[str] = None,
    ) -> dict:
        if not self._service.is_available:
            return {
                "success": False,
                "error": "Multimodal analysis requires Gemini. This feature is not available with other LLM providers.",
                "hint": "Set LLM_PROVIDER=gemini in your .env file to enable this feature.",
            }

        try:
            result = await self._service.analyze_video_clip(video_path, context)

            return {
                "success": True,
                "description": result.description,
                "mood": result.mood,
                "action_level": result.action_level,
                "key_moments": result.key_moments,
                "suggested_use": result.suggested_use,
                "technical_notes": result.technical_notes,
                "raw_analysis": result.raw_response,
            }

        except Exception as e:
            logger.error("video_analyze_clip.error", error=str(e))
            return {
                "success": False,
                "error": str(e),
            }


class TrailerReviewTool(BaseTool):
    """Watch an assembled trailer and provide detailed critique.

    Like having a creative director review your edit - identifies what works,
    what doesn't, and provides actionable suggestions for improvement.
    """

    def __init__(self, multimodal_service):
        self._service = multimodal_service

    @property
    def name(self) -> str:
        return "trailer_review"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.META

    @property
    def tags(self) -> list[str]:
        return ["review", "critique", "feedback", "trailer", "multimodal", "gemini"]

    @property
    def description(self) -> str:
        return """Watch an assembled trailer and provide a detailed creative review.

This is like having a senior trailer editor review your cut. The AI watches
the entire trailer and provides:

- Overall rating (1-10)
- What's working well (strengths)
- Specific issues with timestamps
- Pacing assessment
- Audio-visual sync evaluation
- Energy arc analysis
- Actionable improvement suggestions

**When to use:**
- AFTER assembling a trailer with `video_assemble`
- Before declaring the trailer complete
- To identify issues you might have missed
- To get a "fresh eyes" perspective

**Workflow:**
1. Assemble trailer with `video_assemble`
2. Run `trailer_review` to get feedback
3. If issues found, fix and reassemble
4. Run `trailer_qa_check` for final pass/fail

**Example:**
```python
trailer_review(
    video_path="output/trailer.mp4",
    genre="action",
    target_duration=60
)
# Returns detailed critique with timestamps and suggestions
```"""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "video_path": {
                    "type": "string",
                    "description": "Path to the assembled trailer video",
                },
                "genre": {
                    "type": "string",
                    "description": "Genre of the trailer (action, horror, drama, etc.)",
                },
                "target_duration": {
                    "type": "number",
                    "description": "Expected duration in seconds",
                },
            },
            "required": ["video_path"],
        }

    async def execute(
        self,
        video_path: str,
        genre: Optional[str] = None,
        target_duration: Optional[float] = None,
    ) -> dict:
        if not self._service.is_available:
            return {
                "success": False,
                "error": "Multimodal analysis requires Gemini. This feature is not available with other LLM providers.",
                "hint": "Set LLM_PROVIDER=gemini in your .env file to enable this feature.",
            }

        try:
            result = await self._service.review_trailer(
                video_path,
                target_duration=target_duration,
                genre=genre,
            )

            return {
                "success": True,
                "overall_rating": result.overall_rating,
                "strengths": result.strengths,
                "issues": result.issues,
                "pacing_notes": result.pacing_notes,
                "audio_sync_notes": result.audio_sync_notes,
                "energy_arc_notes": result.energy_arc_notes,
                "suggestions": result.suggestions,
                "raw_review": result.raw_response,
            }

        except Exception as e:
            logger.error("trailer_review.error", error=str(e))
            return {
                "success": False,
                "error": str(e),
            }


class TrailerQualityCheckTool(BaseTool):
    """Run a pass/fail quality check on the final trailer.

    This is the FINAL GATE before declaring a trailer complete. It checks
    for critical issues that would make the trailer unacceptable.
    """

    def __init__(self, multimodal_service):
        self._service = multimodal_service

    @property
    def name(self) -> str:
        return "trailer_qa_check"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.META

    @property
    def tags(self) -> list[str]:
        return ["qa", "quality", "check", "pass", "fail", "final", "multimodal", "gemini"]

    @property
    def description(self) -> str:
        return """Run a final quality assurance check on the trailer.

This is the LAST STEP before declaring a trailer complete. It watches the
trailer and checks for issues that would make it unacceptable.

**CRITICAL issues (auto-fail):**
- Audio cutting off mid-word or mid-note
- Major audio/video sync issues (>0.5s off)
- Black frames or missing content
- Distorted/clipping audio
- Energy arc completely wrong (climax at start)

**MAJOR issues (should fix):**
- Jarring cuts that feel like errors
- Sudden volume changes
- Pacing problems for the genre
- Missing essential elements

**When to use:**
- As the FINAL step after trailer_review
- Before declaring success
- After fixing any issues found in review

**Returns:**
- PASS/FAIL verdict
- Score (1-10)
- List of critical issues (if any)
- List of warnings
- Notes

**A trailer PASSES if:**
- No critical issues
- Energy builds properly
- Audio/video reasonably in sync
- Has proper beginning, middle, end
- Acceptable as a first draft

**Example:**
```python
result = trailer_qa_check(video_path="output/trailer.mp4")
if result["passed"]:
    # Trailer is ready!
else:
    # Fix issues and try again
```"""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "video_path": {
                    "type": "string",
                    "description": "Path to the final trailer video",
                },
            },
            "required": ["video_path"],
        }

    async def execute(
        self,
        video_path: str,
    ) -> dict:
        if not self._service.is_available:
            return {
                "success": False,
                "error": "Multimodal analysis requires Gemini. This feature is not available with other LLM providers.",
                "hint": "Set LLM_PROVIDER=gemini in your .env file to enable this feature.",
            }

        try:
            result = await self._service.quality_check(video_path)

            return {
                "success": True,
                "passed": result.passed,
                "score": result.score,
                "critical_issues": result.critical_issues,
                "warnings": result.warnings,
                "notes": result.notes,
                "verdict": "PASS" if result.passed else "FAIL",
                "raw_check": result.raw_response,
            }

        except Exception as e:
            logger.error("trailer_qa_check.error", error=str(e))
            return {
                "success": False,
                "error": str(e),
            }
