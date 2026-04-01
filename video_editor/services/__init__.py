"""Service layer for the Video Editor Agent."""

from .music_generation_service import (
    MusicGenerationService,
    FalMusicGenerationService,
    AceStepMusicGenerationService,
    FallbackMusicGenerationService,
    MockMusicGenerationService,
    MusicGenerationError,
)
from .music_analysis_service import (
    MusicAnalysisService,
    MockMusicAnalysisService,
    MusicAnalysisError,
    EssentiaMusicAnalyzer,
    LibrosaMusicAnalyzer,
)
from .assembly_service import (
    AssemblyService,
    MockAssemblyService,
    AssemblyError,
    FFmpegNotFoundError,
)
from .content_agent_manager import (
    ContentAgentManager,
    MockContentAgentManager,
    SceneBrief,
    GeneratedFootage,
    AgentStatus,
)
from .audio_mixer import (
    AudioMixer,
    AudioTrack,
    AudioEffect,
    AudioEffectType,
    MixSpec,
    SoundEffect,
    VolumePoint,
)
from .color_clip_generator import (
    ColorClipGenerator,
    ColorClip,
    TRAILER_PALETTES,
    get_palette_for_mood,
)
from .music_editor import (
    MusicEditor,
    AudioSection,
    SpliceSpec,
)
from .observability import (
    setup_logging,
    get_logger,
    PipelineLogger,
    log_progress,
)
from .multimodal_service import (
    GeminiMultimodalService,
    AudioAnalysisResult,
    VideoAnalysisResult,
    TrailerReviewResult,
    QualityCheckResult,
)

__all__ = [
    # Music Generation
    "MusicGenerationService",
    "FalMusicGenerationService",
    "AceStepMusicGenerationService",
    "FallbackMusicGenerationService",
    "MockMusicGenerationService",
    "MusicGenerationError",
    # Music Analysis
    "MusicAnalysisService",
    "MockMusicAnalysisService",
    "MusicAnalysisError",
    "EssentiaMusicAnalyzer",
    "LibrosaMusicAnalyzer",
    # Assembly
    "AssemblyService",
    "MockAssemblyService",
    "AssemblyError",
    "FFmpegNotFoundError",
    # Content Agent
    "ContentAgentManager",
    "MockContentAgentManager",
    "SceneBrief",
    "GeneratedFootage",
    "AgentStatus",
    # Audio Mixer
    "AudioMixer",
    "AudioTrack",
    "AudioEffect",
    "AudioEffectType",
    "MixSpec",
    "SoundEffect",
    "VolumePoint",
    # Color Clips
    "ColorClipGenerator",
    "ColorClip",
    "TRAILER_PALETTES",
    "get_palette_for_mood",
    # Music Editor
    "MusicEditor",
    "AudioSection",
    "SpliceSpec",
    # Observability
    "setup_logging",
    "get_logger",
    "PipelineLogger",
    "log_progress",
    # Multimodal (Gemini)
    "GeminiMultimodalService",
    "AudioAnalysisResult",
    "VideoAnalysisResult",
    "TrailerReviewResult",
    "QualityCheckResult",
]
