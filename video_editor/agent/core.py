"""Video Editor Agent - the main orchestrator for trailer creation."""

import asyncio
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import structlog

from video_editor.agent.prompts import SYSTEM_PROMPT, get_system_prompt
from video_editor.agent.progress import ProgressDisplay
from video_editor.config import Config
from video_editor.tools import (
    BaseTool,
    ToolRegistry,
    # Music tools
    GenerateMusicTool,
    CheckMusicServiceTool,
    AnalyzeMusicTool,
    GetCutPointsTool,
    SyncShotsToMusicTool,
    GetBeatTimesTool,
    GetPhraseBoundariesTool,
    DetectVocalActivityTool,
    FindSimilarSectionsTool,
    GetSafeCutPointsTool,
    DetectImpactsTool,
    DetectBuildsAndDropsTool,
    GetDynamicsTool,
    GetMusicalMoodTool,
    InsertSilenceTool,
    ListMusicMoodsTool,
    ExtractSectionTool,
    SpliceSectionsTool,
    TimeStretchTool,
    GetCutPatternTool,
    DetectRhythmChangesTool,
    # Dynamic/onset-based cutting tools
    DetectOnsetsTool,
    DetectAccentsTool,
    GetDynamicCutPointsTool,
    # Unified cut tool (primary tool for shot timing)
    GetCutsTool,
    # Sound effect tools
    AddDroneTool,
    # Audio mixing tools
    DuckAtTool,
    LayerTracksTool,
    PrependSilenceTool,
    # Assembly tools
    AssembleTrailerTool,
    GetVideoDurationTool,
    GetVideoInfoTool,
    TrimVideoTool,
    # Content Agent tools
    GenerateFootageTool,
    GenerateFootageBatchTool,
    CheckContentAgentTool,
    # Placeholder tools
    GeneratePlaceholderTool,
    GeneratePlaceholderBatchTool,
    # Meta tools
    SearchToolsTool,
    ValidatePlanTool,
    # Multimodal tools (Gemini-only)
    AudioListenTool,
    VideoAnalyzeClipTool,
    TrailerReviewTool,
    TrailerQualityCheckTool,
)
from video_editor.services import (
    MusicGenerationService,
    FalMusicGenerationService,
    AceStepMusicGenerationService,
    FallbackMusicGenerationService,
    MusicAnalysisService,
    MusicEditor,
    AssemblyService,
    ContentAgentManager,
    ColorClipGenerator,
    GeminiMultimodalService,
)

logger = structlog.get_logger(__name__)


@dataclass
class TrailerBrief:
    """Brief for creating a trailer."""

    title: str
    description: str  # What the trailer should convey
    duration_seconds: int = 30

    # Music preferences
    music_mood: Optional[str] = None  # e.g., "epic", "tense"
    music_genre: Optional[str] = None  # e.g., "cinematic", "orchestral"
    music_path: Optional[str] = None  # Use existing music instead of generating

    # Visual style
    style: Optional[str] = None
    aspect_ratio: str = "16:9"

    # Scenes/shots (optional - agent will plan if not provided)
    scenes: list[dict] = field(default_factory=list)

    # Mode
    music_only: bool = False  # Only generate/edit music, skip footage
    preview_mode: bool = False  # Use placeholder clips instead of real footage

    # Output
    output_path: str = "./output/trailer.mp4"


@dataclass
class TrailerResult:
    """Result of trailer creation."""

    success: bool
    output_path: Optional[str] = None
    duration: float = 0.0
    error: Optional[str] = None

    # Details
    music_path: Optional[str] = None
    scene_count: int = 0
    messages: list[str] = field(default_factory=list)


class VideoEditorAgent:
    """The Video Editor Agent - orchestrates trailer creation.

    This agent coordinates:
    1. Music generation/selection
    2. Music analysis for beat-synced editing
    3. Content Agent spawning for footage
    4. Final assembly with FFmpeg

    It uses a tool-based reasoning loop similar to Content Agent,
    allowing an LLM to make decisions about the creative process.
    """

    def __init__(
        self,
        config: Config,
        llm_client: Optional[Any] = None,  # Optional LLM client for autonomous mode
        verbose: bool = False,
        debug: bool = False,  # Show full LLM output without truncation
        model: Optional[str] = None,  # Override model (default: from config/provider)
    ):
        self.config = config
        self.llm_client = llm_client
        self.verbose = verbose
        self.debug = debug

        # Determine model based on provider
        if model:
            self._model = model
        elif config.llm_provider == "gemini":
            self._model = config.gemini_model
        else:
            self._model = "claude-sonnet-4-20250514"

        # Progress display
        self._progress = ProgressDisplay(enabled=verbose, debug_mode=debug)

        # Services (initialized in connect())
        self._music_gen = None  # MusicGenerationService or FalMusicGenerationService
        self._music_backend: str = "elevenlabs"  # Updated in connect()
        self._music_analysis: Optional[MusicAnalysisService] = None
        self._music_editor: Optional[MusicEditor] = None
        self._assembly: Optional[AssemblyService] = None
        self._content_manager: Optional[ContentAgentManager] = None
        self._placeholder_gen: Optional[ColorClipGenerator] = None
        self._multimodal: Optional[GeminiMultimodalService] = None

        # Tool registry
        self._tools: Optional[ToolRegistry] = None

    async def connect(self) -> None:
        """Initialize all services and tools."""
        logger.info("video_editor_agent.connecting")

        # Build list of configured backends in priority order
        backends = []
        if self.config.use_fal_backend():
            backends.append(("fal", FalMusicGenerationService(
                api_key=self.config.fal_api_key,
                output_dir=self.config.music_output_dir,
                timeout=self.config.music_generation_timeout,
            )))
        music_api_key = self.config.get_music_api_key()
        if music_api_key:
            backends.append(("elevenlabs", MusicGenerationService(
                api_key=music_api_key,
                output_dir=self.config.music_output_dir,
                timeout=self.config.music_generation_timeout,
            )))
        if self.config.use_ace_step_backend():
            backends.append(("ace_step", AceStepMusicGenerationService(
                service_url=self.config.ace_step_service_url,
                api_key=self.config.ace_step_api_key,
                output_dir=self.config.music_output_dir,
                timeout=self.config.music_generation_timeout,
            )))

        if len(backends) == 1:
            self._music_gen = backends[0][1]
            self._music_backend = backends[0][0]
        elif len(backends) > 1:
            self._music_gen = FallbackMusicGenerationService(backends)
            self._music_backend = backends[0][0]  # primary for tool description
        else:
            # No backends configured — use ElevenLabs with empty key (will fail with clear error)
            self._music_gen = MusicGenerationService(
                api_key="", output_dir=self.config.music_output_dir,
                timeout=self.config.music_generation_timeout,
            )
            self._music_backend = "elevenlabs"
        await self._music_gen.connect()

        self._music_analysis = MusicAnalysisService()
        await self._music_analysis.connect()

        self._music_editor = MusicEditor(output_dir=self.config.music_output_dir)
        await self._music_editor.connect()

        self._assembly = AssemblyService()
        await self._assembly.connect()

        self._content_manager = ContentAgentManager(
            content_agent_path=self.config.content_agent_path,
        )
        await self._content_manager.connect()

        # Initialize placeholder clip generator
        self._placeholder_gen = ColorClipGenerator(output_dir="./output/clips")
        await self._placeholder_gen.connect()

        # Initialize multimodal service (Gemini-only, gracefully unavailable otherwise)
        self._multimodal = GeminiMultimodalService(
            api_key=self.config.gemini_api_key,
        )
        await self._multimodal.connect()

        # Register tools
        self._tools = self._create_tool_registry()

        logger.info(
            "video_editor_agent.connected",
            tool_count=len(self._tools),
            content_agent_available=self._content_manager.is_available,
            music_analysis_backend=self._music_analysis.backend,
            music_backend=self._music_backend,
        )

    async def close(self) -> None:
        """Close all services."""
        if self._music_gen:
            await self._music_gen.close()
        if self._music_analysis:
            await self._music_analysis.close()
        if self._music_editor:
            await self._music_editor.close()
        if self._assembly:
            await self._assembly.close()
        if self._content_manager:
            await self._content_manager.close()
        if self._placeholder_gen:
            await self._placeholder_gen.close()
        if self._multimodal:
            await self._multimodal.close()

        logger.info("video_editor_agent.closed")

    def _setup_project_dir(self, brief: TrailerBrief) -> Path:
        """Create a project directory for this trailer and update service paths.

        Directory format: output/YYYY-MM-DD_HH-MM_sanitized-title/
        Subdirs: music/, clips/

        Args:
            brief: The trailer brief to derive the directory name from.

        Returns:
            Path to the project directory.
        """
        # Sanitize title for filesystem
        safe_title = re.sub(r'[^\w\s-]', '', brief.title.lower())
        safe_title = re.sub(r'[\s_]+', '-', safe_title)
        safe_title = safe_title[:40].strip('-')  # Limit length

        # Create directory name with date and time (unique per run)
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
        project_name = f"{timestamp}_{safe_title}" if safe_title else timestamp

        # Create project directory
        project_dir = Path("./output") / project_name
        project_dir.mkdir(parents=True, exist_ok=True)

        # Create subdirectories
        music_dir = project_dir / "music"
        clips_dir = project_dir / "clips"
        music_dir.mkdir(exist_ok=True)
        clips_dir.mkdir(exist_ok=True)

        # Update service output directories
        if self._music_gen:
            self._music_gen.output_dir = music_dir
        if self._music_editor:
            self._music_editor.output_dir = music_dir
        if self._placeholder_gen:
            self._placeholder_gen.output_dir = clips_dir

        # Update brief output path if it's the default (normalize for comparison)
        default_paths = ["./output/trailer.mp4", "output/trailer.mp4"]
        if brief.output_path in default_paths or Path(brief.output_path).name == "trailer.mp4":
            brief.output_path = str(project_dir / "trailer.mp4")

        logger.info(
            "video_editor_agent.project_dir_created",
            project_dir=str(project_dir),
            music_dir=str(music_dir),
            clips_dir=str(clips_dir),
        )

        return project_dir

    def _create_tool_registry(self) -> ToolRegistry:
        """Create and populate the tool registry."""
        registry = ToolRegistry()

        # Music generation & analysis tools
        registry.register(GenerateMusicTool(self._music_gen, backend_name=self._music_backend))
        registry.register(CheckMusicServiceTool(self._music_gen, backend_name=self._music_backend))
        registry.register(AnalyzeMusicTool(self._music_analysis))
        registry.register(GetCutPointsTool(self._music_analysis))
        registry.register(SyncShotsToMusicTool(self._music_analysis))
        registry.register(GetBeatTimesTool(self._music_analysis))
        registry.register(GetPhraseBoundariesTool(self._music_analysis))
        registry.register(DetectVocalActivityTool(self._music_analysis))
        registry.register(FindSimilarSectionsTool(self._music_analysis))
        registry.register(GetSafeCutPointsTool(self._music_analysis))
        registry.register(DetectImpactsTool(self._music_analysis))
        registry.register(DetectBuildsAndDropsTool(self._music_analysis))
        registry.register(GetDynamicsTool(self._music_analysis))
        registry.register(GetMusicalMoodTool(self._music_analysis))
        registry.register(InsertSilenceTool(self._music_editor))
        registry.register(ListMusicMoodsTool())

        # Music editing tools
        registry.register(ExtractSectionTool(self._music_editor))
        registry.register(SpliceSectionsTool(self._music_editor))
        registry.register(TimeStretchTool(self._music_editor))
        registry.register(GetCutPatternTool(self._music_analysis))
        registry.register(DetectRhythmChangesTool(self._music_analysis))

        # Dynamic/onset-based cutting tools
        registry.register(DetectOnsetsTool(self._music_analysis))
        registry.register(DetectAccentsTool(self._music_analysis))
        registry.register(GetDynamicCutPointsTool(self._music_analysis))

        # Unified cut tool (primary tool for shot timing)
        registry.register(GetCutsTool(self._music_analysis))

        # Sound effect tools
        registry.register(AddDroneTool(self._music_editor))

        # Audio mixing tools
        registry.register(DuckAtTool(self._music_editor))
        registry.register(LayerTracksTool(self._music_editor))
        registry.register(PrependSilenceTool(self._music_editor))

        # Assembly tools
        registry.register(AssembleTrailerTool(self._assembly))
        registry.register(GetVideoDurationTool(self._assembly))
        registry.register(GetVideoInfoTool(self._assembly))
        registry.register(TrimVideoTool(self._assembly))

        # Content Agent tools (only when Content Agent is installed)
        if self._content_manager.is_available:
            registry.register(GenerateFootageTool(self._content_manager))
            registry.register(GenerateFootageBatchTool(self._content_manager))
        registry.register(CheckContentAgentTool(self._content_manager))

        # Placeholder tools (for preview/animatic mode)
        registry.register(GeneratePlaceholderTool(self._placeholder_gen))
        registry.register(GeneratePlaceholderBatchTool(self._placeholder_gen))

        # Meta tools (registered last so they can search other tools)
        registry.register(SearchToolsTool(registry))
        registry.register(ValidatePlanTool())

        # Multimodal tools (Gemini-only - gracefully unavailable with other providers)
        registry.register(AudioListenTool(self._multimodal))
        registry.register(VideoAnalyzeClipTool(self._multimodal))
        registry.register(TrailerReviewTool(self._multimodal))
        registry.register(TrailerQualityCheckTool(self._multimodal))

        return registry

    async def create_trailer(self, brief: TrailerBrief) -> TrailerResult:
        """Create a trailer from a brief.

        This is the main entry point for trailer creation. It can either:
        1. Run autonomously using an LLM (if llm_client is provided)
        2. Run a deterministic pipeline (if no LLM)

        Args:
            brief: The trailer brief with requirements.

        Returns:
            TrailerResult with the output path and details.
        """
        # Set up project directory for this trailer
        project_dir = self._setup_project_dir(brief)

        logger.info(
            "video_editor_agent.create_trailer",
            title=brief.title,
            duration=brief.duration_seconds,
            project_dir=str(project_dir),
        )

        if self.llm_client:
            return await self._run_with_llm(brief)
        else:
            return await self._run_deterministic(brief)

    async def _run_deterministic(self, brief: TrailerBrief) -> TrailerResult:
        """Run a deterministic trailer creation pipeline.

        This is a simpler, non-LLM approach that follows a fixed workflow.
        """
        messages = []

        try:
            # Step 1: Music
            messages.append("Step 1: Preparing music...")

            if brief.music_path:
                music_path = brief.music_path
                messages.append(f"Using provided music: {music_path}")
            else:
                # Generate music
                from video_editor.models import MusicMood, MusicGenre

                mood = MusicMood(brief.music_mood) if brief.music_mood else MusicMood.EPIC
                genre = MusicGenre(brief.music_genre) if brief.music_genre else MusicGenre.CINEMATIC

                track = await self._music_gen.generate_trailer_music(
                    mood=mood,
                    genre=genre,
                    duration_seconds=brief.duration_seconds,
                    structure="build_to_climax",
                )
                music_path = track.file_path
                messages.append(f"Generated {track.duration:.1f}s music track")

            # Step 2: Analyze music
            messages.append("Step 2: Analyzing music for beat sync...")
            analysis = await self._music_analysis.analyze(music_path)
            messages.append(f"Found {len(analysis.downbeats)} downbeats at {analysis.tempo:.0f} BPM")

            # Step 3: Plan shots based on music segments
            messages.append("Step 3: Planning shots...")

            if brief.scenes:
                # Use provided scenes
                scenes = brief.scenes
            else:
                # Auto-plan based on music segments
                scenes = []
                for i, segment in enumerate(analysis.segments):
                    scenes.append({
                        "scene_id": f"scene_{i}",
                        "description": f"{segment.name.title()} section: {brief.description}",
                        "duration_seconds": segment.duration,
                        "shot_types": self._shots_for_segment(segment.name),
                    })

            messages.append(f"Planned {len(scenes)} scenes")

            # Step 4: Generate footage
            messages.append("Step 4: Generating footage...")

            from video_editor.services import SceneBrief

            scene_briefs = [
                SceneBrief(
                    scene_id=s["scene_id"],
                    description=s["description"],
                    duration_seconds=s.get("duration_seconds"),
                    shot_types=s.get("shot_types", []),
                    style=brief.style,
                )
                for s in scenes
            ]

            footage_results = await self._content_manager.generate_footage_batch(scene_briefs)

            # Collect video paths (with validation)
            video_paths = []
            for result in footage_results:
                if result.video_paths:
                    video_paths.extend(result.video_paths)

            messages.append(f"Generated {len(video_paths)} video clips")

            # Validate we have footage to assemble
            if not video_paths:
                messages.append("Error: No footage was generated")
                return TrailerResult(
                    success=False,
                    error="No footage was generated. Check Content Agent availability.",
                    messages=messages,
                )

            # Step 5: Assemble trailer
            messages.append("Step 5: Assembling trailer...")

            from video_editor.models import AssemblySpec, ClipSpec, AudioSpec, TransitionType

            # Build clip specs aligned to music
            clips = []
            current_time = 0.0

            for i, video_path in enumerate(video_paths):
                # Find nearest downbeat for transition timing
                clip_end = current_time + (brief.duration_seconds / len(video_paths))
                nearest_beat = analysis.find_nearest_cut_point(clip_end, tolerance=0.5)

                # Choose transition based on position
                if i < len(video_paths) - 1:
                    transition = TransitionType.CROSSFADE if i > 0 else TransitionType.CUT
                else:
                    transition = TransitionType.CUT

                clips.append(ClipSpec(
                    source_path=video_path,
                    transition=transition,
                    transition_duration=0.5,
                ))

                current_time = nearest_beat

            spec = AssemblySpec(
                clips=clips,
                audio=AudioSpec(
                    source_path=music_path,
                    fade_in=1.0,
                    fade_out=2.0,
                ),
                output_path=brief.output_path,
                fade_in=0.5,
                fade_out=1.0,
            )

            result = await self._assembly.assemble(spec)

            if result.success:
                messages.append(f"Trailer complete: {result.output_path}")
                return TrailerResult(
                    success=True,
                    output_path=result.output_path,
                    duration=result.duration,
                    music_path=music_path,
                    scene_count=len(scenes),
                    messages=messages,
                )
            else:
                messages.append(f"Assembly failed: {result.error}")
                return TrailerResult(
                    success=False,
                    error=result.error,
                    messages=messages,
                )

        except Exception as e:
            logger.error("video_editor_agent.error", error=str(e))
            messages.append(f"Error: {e}")
            return TrailerResult(
                success=False,
                error=str(e),
                messages=messages,
            )

    def _shots_for_segment(self, segment_name: str) -> list[str]:
        """Get recommended shot types for a music segment."""
        segment_shots = {
            "intro": ["wide", "establishing"],
            "build": ["medium", "tracking"],
            "climax": ["close_up", "action", "dynamic"],
            "outro": ["wide", "medium"],
            "resolve": ["wide", "slow"],
            "sustain": ["medium", "close_up"],
            "decline": ["wide", "slow"],
        }
        return segment_shots.get(segment_name, ["medium"])

    def _cleanup_preview_clips(self, brief: TrailerBrief) -> None:
        """Clean up placeholder clips after successful preview trailer creation.

        Deletes the clips/ subdirectory in the project folder to save space.
        Only runs in preview mode after successful assembly.
        """
        import shutil

        # Get the project directory from the output path
        output_path = Path(brief.output_path)
        project_dir = output_path.parent
        clips_dir = project_dir / "clips"

        if clips_dir.exists() and clips_dir.is_dir():
            try:
                # Count files before deletion for logging
                clip_count = len(list(clips_dir.glob("*.mp4")))

                # Delete the clips directory
                shutil.rmtree(clips_dir)

                logger.info(
                    "video_editor_agent.cleanup_preview_clips",
                    clips_dir=str(clips_dir),
                    clips_deleted=clip_count,
                )
            except Exception as e:
                # Don't fail the trailer creation if cleanup fails
                logger.warning(
                    "video_editor_agent.cleanup_failed",
                    clips_dir=str(clips_dir),
                    error=str(e),
                )

    async def _run_with_llm(self, brief: TrailerBrief) -> TrailerResult:
        """Run trailer creation with LLM reasoning.

        This allows the LLM to make creative decisions about the trailer.
        """
        # Start progress display
        self._progress.start()

        try:
            # Build initial prompt based on mode
            if brief.music_only:
                prompt = f"""Create the music for a {brief.duration_seconds}-second trailer.

Title: {brief.title}
Description: {brief.description}

Music preferences:
- Mood: {brief.music_mood or 'your choice'}
- Genre: {brief.music_genre or 'your choice'}
{f'- Use existing music: {brief.music_path}' if brief.music_path else ''}

**MODE: Music Only** - Focus on music generation and editing. Do NOT generate footage or assemble video.

Please:
1. Generate longer music (90-120s) for editing flexibility
2. Analyze the music structure (beats, energy, segments)
3. Edit/splice the best sections to create a {brief.duration_seconds}s track with good dramatic arc
4. Report the final music file path

Explain your creative decisions as you go."""
            elif brief.preview_mode:
                # Extract project directory from output path
                project_dir = Path(brief.output_path).parent

                prompt = f"""Create a {brief.duration_seconds}-second trailer PREVIEW (animatic).

**PROJECT DIRECTORY: {project_dir}/**
Final trailer: **{brief.output_path}**

**Title:** {brief.title}
**Description:** {brief.description}

{f'''**MUSIC PROVIDED: {brief.music_path}**
DO NOT generate new music.
''' if brief.music_path else f'''**Music:** {brief.music_mood or 'epic'} / {brief.music_genre or 'cinematic'}
'''}
**MODE:** Preview/Animatic (placeholder clips with labels)

---

## ⚠️ REQUIRED: Follow These Phases

### PHASE 1: ANALYZE
{f'Analyze {brief.music_path}:' if brief.music_path else 'Generate 90-120s music (read the description to decide instrumental vs. vocals — use vocals for pop/punk/rock/hip-hop styles or when the brief references vocal artists), then analyze:'}
- `music_analyze` → tempo, structure
- `music_detect_builds` → find builds and drops
- `music_detect_impacts` → find hit points
- `music_get_phrases` → phrase boundaries

### PHASE 2: PLAN (Write this out BEFORE any clips!)

**Consider a NEEDLE DROP structure (recommended for action/thriller):**
- First 10-15s: NO music — black screens, text cards, atmospheric setup
- Then music DROPS IN hard at a key moment using `music_delay_start`
- This makes the music entrance feel powerful and cinematic
- Splice music to ~{int(brief.duration_seconds * 0.8)}s, then delay start by ~{int(brief.duration_seconds * 0.2)}s

**Calculate how much music you need:**
- Target: {brief.duration_seconds}s
- Minimum acceptable: {int(brief.duration_seconds * 0.9)}s (90% of target)
- Maximum acceptable: {int(brief.duration_seconds * 1.1)}s (110% of target)
- You MUST select sections that total within this range!

After analysis, write your complete plan:

```
## MY CREATIVE PLAN

### Creative Vision
- Emotional arc: [describe the journey]
- Visual motifs: [what recurring imagery?]

### Music Edit Plan

**APPROACH 1: "Find the Drop" (SIMPLEST - often best!)**
1. Use `music_detect_builds` to find the biggest DROP
2. That drop = your TITLE CARD moment
3. Work BACKWARDS: find ~{brief.duration_seconds}s of music LEADING UP to the drop
4. Extract that section - it naturally builds to your climax!

Example: Drop at 2:15 → use 1:15-2:15 (60s ending on drop) → title card hits on drop

**APPROACH 2: One Continuous Section**
- Find any {int(brief.duration_seconds * 0.9)}-{int(brief.duration_seconds * 1.1)}s section
- No splicing needed = cleanest sound

**APPROACH 2: Act-Based Structure (for more complex trailers)**
Each music section = one trailer ACT, separated by SILENCE + visual interstitial:

```
ACT 1: [Quieter/instrumental section] - Setup, world-building
       Duration: ~{int(brief.duration_seconds * 0.4)}s
       Energy: QUIET or MEDIUM (check with music_get_dynamics)

[INTERSTITIAL - BOTH audio AND visual must have SAME duration:]
  - Audio: SILENCE (0.5-2s) ← use silence_after_section in splice call!
  - Visual: BLACK or text card ("From the director of...")
  - ⚠️ DURATION MUST MATCH! (e.g., both 2.0s)

ACT 2: [Higher energy/vocals section] - Action, climax, title
       Duration: ~{int(brief.duration_seconds * 0.6)}s
       Energy: LOUD (must be MORE intense than Act 1!)
```

🚨 **THREE CRITICAL REQUIREMENTS:**

**1. SILENCE DURATION = INTERSTITIAL CLIP DURATION (exactly!)**
```python
# 🎯 BEST: Include silence in the splice call itself!
music_splice_sections(
    sections=[
        {{"source_path": "track.mp3", "start_time": 0, "end_time": 25}},    # Act 1
        {{"source_path": "track.mp3", "start_time": 90, "end_time": 125}},  # Act 2
    ],
    silence_after_section=[{{"after_index": 0, "duration": 2.0}}]  # 2s silence after Act 1
)
# Then your black/text card MUST also be 2.0 seconds!
placeholder_generate(label="BLACK: Tension builds", duration=2.0)  # SAME duration!
```
If these don't match, music starts while text is showing (or vice versa)!

**2. THE TWO SECTIONS MUST HAVE VERY DIFFERENT ENERGY!**
- Act 1: Pick from the QUIETEST part (intro, verse, breakdown)
- Act 2: Pick from the LOUDEST part (drop, chorus with vocals, climax)
- Use `music_get_dynamics` - Act 1 from "quiet" sections, Act 2 from "loud" sections
- If you can't find contrasting sections, DON'T SPLICE - use one continuous section!

**3. RE-ANALYZE BEATS AFTER THE SPLICE!**
After splicing (with or without silence), the beat positions SHIFT. You must:
```python
# 1. Splice sections WITH silence included
music_splice_sections(
    sections=[...],
    silence_after_section=[{{"after_index": 0, "duration": 2.0}}]
)
# 2. RE-ANALYZE the final audio for beat times
music_get_beat_times(audio_path="spliced_with_silence.wav")
# 3. Use the NEW beat times for ALL clips (Act 1 AND Act 2)
```

**TIMING MUST BE SYNCHRONIZED:**
```
AUDIO: |--Act 1 music--|--SILENCE 2s--|--Act 2 music--|
VIDEO: |--Act 1 clips--|--BLACK 2s----|--Act 2 clips--|
                       ↑ EXACTLY 2s for both!

WRONG: AUDIO has 2.0s silence but VIDEO has 2.5s black clip
       → Music starts 0.5s before black ends = awkward!

RIGHT: Both silence AND black clip = exactly 2.0s
       → Music and visuals sync perfectly
```

🚨 **RULES:**
- Maximum 2-3 music sections (one per trailer act)
- Each splice point MUST have a visual interstitial (black/text card)
- Sections MUST add up to {int(brief.duration_seconds * 0.9)}-{int(brief.duration_seconds * 1.1)}s
- Energy should ESCALATE (quiet→loud, not random)
- NEVER cut mid-vocal, ONLY at phrase boundaries

**EXAMPLES:**
- BEST: One 60s continuous section ✓
- GOOD: Instrumental 25s → [BLACK 1s] → Vocals+climax 34s ✓
- BAD: 5 random pieces with no visual breaks ✗

### Shot List (use EXACT downbeat times!)

First, get downbeats: `music_get_beat_times` → [0.0, 1.951, 3.902, 5.853, ...]

| Start | End | Duration | Label | Music |
|-------|-----|----------|-------|-------|
| 0.000 | 1.951 | 1.951s | WIDE: [vivid description] | Act 1 - downbeat 1-2 |
| 1.951 | 3.902 | 1.951s | CLOSE-UP: [description] | Act 1 - downbeat 2-3 |
| 3.902 | 5.853 | 1.951s | TRACKING: [description] | Act 1 - downbeat 3-4 |
| ... | ... | ... | ... | ... |
| 25.0 | 26.5 | 1.5s | BLACK + TEXT | ⚡ SILENCE (splice) |
| ... | ... | ... | ACTION: [description] | Act 2 - HIGH ENERGY |
| ... | ... | ... | TITLE: '{brief.title}' | Act 2 - final hit |

**CRITICAL:** Start and End times come from the ACTUAL downbeat list!
Don't approximate - use the exact timestamps from `music_get_beat_times`.

### Duration Check
- Target: {brief.duration_seconds}s
- Music splice: [X]s
- Within 10% of target: ✓ or ✗ (if ✗, ADD MORE SECTIONS!)
- Shots total: [Y]s
- Shots match music: ✓
```

**Then call `validate_plan` tool to verify your math!**
If validation fails because duration is too short, GO BACK and add more music sections!

### PHASE 3: EXECUTE (only after validate_plan passes!)

**Step 1: Splice music WITH silence in ONE call**
```python
music_splice_sections(
    sections=[
        {{"source_path": "track.mp3", "start_time": 0, "end_time": 25}},    # Act 1
        {{"source_path": "track.mp3", "start_time": 90, "end_time": 125}},  # Act 2
    ],
    silence_after_section=[{{"after_index": 0, "duration": 2.0}}],  # 2s silence after Act 1
    crossfade_duration=0  # HARD CUTS, no crossfade
)
```
- Sections are joined with HARD CUTS (no fade)
- Silence is automatically inserted as HARD CUT (no fade in/out)
- Note the silence duration - your interstitial clip MUST match!

**Step 2: Get beat times from the FINAL spliced audio**
```python
music_get_beat_times(audio_path="spliced_with_silence.wav", beat_type="downbeats")
```
The silence shifts all Act 2 beats - you MUST use the new timestamps!

If Act 2 cuts feel off-beat, try `phase_offset=2` on the beat analysis.

**Step 3: Generate clips with EXACT timing**
- Use beat times from step 2 for ALL clips (Act 1 AND Act 2)
- **INTERSTITIAL CLIP DURATION = SILENCE DURATION (exactly!)**
  ```python
  # If silence was 2.0s:
  placeholder_generate(label="BLACK: Tension", duration=2.0)  # Must be 2.0s!
  ```
- Verify: Act 1 clips + interstitial + Act 2 clips = total music duration
- Assemble to {brief.output_path} using the **spliced audio**

**⚠️ COMMON MISTAKES:**
- Creating black clip without adding silence to audio → music keeps playing!
- Silence duration ≠ interstitial clip duration → music/video out of sync
- Not re-analyzing beats after splice → Act 2 cuts off-beat
- Using fade_duration > 0 → causes music to fade during interstitial (use 0!)

---

## SHOT LABELS - Be Creative!

❌ NEVER: "Action Shot 1", "Scene 3", "Additional Action 5"
✅ ALWAYS: Vivid, visual descriptions

Examples:
- "WIDE: Storm clouds gather over ruined cityscape"
- "CLOSE-UP: Single tear rolls down hero's cheek"
- "TRACKING: Motorcycle weaves through neon-lit traffic"
- "SLOW-MO: Bullet casings fall in golden light"
- "BLACK: [1.5s breath before the storm]"
- "TITLE: '{brief.title}' erupts from darkness"

Every label should paint a picture you can see in your mind.

## ⏱️ MINIMUM DURATIONS (Text Must Be Readable!)

| Element | Minimum | At 120 BPM |
|---------|---------|------------|
| Title card | 2-3s | 4-6 beats (2+ downbeats) |
| Text ("Trust no one") | 2-3s | 4-6 beats (2+ downbeats) |
| "Coming Soon" | 2-3s | 4-6 beats (2+ downbeats) |
| Black/silence | 1-2s | 2-4 beats (1 downbeat) |
| Quick action | 0.5-1s | 1-2 beats |

**If it has words, give it 2+ seconds!** Text for 0.5s can't be read.

---

## ⚠️ PREVIEW MODE: ONE PASS ONLY

This is a PREVIEW with placeholder clips — NOT final footage. Do NOT iterate or rebuild:

1. Assemble the trailer ONCE based on your plan
2. Run `trailer_qa_check` ONCE to verify basic structure (duration, clip count)
3. **Declare success immediately after QA passes** — do NOT run `trailer_review`, do NOT rebuild with more clips, do NOT create v2/v3 versions
4. Minor QA feedback about visual quality is EXPECTED (these are colored placeholders!) — ignore it

The purpose of a preview is to validate the **music edit, pacing, and structure** — not to perfect the visuals.

---

Now begin with Phase 1 (analysis), then write your complete plan before generating any clips."""
            else:
                # Extract project directory from output path
                project_dir = Path(brief.output_path).parent

                prompt = f"""Create a {brief.duration_seconds}-second trailer.

**PROJECT DIRECTORY: {project_dir}/**
All output files (music, clips, final trailer) will be saved here.
Final trailer must be saved to: **{brief.output_path}**

Title: {brief.title}
Description: {brief.description}

{f'''**MUSIC PROVIDED: {brief.music_path}**
DO NOT generate new music. Use this track directly.
''' if brief.music_path else f'''Music preferences:
- Mood: {brief.music_mood or 'your choice'}
- Genre: {brief.music_genre or 'your choice'}
'''}
Style: {brief.style or 'cinematic'}

Please:
{f'''1. Analyze the provided music: {brief.music_path}
2. If needed, extract/splice to fit {brief.duration_seconds}s''' if brief.music_path else '''1. Generate longer music (90-120s) for editing flexibility
2. Analyze and splice the best sections'''}
3. Use `music_get_beat_times` on final audio for EXACT beat timestamps
4. Plan shots synced to those exact beats
5. Generate the footage
6. Assemble the final trailer to **{brief.output_path}**

Explain your creative decisions as you go."""

            messages = [
                {"role": "user", "content": prompt},
            ]

            # Run conversation loop
            # 50 turns allows for: music generation + analysis + editing,
            # placeholder/footage generation (potentially many clips), and assembly
            max_turns = 50
            for turn in range(max_turns):
                self._progress.set_action("Thinking...")

                # Get LLM response with duration-aware system prompt
                response = self.llm_client.generate(
                    system_prompt=get_system_prompt(brief.duration_seconds),
                    messages=messages,
                    tools=self._tools.get_all_definitions(),
                    model=self._model,
                    max_tokens=8192,
                )

                # Process text blocks (thinking)
                for block in response.content:
                    if block.get("type") == "text":
                        text = block.get("text", "")
                        if text.strip():
                            self._progress.log_thinking(text)

                # Check for end of turn
                if response.stop_reason == "end_turn":
                    final_text = response.get_text()
                    output_path = brief.output_path

                    self._progress.stop()

                    # Check for various success indicators
                    text_lower = final_text.lower()
                    success_indicators = [
                        "trailer complete" in text_lower,
                        "preview complete" in text_lower,
                        "✅" in final_text and "complete" in text_lower,
                        "successfully" in text_lower and ("created" in text_lower or "assembled" in text_lower),
                        # Gemini-style completions
                        "have completed" in text_lower and "trailer" in text_lower,
                        "completed the" in text_lower and ("trailer" in text_lower or "preview" in text_lower),
                        "trailer is now ready" in text_lower,
                        "ready for review" in text_lower,
                        # Check if output file is mentioned as complete
                        "trailer.mp4" in text_lower and ("complete" in text_lower or "ready" in text_lower or "final" in text_lower),
                    ]

                    if any(success_indicators):
                        # Clean up placeholder clips in preview mode
                        if brief.preview_mode:
                            self._cleanup_preview_clips(brief)

                        # Get actual duration from output file
                        duration = 0.0
                        try:
                            if Path(output_path).exists():
                                duration = await self._assembly.get_video_duration(output_path)
                        except Exception:
                            pass

                        return TrailerResult(
                            success=True,
                            output_path=output_path,
                            duration=duration,
                            messages=[final_text],
                        )
                    else:
                        return TrailerResult(
                            success=False,
                            error="Trailer creation did not complete",
                            messages=[final_text],
                        )

                # Handle tool use
                if response.stop_reason == "tool_use":
                    # Filter out empty text blocks from assistant content
                    filtered_content = [
                        block for block in response.content
                        if block.get("type") != "text" or (block.get("text", "").strip())
                    ]
                    # Ensure we have content (at minimum the tool_use blocks)
                    if not filtered_content:
                        filtered_content = response.content

                    assistant_message = {"role": "assistant", "content": filtered_content}
                    # Preserve raw provider content for Gemini thought signatures
                    if hasattr(response, '_raw_content') and response._raw_content:
                        assistant_message["_gemini_content"] = response._raw_content
                    messages.append(assistant_message)

                    tool_results = []
                    for block in response.content:
                        if block.get("type") == "tool_use":
                            tool_name = block["name"]
                            tool_input = block["input"]

                            # Log tool call
                            self._progress.log_tool_call(tool_name, tool_input)
                            if tool_name in ("music_generate", "music_check_available"):
                                self._progress.set_action(f"Running {tool_name} ({self._music_backend})...")
                            else:
                                self._progress.set_action(f"Running {tool_name}...")

                            # Execute tool
                            result = await self._tools.execute(tool_name, tool_input)

                            # Log result
                            self._progress.log_tool_result(tool_name, result if isinstance(result, dict) else {"result": result})

                            # Ensure content is never empty (API requirement)
                            result_str = str(result) if result else "Tool completed with no output"
                            if not result_str.strip():
                                result_str = "Tool completed successfully"

                            tool_results.append({
                                "type": "tool_result",
                                "tool_use_id": block["id"],
                                "name": tool_name,  # Include name for Gemini compatibility
                                "content": result_str,
                            })

                    messages.append({"role": "user", "content": tool_results})

            self._progress.stop()
            return TrailerResult(
                success=False,
                error=f"Exceeded maximum turns ({max_turns})",
            )

        except Exception as e:
            self._progress.log_error(str(e))
            self._progress.stop()
            raise

    @property
    def tools(self) -> ToolRegistry:
        """Get the tool registry."""
        if not self._tools:
            raise RuntimeError("Agent not connected. Call connect() first.")
        return self._tools

    def get_system_prompt(self, duration_seconds: int = 30) -> str:
        """Get the system prompt for LLM mode.

        Args:
            duration_seconds: Target trailer duration (default 30)

        Returns:
            System prompt with duration-specific guidance
        """
        return get_system_prompt(duration_seconds)


# Add to end of file - agent decision logging
import json
from datetime import datetime

def save_agent_log(output_dir: str, decisions: dict):
    """Save agent decisions to a JSON file for debugging."""
    log_path = f"{output_dir}/agent_decisions.json"
    with open(log_path, "w") as f:
        json.dump({
            "timestamp": datetime.now().isoformat(),
            "decisions": decisions
        }, f, indent=2)
    return log_path
