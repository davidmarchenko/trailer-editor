"""Tools for the Video Editor Agent.

All tools follow best practices from Anthropic's agent guidelines:
- Namespaced with category prefixes (music_, video_, footage_)
- Category and tags for tool search
- Actionable error messages with hints
- Response format control where applicable

Tool naming convention:
- music_* : Music generation and analysis tools
- video_* : Video assembly and manipulation tools
- footage_* : Content Agent coordination tools
- search_tools : Meta-tool for finding tools by capability
"""

from .base import BaseTool, ToolRegistry, ToolDefinition, ToolCategory
from .music_tools import (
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
    AddRiserTool,
    GetCutPatternTool,
    DetectRhythmChangesTool,
    # Dynamic/Onset-based cutting
    DetectOnsetsTool,
    DetectAccentsTool,
    GetDynamicCutPointsTool,
    # Unified cut tool (consolidates pattern/dynamic/safe)
    GetCutsTool,
    # Sound Effects
    AddHitTool,
    AddWhooshTool,
    AddSuckbackTool,
    AddDroneTool,
    # Audio Mixing
    MixSfxTool,
    DuckAtTool,
    LayerTracksTool,
    PrependSilenceTool,
    CreateSfxBedTool,
)
from .assembly_tools import (
    AssembleTrailerTool,
    GetVideoDurationTool,
    GetVideoInfoTool,
    TrimVideoTool,
)
from .content_agent_tools import (
    GenerateFootageTool,
    GenerateFootageBatchTool,
    CheckContentAgentTool,
)
from .meta_tools import SearchToolsTool, ValidatePlanTool
from .placeholder_tools import (
    GeneratePlaceholderTool,
    GeneratePlaceholderBatchTool,
)
from .multimodal_tools import (
    AudioListenTool,
    VideoAnalyzeClipTool,
    TrailerReviewTool,
    TrailerQualityCheckTool,
)

__all__ = [
    # Base
    "BaseTool",
    "ToolRegistry",
    "ToolDefinition",
    "ToolCategory",
    # Music Tools (music_*)
    "GenerateMusicTool",
    "CheckMusicServiceTool",
    "AnalyzeMusicTool",
    "GetCutPointsTool",
    "SyncShotsToMusicTool",
    "GetBeatTimesTool",
    "GetPhraseBoundariesTool",
    "DetectVocalActivityTool",
    "FindSimilarSectionsTool",
    "GetSafeCutPointsTool",
    "DetectImpactsTool",
    "DetectBuildsAndDropsTool",
    "GetDynamicsTool",
    "GetMusicalMoodTool",
    "InsertSilenceTool",
    "ListMusicMoodsTool",
    "ExtractSectionTool",
    "SpliceSectionsTool",
    "TimeStretchTool",
    "AddRiserTool",
    "GetCutPatternTool",
    "DetectRhythmChangesTool",
    # Dynamic/Onset-based cutting
    "DetectOnsetsTool",
    "DetectAccentsTool",
    "GetDynamicCutPointsTool",
    # Unified cut tool (consolidates pattern/dynamic/safe)
    "GetCutsTool",
    # Sound Effects (sfx_*)
    "AddHitTool",
    "AddWhooshTool",
    "AddSuckbackTool",
    "AddDroneTool",
    # Audio Mixing (music_mix_*, music_duck_*, music_layer_*)
    "MixSfxTool",
    "DuckAtTool",
    "LayerTracksTool",
    "PrependSilenceTool",
    "CreateSfxBedTool",
    # Video/Assembly Tools (video_*)
    "AssembleTrailerTool",
    "GetVideoDurationTool",
    "GetVideoInfoTool",
    "TrimVideoTool",
    # Footage/Content Agent Tools (footage_*)
    "GenerateFootageTool",
    "GenerateFootageBatchTool",
    "CheckContentAgentTool",
    # Meta Tools
    "SearchToolsTool",
    "ValidatePlanTool",
    # Placeholder Tools
    "GeneratePlaceholderTool",
    "GeneratePlaceholderBatchTool",
    # Multimodal Tools (Gemini-only)
    "AudioListenTool",
    "VideoAnalyzeClipTool",
    "TrailerReviewTool",
    "TrailerQualityCheckTool",
]
