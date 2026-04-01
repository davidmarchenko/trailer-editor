"""Multimodal analysis service using Gemini's native audio/video understanding.

This service provides "human-like" analysis of media files by leveraging
Gemini's ability to actually watch videos and listen to audio, rather than
just analyzing waveforms or pixels algorithmically.

Only works with Gemini models. Gracefully degrades for other providers.
"""

import asyncio
import hashlib
import mimetypes
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import structlog

logger = structlog.get_logger(__name__)


@dataclass
class FileUploadCache:
    """Cache for uploaded files to avoid re-uploading."""

    # Map of file_hash -> (file_uri, mime_type, expiry_time)
    _cache: dict[str, tuple[str, str, float]] = field(default_factory=dict)

    def get(self, file_hash: str) -> Optional[tuple[str, str]]:
        """Get cached file URI and mime type if not expired."""
        if file_hash in self._cache:
            uri, mime_type, expiry = self._cache[file_hash]
            # Gemini files expire after ~48 hours, we use 24h to be safe
            import time
            if time.time() < expiry:
                return uri, mime_type
            else:
                del self._cache[file_hash]
        return None

    def set(self, file_hash: str, uri: str, mime_type: str, ttl_hours: float = 24):
        """Cache a file URI."""
        import time
        expiry = time.time() + (ttl_hours * 3600)
        self._cache[file_hash] = (uri, mime_type, expiry)

    def clear(self):
        """Clear all cached entries."""
        self._cache.clear()


@dataclass
class AudioAnalysisResult:
    """Result of listening to and analyzing audio."""

    description: str  # Overall description of the track
    mood: str  # Detected mood/vibe
    structure: str  # Description of song structure
    key_moments: list[dict]  # List of notable moments with timestamps
    lyrics_detected: bool  # Whether vocals/lyrics were detected
    lyrics_summary: Optional[str]  # Summary of lyrics if detected
    recommended_sections: list[dict]  # Suggested sections for trailer use
    raw_response: str  # Full model response


@dataclass
class VideoAnalysisResult:
    """Result of watching and analyzing video."""

    description: str  # What's happening in the video
    mood: str  # Visual mood/tone
    action_level: str  # low/medium/high
    key_moments: list[dict]  # Notable moments with timestamps
    suggested_use: str  # What kind of trailer moment this fits
    technical_notes: list[str]  # Any technical observations (quality, cuts, etc.)
    raw_response: str


@dataclass
class TrailerReviewResult:
    """Result of reviewing an assembled trailer."""

    overall_rating: int  # 1-10
    strengths: list[str]  # What works well
    issues: list[dict]  # Problems with timestamps
    pacing_notes: str  # Comments on pacing/rhythm
    audio_sync_notes: str  # Comments on audio-visual sync
    energy_arc_notes: str  # Comments on energy progression
    suggestions: list[str]  # Improvement suggestions
    raw_response: str


@dataclass
class QualityCheckResult:
    """Result of quality assurance check."""

    passed: bool  # Overall pass/fail
    score: int  # 1-10
    critical_issues: list[dict]  # Must-fix issues
    warnings: list[dict]  # Should-fix issues
    notes: list[str]  # General observations
    raw_response: str


class GeminiMultimodalService:
    """Service for multimodal analysis using Gemini.

    Provides methods to:
    - Listen to audio and describe it (mood, structure, key moments)
    - Watch video and describe it (content, mood, suggested use)
    - Review assembled trailers (detailed critique)
    - Quality check final output (pass/fail gate)

    Handles file uploads to Gemini with caching to avoid redundant uploads.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "gemini-2.0-flash",  # Fast model good for analysis
    ):
        """Initialize the multimodal service.

        Args:
            api_key: Gemini API key. If None, will try to get from environment.
            model: Model to use for analysis. gemini-2.0-flash recommended for speed.
        """
        self._api_key = api_key
        self._model = model
        self._client = None
        self._cache = FileUploadCache()
        self._available = False

    async def connect(self) -> None:
        """Initialize the Gemini client."""
        try:
            from google import genai

            if self._api_key:
                self._client = genai.Client(api_key=self._api_key)
            else:
                # Try to get from environment
                import os
                api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
                if api_key:
                    self._client = genai.Client(api_key=api_key)
                else:
                    logger.warning("multimodal_service.no_api_key")
                    self._available = False
                    return

            self._available = True
            logger.info(
                "multimodal_service.connected",
                model=self._model,
            )

        except ImportError:
            logger.warning(
                "multimodal_service.import_error",
                message="google-genai not installed"
            )
            self._available = False

    async def close(self) -> None:
        """Clean up resources."""
        self._cache.clear()
        self._client = None
        self._available = False
        logger.info("multimodal_service.closed")

    @property
    def is_available(self) -> bool:
        """Check if the service is available (Gemini client initialized)."""
        return self._available and self._client is not None

    def _get_file_hash(self, file_path: str) -> str:
        """Get a hash of a file for caching purposes."""
        path = Path(file_path)
        # Use file path + size + mtime for quick hash
        stat = path.stat()
        key = f"{file_path}:{stat.st_size}:{stat.st_mtime}"
        return hashlib.md5(key.encode()).hexdigest()

    async def _upload_file(self, file_path: str) -> tuple[str, str]:
        """Upload a file to Gemini, using cache if available.

        After upload, polls until the file is in ACTIVE state (ready for use).
        Video files especially need processing time before they can be used.

        Returns:
            Tuple of (file_uri, mime_type)
        """
        if not self.is_available:
            raise RuntimeError("Multimodal service not available")

        file_hash = self._get_file_hash(file_path)

        # Check cache (skip for video files as they may need re-processing)
        ext = Path(file_path).suffix.lower()
        is_video = ext in {".mp4", ".mpeg", ".mpg", ".mov", ".avi", ".flv", ".webm", ".wmv", ".3gp", ".3gpp"}

        cached = self._cache.get(file_hash)
        if cached and not is_video:
            # For audio, trust the cache (audio processing is fast)
            logger.debug("multimodal_service.cache_hit", file=file_path)
            return cached

        # Upload to Gemini
        logger.info("multimodal_service.uploading", file=file_path)

        # Detect mime type
        mime_type, _ = mimetypes.guess_type(file_path)
        if not mime_type:
            # Default based on extension - aligned with Gemini's supported formats
            # Audio: WAV, MP3, AIFF, AAC, OGG Vorbis, FLAC
            # Video: mp4, mpeg, mov, avi, x-flv, mpg, webm, wmv, 3gpp
            ext = Path(file_path).suffix.lower()
            mime_map = {
                # Audio formats
                ".mp3": "audio/mpeg",
                ".wav": "audio/wav",
                ".aiff": "audio/aiff",
                ".aac": "audio/aac",
                ".ogg": "audio/ogg",
                ".flac": "audio/flac",
                # Video formats
                ".mp4": "video/mp4",
                ".mpeg": "video/mpeg",
                ".mpg": "video/mpeg",
                ".mov": "video/quicktime",
                ".avi": "video/x-msvideo",
                ".flv": "video/x-flv",
                ".webm": "video/webm",
                ".wmv": "video/x-ms-wmv",
                ".3gp": "video/3gpp",
                ".3gpp": "video/3gpp",
            }
            mime_type = mime_map.get(ext, "application/octet-stream")

        # Upload (this is synchronous in the SDK, run in executor)
        loop = asyncio.get_event_loop()
        file_obj = await loop.run_in_executor(
            None,
            lambda: self._client.files.upload(file=file_path)
        )

        # Wait for file to become ACTIVE (especially important for video)
        file_obj = await self._wait_for_file_active(file_obj.name)

        # Cache the result
        self._cache.set(file_hash, file_obj.uri, mime_type)

        logger.info(
            "multimodal_service.uploaded",
            file=file_path,
            uri=file_obj.uri,
            mime_type=mime_type,
            state="ACTIVE",
        )

        return file_obj.uri, mime_type

    async def _wait_for_file_active(
        self,
        file_name: str,
        timeout_seconds: float = 300,  # 5 minutes max wait
        poll_interval: float = 2.0,
    ):
        """Wait for an uploaded file to become ACTIVE.

        Video files need processing time after upload before they can be used.

        Args:
            file_name: The file name/ID returned from upload
            timeout_seconds: Maximum time to wait
            poll_interval: Time between status checks

        Returns:
            The file object once it's ACTIVE

        Raises:
            TimeoutError: If file doesn't become ACTIVE within timeout
            RuntimeError: If file processing fails
        """
        import time
        start_time = time.time()
        loop = asyncio.get_event_loop()

        logger.info("multimodal_service.waiting_for_active", file=file_name)

        while True:
            # Check file state
            file_info = await loop.run_in_executor(
                None,
                lambda: self._client.files.get(name=file_name)
            )

            # Get state - handle both enum and string representations
            state = file_info.state
            state_name = state.name if hasattr(state, 'name') else str(state)

            if state_name == "ACTIVE":
                logger.info(
                    "multimodal_service.file_active",
                    file=file_name,
                    wait_time=time.time() - start_time,
                )
                return file_info

            elif state_name == "FAILED":
                error_msg = getattr(file_info, 'error', {})
                raise RuntimeError(f"File processing failed: {error_msg}")

            elif state_name == "PROCESSING":
                elapsed = time.time() - start_time
                if elapsed > timeout_seconds:
                    raise TimeoutError(
                        f"File {file_name} still PROCESSING after {timeout_seconds}s. "
                        "Video files may take longer - try again or use a shorter video."
                    )

                logger.debug(
                    "multimodal_service.file_processing",
                    file=file_name,
                    elapsed=elapsed,
                )
                await asyncio.sleep(poll_interval)

            else:
                # Unknown state
                raise RuntimeError(f"Unknown file state: {state_name}")

    async def _generate_with_media(
        self,
        file_path: str,
        prompt: str,
        system_instruction: Optional[str] = None,
    ) -> str:
        """Generate content with a media file.

        Args:
            file_path: Path to audio or video file
            prompt: The prompt/question to ask about the media
            system_instruction: Optional system instruction

        Returns:
            Model's text response
        """
        from google.genai import types

        # Upload file
        file_uri, mime_type = await self._upload_file(file_path)

        # Build content
        parts = [
            types.Part.from_uri(file_uri=file_uri, mime_type=mime_type),
            types.Part.from_text(text=prompt),
        ]

        contents = [types.Content(role="user", parts=parts)]

        # Build config
        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            max_output_tokens=4096,
        )

        # Generate
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: self._client.models.generate_content(
                model=self._model,
                contents=contents,
                config=config,
            )
        )

        # Extract text
        if response.candidates and response.candidates[0].content:
            text_parts = []
            for part in response.candidates[0].content.parts:
                if hasattr(part, 'text') and part.text:
                    text_parts.append(part.text)
            return "\n".join(text_parts)

        return ""

    async def listen_to_audio(
        self,
        audio_path: str,
        focus: Optional[str] = None,
    ) -> AudioAnalysisResult:
        """Listen to an audio file and provide human-like analysis.

        This is different from algorithmic analysis - it's like having a
        music producer listen to the track and describe what they hear.

        Args:
            audio_path: Path to audio file (mp3, wav, etc.)
            focus: Optional focus area ("structure", "mood", "trailer_moments", etc.)

        Returns:
            AudioAnalysisResult with detailed analysis
        """
        if not self.is_available:
            raise RuntimeError("Multimodal service not available. Requires Gemini.")

        system_instruction = """You are an expert music supervisor and trailer editor.
You're listening to a track to evaluate it for use in a movie trailer.
Provide detailed, practical analysis that would help an editor cut a trailer to this music.
Be specific with timestamps (format: MM:SS, e.g., 01:30 for 1 minute 30 seconds)."""

        focus_prompts = {
            "structure": "Focus on the song structure - intro, verses, choruses, drops, outros. Where are the natural sections?",
            "mood": "Focus on the emotional journey of the track. How does the mood evolve?",
            "trailer_moments": "Focus on identifying the best moments for trailer use - impacts, drops, quiet moments for dialogue, title card moments.",
            "lyrics": "Focus on the lyrics and vocals. What are they saying? Where are the vocal sections?",
        }

        focus_text = focus_prompts.get(focus, "Analyze this track comprehensively for trailer use.")

        prompt = f"""Listen to this music track carefully.

{focus_text}

Provide your analysis in this exact format:

## Overall Description
[2-3 sentences describing the track - genre, energy, vibe]

## Mood
[One or two words for the primary mood, e.g., "Epic and triumphant" or "Dark and tense"]

## Structure
[Describe the song structure with timestamps, e.g.:]
- 0:00-0:15: Atmospheric intro, building tension
- 0:15-0:45: Main verse, medium energy
- 0:45-1:00: Pre-chorus build
- 1:00-1:30: Chorus/drop, high energy
[etc.]

## Key Moments (for trailer use)
List the most useful moments for a trailer editor:
1. [Timestamp] - [Description] - Best for: [suggested use, e.g., "title reveal", "action montage", "quiet dialogue moment"]
2. [etc.]

## Vocals/Lyrics
- Vocals present: [Yes/No]
- If yes, vocal sections: [timestamps]
- Lyric summary: [Brief summary if lyrics are present, or "Instrumental" if not]

## Recommended Trailer Sections
If you were cutting a 60-second trailer to this track, which sections would you use?
1. [Start-End timestamp] - Why: [reason]
2. [Alternative option if different approach]

Be specific with timestamps. This analysis will directly inform editing decisions."""

        logger.info("multimodal_service.listening", audio=audio_path)

        response = await self._generate_with_media(
            audio_path,
            prompt,
            system_instruction,
        )

        # Parse the response into structured data
        result = self._parse_audio_analysis(response)

        logger.info(
            "multimodal_service.audio_analyzed",
            audio=audio_path,
            mood=result.mood,
            key_moments=len(result.key_moments),
        )

        return result

    def _parse_audio_analysis(self, response: str) -> AudioAnalysisResult:
        """Parse the model's response into structured AudioAnalysisResult."""
        import re

        # Extract sections using headers
        description = ""
        mood = ""
        structure = ""
        key_moments = []
        lyrics_detected = False
        lyrics_summary = None
        recommended_sections = []

        # Simple parsing - extract sections between headers
        sections = re.split(r'\n## ', response)

        for section in sections:
            section_lower = section.lower()

            if section_lower.startswith("overall description"):
                description = section.split("\n", 1)[1].strip() if "\n" in section else ""

            elif section_lower.startswith("mood"):
                mood = section.split("\n", 1)[1].strip() if "\n" in section else ""
                # Clean up mood to be concise
                mood = mood.split("\n")[0].strip()

            elif section_lower.startswith("structure"):
                structure = section.split("\n", 1)[1].strip() if "\n" in section else ""

            elif section_lower.startswith("key moments"):
                content = section.split("\n", 1)[1].strip() if "\n" in section else ""
                # Parse numbered list
                for line in content.split("\n"):
                    line = line.strip()
                    if line and (line[0].isdigit() or line.startswith("-")):
                        # Try to extract timestamp and description
                        match = re.search(r'(\d+:\d+|\d+\.\d+|\d+s)', line)
                        if match:
                            key_moments.append({
                                "timestamp": match.group(1),
                                "description": line,
                            })

            elif section_lower.startswith("vocals") or section_lower.startswith("lyrics"):
                content = section.split("\n", 1)[1].strip() if "\n" in section else ""
                lyrics_detected = "yes" in content.lower() and "no" not in content.lower().split("yes")[0]
                if lyrics_detected:
                    # Try to find summary
                    for line in content.split("\n"):
                        if "summary" in line.lower():
                            lyrics_summary = line.split(":", 1)[1].strip() if ":" in line else None

            elif section_lower.startswith("recommended"):
                content = section.split("\n", 1)[1].strip() if "\n" in section else ""
                for line in content.split("\n"):
                    line = line.strip()
                    if line and (line[0].isdigit() or line.startswith("-")):
                        match = re.search(r'(\d+:\d+[-–]\d+:\d+|\d+\.\d+[-–]\d+\.\d+)', line)
                        if match:
                            recommended_sections.append({
                                "range": match.group(1),
                                "description": line,
                            })

        return AudioAnalysisResult(
            description=description,
            mood=mood,
            structure=structure,
            key_moments=key_moments,
            lyrics_detected=lyrics_detected,
            lyrics_summary=lyrics_summary,
            recommended_sections=recommended_sections,
            raw_response=response,
        )

    async def analyze_video_clip(
        self,
        video_path: str,
        context: Optional[str] = None,
    ) -> VideoAnalysisResult:
        """Watch a video clip and describe what's in it.

        Args:
            video_path: Path to video file
            context: Optional context about the project (genre, style, etc.)

        Returns:
            VideoAnalysisResult with detailed analysis
        """
        if not self.is_available:
            raise RuntimeError("Multimodal service not available. Requires Gemini.")

        system_instruction = """You are an expert video editor analyzing footage for a trailer.
Describe what you see objectively and suggest how it could be used in editing.
Be specific about timing and visual elements."""

        context_text = f"\nProject context: {context}" if context else ""

        prompt = f"""Watch this video clip carefully.{context_text}

Provide your analysis in this exact format:

## Description
[What's happening in this clip - be specific about visuals, action, subjects]

## Mood
[The visual mood/tone - e.g., "Dark and gritty", "Bright and hopeful", "Tense and claustrophobic"]

## Action Level
[One of: LOW (static, dialogue), MEDIUM (movement, moderate action), HIGH (fast action, intense)]

## Key Moments
List notable moments with timestamps:
1. [Timestamp] - [What happens] - Visual impact: [low/medium/high]

## Suggested Trailer Use
What kind of trailer moment would this clip be best for?
[e.g., "Opening establishing shot", "Action montage beat", "Emotional character moment", "Climax reveal"]

## Technical Notes
Any technical observations (quality, camera movement, cuts, effects)?
- [Note 1]
- [Note 2]"""

        logger.info("multimodal_service.analyzing_video", video=video_path)

        response = await self._generate_with_media(
            video_path,
            prompt,
            system_instruction,
        )

        result = self._parse_video_analysis(response)

        logger.info(
            "multimodal_service.video_analyzed",
            video=video_path,
            mood=result.mood,
            action_level=result.action_level,
        )

        return result

    def _parse_video_analysis(self, response: str) -> VideoAnalysisResult:
        """Parse the model's response into structured VideoAnalysisResult."""
        import re

        description = ""
        mood = ""
        action_level = "MEDIUM"
        key_moments = []
        suggested_use = ""
        technical_notes = []

        sections = re.split(r'\n## ', response)

        for section in sections:
            section_lower = section.lower()

            if section_lower.startswith("description"):
                description = section.split("\n", 1)[1].strip() if "\n" in section else ""

            elif section_lower.startswith("mood"):
                mood = section.split("\n", 1)[1].strip() if "\n" in section else ""
                mood = mood.split("\n")[0].strip()

            elif section_lower.startswith("action level"):
                content = section.split("\n", 1)[1].strip() if "\n" in section else ""
                content_upper = content.upper()
                if "HIGH" in content_upper:
                    action_level = "HIGH"
                elif "LOW" in content_upper:
                    action_level = "LOW"
                else:
                    action_level = "MEDIUM"

            elif section_lower.startswith("key moments"):
                content = section.split("\n", 1)[1].strip() if "\n" in section else ""
                for line in content.split("\n"):
                    line = line.strip()
                    if line and (line[0].isdigit() or line.startswith("-")):
                        key_moments.append({"description": line})

            elif section_lower.startswith("suggested"):
                suggested_use = section.split("\n", 1)[1].strip() if "\n" in section else ""
                suggested_use = suggested_use.split("\n")[0].strip()

            elif section_lower.startswith("technical"):
                content = section.split("\n", 1)[1].strip() if "\n" in section else ""
                for line in content.split("\n"):
                    line = line.strip()
                    if line and line.startswith("-"):
                        technical_notes.append(line[1:].strip())

        return VideoAnalysisResult(
            description=description,
            mood=mood,
            action_level=action_level,
            key_moments=key_moments,
            suggested_use=suggested_use,
            technical_notes=technical_notes,
            raw_response=response,
        )

    async def review_trailer(
        self,
        video_path: str,
        target_duration: Optional[float] = None,
        genre: Optional[str] = None,
    ) -> TrailerReviewResult:
        """Watch an assembled trailer and provide detailed critique.

        This is like having a creative director review the edit.

        Args:
            video_path: Path to the assembled trailer video
            target_duration: Expected duration (for checking)
            genre: Genre for context (action, horror, drama, etc.)

        Returns:
            TrailerReviewResult with detailed critique
        """
        if not self.is_available:
            raise RuntimeError("Multimodal service not available. Requires Gemini.")

        system_instruction = """You are a senior trailer editor reviewing a cut.
Be constructive but honest. Identify specific issues with timestamps.
Your feedback should be actionable - what exactly should be fixed and how."""

        context_parts = []
        if target_duration:
            context_parts.append(f"Target duration: {target_duration} seconds")
        if genre:
            context_parts.append(f"Genre: {genre}")
        context_text = "\n".join(context_parts) if context_parts else ""

        prompt = f"""Watch this trailer carefully and provide a professional review.

{context_text}

Evaluate and respond in this exact format:

## Overall Rating
[Score 1-10] - [One sentence summary]

## Strengths
What works well in this edit?
- [Strength 1]
- [Strength 2]
- [Strength 3]

## Issues
Problems that should be fixed (with timestamps):
1. [Timestamp] - [Issue description] - Severity: [CRITICAL/MAJOR/MINOR]
2. [etc.]

## Pacing
How does the pacing feel? Does it build properly?
[Your assessment]

## Audio-Visual Sync
How well do the visuals sync with the music/audio?
[Your assessment - note any specific sync issues with timestamps]

## Energy Arc
Does the energy build appropriately? (Should go: quiet → medium → loud → biggest)
[Your assessment]

## Suggestions
Top 3 things that would most improve this trailer:
1. [Suggestion 1]
2. [Suggestion 2]
3. [Suggestion 3]

Be specific and actionable. This feedback will be used to improve the edit."""

        logger.info("multimodal_service.reviewing_trailer", video=video_path)

        response = await self._generate_with_media(
            video_path,
            prompt,
            system_instruction,
        )

        result = self._parse_trailer_review(response)

        logger.info(
            "multimodal_service.trailer_reviewed",
            video=video_path,
            rating=result.overall_rating,
            issues=len(result.issues),
        )

        return result

    def _parse_trailer_review(self, response: str) -> TrailerReviewResult:
        """Parse the model's response into structured TrailerReviewResult."""
        import re

        overall_rating = 5
        strengths = []
        issues = []
        pacing_notes = ""
        audio_sync_notes = ""
        energy_arc_notes = ""
        suggestions = []

        sections = re.split(r'\n## ', response)

        for section in sections:
            section_lower = section.lower()

            if section_lower.startswith("overall rating"):
                content = section.split("\n", 1)[1].strip() if "\n" in section else section
                # Extract number
                match = re.search(r'(\d+)', content)
                if match:
                    overall_rating = min(10, max(1, int(match.group(1))))

            elif section_lower.startswith("strengths"):
                content = section.split("\n", 1)[1].strip() if "\n" in section else ""
                for line in content.split("\n"):
                    line = line.strip()
                    if line and line.startswith("-"):
                        strengths.append(line[1:].strip())

            elif section_lower.startswith("issues"):
                content = section.split("\n", 1)[1].strip() if "\n" in section else ""
                for line in content.split("\n"):
                    line = line.strip()
                    if line and (line[0].isdigit() or line.startswith("-")):
                        severity = "MINOR"
                        if "CRITICAL" in line.upper():
                            severity = "CRITICAL"
                        elif "MAJOR" in line.upper():
                            severity = "MAJOR"
                        issues.append({
                            "description": line,
                            "severity": severity,
                        })

            elif section_lower.startswith("pacing"):
                pacing_notes = section.split("\n", 1)[1].strip() if "\n" in section else ""

            elif section_lower.startswith("audio"):
                audio_sync_notes = section.split("\n", 1)[1].strip() if "\n" in section else ""

            elif section_lower.startswith("energy"):
                energy_arc_notes = section.split("\n", 1)[1].strip() if "\n" in section else ""

            elif section_lower.startswith("suggestions"):
                content = section.split("\n", 1)[1].strip() if "\n" in section else ""
                for line in content.split("\n"):
                    line = line.strip()
                    if line and (line[0].isdigit() or line.startswith("-")):
                        # Remove leading number/dash
                        suggestion = re.sub(r'^[\d\.\-\)]+\s*', '', line)
                        if suggestion:
                            suggestions.append(suggestion)

        return TrailerReviewResult(
            overall_rating=overall_rating,
            strengths=strengths,
            issues=issues,
            pacing_notes=pacing_notes,
            audio_sync_notes=audio_sync_notes,
            energy_arc_notes=energy_arc_notes,
            suggestions=suggestions,
            raw_response=response,
        )

    async def quality_check(
        self,
        video_path: str,
        criteria: Optional[dict] = None,
    ) -> QualityCheckResult:
        """Run a pass/fail quality check on the final trailer.

        This is the final gate before declaring success.

        Args:
            video_path: Path to the final trailer
            criteria: Optional specific criteria to check

        Returns:
            QualityCheckResult with pass/fail and details
        """
        if not self.is_available:
            raise RuntimeError("Multimodal service not available. Requires Gemini.")

        system_instruction = """You are a quality assurance specialist for video trailers.
Your job is to identify any issues that would make this trailer unacceptable for release.
Be thorough but fair. Minor imperfections are okay; focus on real problems."""

        criteria_text = ""
        if criteria:
            criteria_text = "\nSpecific criteria to check:\n"
            for key, value in criteria.items():
                criteria_text += f"- {key}: {value}\n"

        prompt = f"""Watch this trailer and perform a quality check.
{criteria_text}

## Quality Criteria

Check for these issues:

**CRITICAL (auto-fail):**
- Audio cutting off mid-word or mid-note
- Major audio/video sync issues (>0.5s off)
- Black frames or missing content
- Distorted/clipping audio
- Completely wrong energy arc (climax at start)

**MAJOR (should fix):**
- Jarring cuts that feel like errors
- Inconsistent audio levels (sudden volume changes)
- Pacing issues (too fast/slow for genre)
- Missing essential elements (no title card, no ending)

**MINOR (nice to fix):**
- Slightly off-beat cuts
- Could use polish on transitions
- Minor pacing tweaks possible

Respond in this exact format:

## PASS/FAIL
[PASS or FAIL] - [One sentence reason]

## Score
[1-10] - [Brief justification]

## Critical Issues
[List any critical issues that cause auto-fail, or "None found"]
1. [Timestamp] - [Issue]

## Warnings
[List major/minor issues that should be addressed]
1. [Timestamp] - [Issue] - [Severity: MAJOR/MINOR]

## Notes
[Any other observations]
- [Note 1]

A trailer should PASS if it:
- Has no critical issues
- Energy builds appropriately (doesn't peak at the start)
- Audio and video are reasonably in sync
- Has a proper beginning, middle, and end
- Would be acceptable to show to a client as a first draft"""

        logger.info("multimodal_service.quality_check", video=video_path)

        response = await self._generate_with_media(
            video_path,
            prompt,
            system_instruction,
        )

        result = self._parse_quality_check(response)

        logger.info(
            "multimodal_service.qa_complete",
            video=video_path,
            passed=result.passed,
            score=result.score,
            critical_issues=len(result.critical_issues),
        )

        return result

    def _parse_quality_check(self, response: str) -> QualityCheckResult:
        """Parse the model's response into structured QualityCheckResult."""
        import re

        passed = False
        score = 5
        critical_issues = []
        warnings = []
        notes = []

        sections = re.split(r'\n## ', response)

        for section in sections:
            section_lower = section.lower()

            if section_lower.startswith("pass/fail") or section_lower.startswith("pass") or section_lower.startswith("fail"):
                content = section.upper()
                # Check for PASS (but not FAIL containing PASS)
                if "PASS" in content and "FAIL" not in content.split("PASS")[0]:
                    passed = True
                else:
                    passed = False

            elif section_lower.startswith("score"):
                content = section.split("\n", 1)[1].strip() if "\n" in section else section
                match = re.search(r'(\d+)', content)
                if match:
                    score = min(10, max(1, int(match.group(1))))

            elif section_lower.startswith("critical"):
                content = section.split("\n", 1)[1].strip() if "\n" in section else ""
                if "none" not in content.lower():
                    for line in content.split("\n"):
                        line = line.strip()
                        if line and (line[0].isdigit() or line.startswith("-")):
                            critical_issues.append({"description": line})

            elif section_lower.startswith("warnings"):
                content = section.split("\n", 1)[1].strip() if "\n" in section else ""
                for line in content.split("\n"):
                    line = line.strip()
                    if line and (line[0].isdigit() or line.startswith("-")):
                        severity = "MINOR"
                        if "MAJOR" in line.upper():
                            severity = "MAJOR"
                        warnings.append({
                            "description": line,
                            "severity": severity,
                        })

            elif section_lower.startswith("notes"):
                content = section.split("\n", 1)[1].strip() if "\n" in section else ""
                for line in content.split("\n"):
                    line = line.strip()
                    if line and line.startswith("-"):
                        notes.append(line[1:].strip())

        # If there are critical issues, force fail
        if critical_issues:
            passed = False

        return QualityCheckResult(
            passed=passed,
            score=score,
            critical_issues=critical_issues,
            warnings=warnings,
            notes=notes,
            raw_response=response,
        )
