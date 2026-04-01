"""Music generation and analysis tools for the Video Editor Agent.

These tools enable the agent to:
- Generate music using configured backend (ElevenLabs, FAL, or ACE-Step)
- Check music service health
- Analyze music for tempo, beats, and structure
- Find optimal cut points for video editing

All tools follow best practices:
- Namespaced with 'music_' prefix
- Category and tags for tool search
- Actionable error messages with hints
- Response format control where applicable
"""

from typing import Optional

import structlog

from video_editor.tools.base import BaseTool, ToolCategory
from video_editor.services.music_generation_service import (
    MusicGenerationService,
    MusicGenerationError,
)
from video_editor.services.music_analysis_service import (
    MusicAnalysisService,
    MusicAnalysisError,
)
from video_editor.services.music_editor import (
    MusicEditor,
    AudioSection,
    SpliceSpec,
)
from video_editor.models.music import (
    MusicGenerationRequest,
    MusicMood,
    MusicGenre,
    CompositionSection,
)

logger = structlog.get_logger(__name__)


class GenerateMusicTool(BaseTool):
    """Generate music for a trailer or video."""

    def __init__(self, music_service: MusicGenerationService, backend_name: str = "elevenlabs"):
        self._service = music_service
        self._backend_name = backend_name

    @property
    def name(self) -> str:
        return "music_generate"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["generate", "create", self._backend_name, "audio", "soundtrack", "trailer"]

    @property
    def description(self) -> str:
        base = f"""Generate music for a trailer or video (backend: {self._backend_name}).

Use this tool to create a custom music track with specific mood, genre, and duration.

**Instrumental vs. Vocals decision:**
- Use force_instrumental=true (default) for: cinematic, orchestral, ambient, classical, or when the brief doesn't mention a specific music style
- Use force_instrumental=false WITH lyrics for: pop, punk, rock, hip_hop, or when the brief references artists/songs known for vocals (e.g. "like Baby Driver", "pop-punk vibe", "hip-hop trailer")
- When in doubt, match the user's intent — if they describe a music *style* with vocals, generate vocals

Available moods: epic, tense, melancholic, uplifting, mysterious, action, romantic, dark, hopeful, ethereal
Available genres: cinematic, orchestral, electronic, ambient, rock, hip_hop, pop, classical, hybrid

**Writing good prompts:** Use comma-separated tags, NOT sentences. ALWAYS include "trailer" or "cinematic" context — you're making trailer music, not a standalone song. Include:
- Trailer framing: "cinematic trailer music", "trailer energy", "building intensity" (ALWAYS include this!)
- Genre/style: "cinematic rock", "orchestral trailer", "dark electronic"
- Instruments: "electric guitar riffs, powerful drums, bass guitar", "full orchestra, brass section, timpani"
- Energy: "building to climax", "driving rhythm", "slow burn to explosive"
- Production: "stadium production", "wide reverb", "cinematic mix"
- Mood: "powerful, aggressive", "hopeful, soaring", "dark, menacing"

GOOD: "cinematic orchestral trailer music, full orchestra, brass fanfare, timpani, epic, building intensity, wide reverb"
GOOD: "cinematic rock, electric guitar riffs, powerful drums, bass guitar, trailer energy, building intensity, stadium production"
BAD: "pop punk rock, 160 bpm, rebellious male vocals, aggressive and uplifting" (sounds like an anime intro, not a trailer)
BAD: "Create an action movie trailer song that sounds like Baby Driver" (too narrative, not tag-style)

The tool returns a track_id and file_path. Use music_analyze next to get beat/tempo info."""

        if self._backend_name == "ace_step":
            base += """

ACE-Step specific parameters:
- bpm: Set exact tempo (e.g. 120). Omit to let the model decide.
- key_scale: Set musical key (e.g. "C major", "A minor"). Omit to let the model decide.
- inference_steps: Quality vs speed trade-off (default 8, higher = better but slower).
- seed: For reproducible results. Use -1 for random (default).
- lyrics: Provide lyrics text for vocal tracks. Requires force_instrumental=false.
- language: Language for lyrics (default "en"). Set when lyrics are provided.
- Minimum duration is 10 seconds.

**Generating vocals:** Set force_instrumental=false and provide lyrics. Write short, punchy lyrics that fit the trailer mood — think chorus hooks, not full songs. Keep it under 4096 chars."""

        return base

    @property
    def input_schema(self) -> dict:
        schema = {
            "type": "object",
            "properties": {
                "prompt": {
                    "type": "string",
                    "description": "Text description of the desired music. Use this OR mood+genre, not both.",
                },
                "mood": {
                    "type": "string",
                    "enum": [m.value for m in MusicMood],
                    "description": "Emotional tone of the music.",
                },
                "genre": {
                    "type": "string",
                    "enum": [g.value for g in MusicGenre],
                    "description": "Musical genre.",
                },
                "duration_seconds": {
                    "type": "integer",
                    "minimum": 3,
                    "maximum": 600,
                    "default": 30,
                    "description": "Duration in seconds. Default 30 for trailers.",
                },
                "structure": {
                    "type": "string",
                    "enum": ["build_to_climax", "constant_energy", "bookend", "custom"],
                    "default": "build_to_climax",
                    "description": "Energy structure preset. 'build_to_climax' is best for trailers.",
                },
            },
            "required": [],
        }

        if self._backend_name == "ace_step":
            schema["properties"]["bpm"] = {
                "type": "integer",
                "minimum": 40,
                "maximum": 300,
                "description": "Tempo in beats per minute. Omit to let the model decide.",
            }
            schema["properties"]["key_scale"] = {
                "type": "string",
                "description": "Musical key, e.g. 'C major', 'A minor'. Omit to let the model decide.",
            }
            schema["properties"]["inference_steps"] = {
                "type": "integer",
                "minimum": 1,
                "maximum": 100,
                "default": 8,
                "description": "Quality vs speed (default 8). Higher = better quality but slower.",
            }
            schema["properties"]["seed"] = {
                "type": "integer",
                "default": -1,
                "description": "Random seed for reproducibility. -1 = random.",
            }
            schema["properties"]["lyrics"] = {
                "type": "string",
                "description": "Lyrics for vocal generation. Set force_instrumental=false to use. Max 4096 chars.",
            }
            schema["properties"]["language"] = {
                "type": "string",
                "default": "en",
                "description": "Language for lyrics (e.g. 'en', 'es', 'fr'). Default: English.",
            }
            schema["properties"]["force_instrumental"] = {
                "type": "boolean",
                "default": True,
                "description": "Set to false to generate vocals with lyrics.",
            }

        return schema

    async def execute(
        self,
        prompt: Optional[str] = None,
        mood: Optional[str] = None,
        genre: Optional[str] = None,
        duration_seconds: int = 30,
        structure: str = "build_to_climax",
        bpm: Optional[int] = None,
        key_scale: Optional[str] = None,
        inference_steps: Optional[int] = None,
        seed: Optional[int] = None,
        lyrics: Optional[str] = None,
        language: str = "en",
        force_instrumental: bool = True,
    ) -> dict:
        """Generate music and return track info."""
        try:
            # Parse mood and genre enums
            mood_enum = MusicMood(mood) if mood else MusicMood.EPIC
            genre_enum = MusicGenre(genre) if genre else MusicGenre.CINEMATIC

            if prompt:
                # Use prompt mode
                request = MusicGenerationRequest(
                    prompt=prompt,
                    duration_ms=duration_seconds * 1000,
                    mood=mood_enum,
                    genre=genre_enum,
                    force_instrumental=force_instrumental,
                    bpm=bpm,
                    key_scale=key_scale,
                    inference_steps=inference_steps,
                    seed=seed,
                    lyrics=lyrics,
                    language=language,
                )
                track = await self._service.generate(request)
            else:
                # Use structured mode
                track = await self._service.generate_trailer_music(
                    mood=mood_enum,
                    genre=genre_enum,
                    duration_seconds=duration_seconds,
                    structure=structure,
                )

            logger.info(
                "generate_music.success",
                track_id=track.track_id,
                duration=track.duration,
            )

            result = {
                "success": True,
                "track_id": track.track_id,
                "file_path": track.file_path,
                "duration_seconds": track.duration,
                "mood": track.mood.value if track.mood else None,
                "genre": track.genre.value if track.genre else None,
                "message": f"Generated {track.duration:.1f}s music track. Use analyze_music to get beat/tempo info.",
            }
            if track.backend_used:
                result["backend_used"] = track.backend_used
            if hasattr(self._service, 'last_fallback_log') and self._service.last_fallback_log:
                result["fallback_log"] = self._service.last_fallback_log
                result["message"] = (
                    f"Generated {track.duration:.1f}s music track "
                    f"(via {track.backend_used}, after {len(self._service.last_fallback_log)} fallback(s)). "
                    f"Use analyze_music to get beat/tempo info."
                )
            return result

        except MusicGenerationError as e:
            logger.error("music_generate.failed", error=str(e))
            return {
                "success": False,
                "error": str(e),
                "hint": f"Check that the music backend ({self._backend_name}) is configured correctly. Try using mood+genre instead of prompt, or vice versa.",
            }
        except Exception as e:
            logger.error("music_generate.unexpected_error", error=str(e))
            return {
                "success": False,
                "error": f"Unexpected error: {e}",
                "hint": "Use music_list_options to see available moods and genres.",
            }


class CheckMusicServiceTool(BaseTool):
    """Check if the music generation service is available."""

    def __init__(self, music_service, backend_name: str = "elevenlabs"):
        self._service = music_service
        self._backend_name = backend_name

    @property
    def name(self) -> str:
        return "music_check_available"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["check", "status", "available", "health", self._backend_name]

    @property
    def description(self) -> str:
        return f"""Check if the music generation service ({self._backend_name}) is available.

Returns availability status and backend info.
Run this before music_generate to verify the service is ready (especially useful for
self-hosted backends like ACE-Step that may have cold-start delays)."""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {},
            "required": [],
        }

    async def execute(self, **kwargs) -> dict:
        try:
            result = await self._service.health_check()
            available = result.get("available", False)
            return {
                **result,
                "message": (
                    f"Music service ({self._backend_name}) is available"
                    if available
                    else f"Music service ({self._backend_name}) is not available"
                ),
            }
        except Exception as e:
            return {
                "available": False,
                "backend": self._backend_name,
                "error": str(e),
                "message": f"Music service ({self._backend_name}) health check failed: {e}",
            }


class AnalyzeMusicTool(BaseTool):
    """Analyze music to extract tempo, beats, and structure."""

    def __init__(self, analysis_service: MusicAnalysisService):
        self._service = analysis_service

    @property
    def name(self) -> str:
        return "music_analyze"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["analyze", "tempo", "bpm", "beats", "downbeats", "segments", "structure", "energy"]

    @property
    def description(self) -> str:
        return """Analyze a music track to extract tempo, beats, and structure.

Returns:
- tempo_bpm: Beats per minute
- downbeats: Timestamps of strong beats (beat 1 of each measure) - BEST for video cuts
- segments: Structural sections (intro, build, climax, outro) with energy levels
- cut_points: Recommended timestamps for video edits (aligned to music)

Use response_format='concise' for just tempo/segments, 'detailed' for all downbeats."""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Path to the audio file to analyze (mp3, wav, etc.)",
                },
                "response_format": {
                    "type": "string",
                    "enum": ["concise", "detailed"],
                    "default": "concise",
                    "description": "Response detail level. 'concise' for summary, 'detailed' for all data.",
                },
            },
            "required": ["audio_path"],
        }

    async def execute(self, audio_path: str, response_format: str = "concise") -> dict:
        """Analyze music and return structural information."""
        try:
            analysis = await self._service.analyze(audio_path)

            # Summarize beats
            beat_count = len(analysis.beats)
            downbeat_count = len(analysis.downbeats)

            # Summarize segments
            segments_info = [
                {
                    "name": s.name,
                    "start": round(s.start_time, 2),
                    "end": round(s.end_time, 2),
                    "duration": round(s.duration, 2),
                    "energy": round(s.avg_energy, 2),
                }
                for s in analysis.segments
            ]

            logger.info(
                "music_analyze.success",
                duration=analysis.duration,
                tempo=analysis.tempo,
                beat_count=beat_count,
            )

            # Build response based on format
            result = {
                "success": True,
                "duration_seconds": round(analysis.duration, 2),
                "tempo_bpm": round(analysis.tempo, 1),
                "segments": segments_info,
                "backend": self._service.backend,
                "message": f"Analyzed {analysis.duration:.1f}s track at {analysis.tempo:.0f} BPM with {len(analysis.segments)} segments.",
            }

            if response_format == "detailed":
                # Include all data for detailed response
                result.update({
                    "time_signature": analysis.time_signature,
                    "key": analysis.key,
                    "beat_count": beat_count,
                    "downbeat_count": downbeat_count,
                    "all_downbeats": [round(d, 3) for d in analysis.downbeats],
                    "cut_points": [round(c, 3) for c in analysis.cut_points],
                })
            else:
                # Concise: just sample data
                result.update({
                    "downbeat_count": downbeat_count,
                    "sample_downbeats": [round(d, 3) for d in analysis.downbeats[:10]],
                    "cut_point_count": len(analysis.cut_points),
                })

            return result

        except MusicAnalysisError as e:
            logger.error("music_analyze.failed", error=str(e))
            return {
                "success": False,
                "error": str(e),
                "hint": "Ensure the audio file exists and is in a supported format (mp3, wav, flac).",
            }
        except Exception as e:
            logger.error("music_analyze.unexpected_error", error=str(e))
            return {
                "success": False,
                "error": f"Unexpected error: {e}",
                "hint": "Try installing essentia or librosa: pip install essentia or pip install librosa",
            }


class GetCutPointsTool(BaseTool):
    """Get optimal cut points for a specific time range."""

    def __init__(self, analysis_service: MusicAnalysisService):
        self._service = analysis_service

    @property
    def name(self) -> str:
        return "music_get_cut_points"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["cut", "edit", "timing", "sync", "downbeat", "transition"]

    @property
    def description(self) -> str:
        return """Get optimal video cut points within a specific time range.

Use this after music_analyze to find the best moments for video cuts within a segment.
Returns downbeats and recommended cut points in the specified range, with energy levels.

Useful when you need a cut between timestamp X and Y and want the musically optimal moment."""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Path to the audio file",
                },
                "start_time": {
                    "type": "number",
                    "description": "Start of the time range in seconds",
                },
                "end_time": {
                    "type": "number",
                    "description": "End of the time range in seconds",
                },
                "max_points": {
                    "type": "integer",
                    "default": 5,
                    "description": "Maximum number of cut points to return",
                },
            },
            "required": ["audio_path", "start_time", "end_time"],
        }

    async def execute(
        self,
        audio_path: str,
        start_time: float,
        end_time: float,
        max_points: int = 5,
    ) -> dict:
        """Get cut points in a time range."""
        try:
            analysis = await self._service.analyze(audio_path)

            # Get downbeats in range
            downbeats = analysis.get_downbeats_in_range(start_time, end_time)

            # Get all cut points in range
            cut_points = [
                c for c in analysis.cut_points if start_time <= c <= end_time
            ]

            # Sort by "goodness" - prefer downbeats, then cut points
            all_points = sorted(set(downbeats + cut_points))

            # Limit to max_points
            if len(all_points) > max_points:
                # Prefer evenly spaced points
                step = len(all_points) // max_points
                all_points = [all_points[i * step] for i in range(max_points)]

            # Get energy at each point
            points_with_energy = [
                {
                    "timestamp": round(t, 3),
                    "energy": round(analysis.get_energy_at(t), 2),
                    "is_downbeat": t in downbeats,
                }
                for t in all_points
            ]

            return {
                "success": True,
                "range": {"start": start_time, "end": end_time},
                "cut_points": points_with_energy,
                "best_cut": points_with_energy[0]["timestamp"] if points_with_energy else None,
                "message": f"Found {len(points_with_energy)} cut points in range {start_time:.1f}s - {end_time:.1f}s",
            }

        except MusicAnalysisError as e:
            return {
                "success": False,
                "error": str(e),
                "hint": "Run music_analyze first to ensure the audio file is valid.",
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Unexpected error: {e}",
                "hint": "Check that start_time < end_time and both are within the track duration.",
            }


class SyncShotsToMusicTool(BaseTool):
    """Align shot timings to music beats."""

    def __init__(self, analysis_service: MusicAnalysisService):
        self._service = analysis_service

    @property
    def name(self) -> str:
        return "music_sync_shots"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["sync", "align", "timing", "shots", "edit", "beats", "rhythm"]

    @property
    def description(self) -> str:
        return """Align shot timings to music beats for professional editing.

Given approximate shot durations, adjusts them to align with musical downbeats.
Provide either:
- shot_durations: List of approximate durations in seconds
- shot_count: Number of shots to distribute evenly

Returns adjusted timings with segment and energy info for each shot."""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Path to the audio file",
                },
                "shot_durations": {
                    "type": "array",
                    "items": {"type": "number"},
                    "description": "List of approximate shot durations in seconds",
                },
                "shot_count": {
                    "type": "integer",
                    "description": "Alternative: number of shots to distribute evenly",
                },
                "start_time": {
                    "type": "number",
                    "default": 0,
                    "description": "Start time in the music (seconds)",
                },
                "end_time": {
                    "type": "number",
                    "description": "End time in the music. Defaults to track duration.",
                },
            },
            "required": ["audio_path"],
        }

    async def execute(
        self,
        audio_path: str,
        shot_durations: Optional[list[float]] = None,
        shot_count: Optional[int] = None,
        start_time: float = 0,
        end_time: Optional[float] = None,
    ) -> dict:
        """Sync shot timings to music."""
        try:
            analysis = await self._service.analyze(audio_path)

            if end_time is None:
                end_time = analysis.duration

            total_duration = end_time - start_time

            # Get all downbeats in range
            downbeats = analysis.get_downbeats_in_range(start_time, end_time)

            if not downbeats:
                # Fallback to regular beats
                downbeats = [b.timestamp for b in analysis.get_beats_in_range(start_time, end_time)]

            if not downbeats:
                return {
                    "success": False,
                    "error": "No beats found in the specified range",
                }

            # Determine shot cut points
            if shot_durations:
                # Adjust each duration to land on a downbeat
                synced_shots = []
                current_time = start_time

                for i, duration in enumerate(shot_durations):
                    target_end = current_time + duration

                    # Find nearest downbeat to target end
                    nearest = analysis.find_nearest_cut_point(target_end, tolerance=1.0)
                    if nearest <= current_time:
                        # Can't go backwards, find next downbeat
                        future_beats = [d for d in downbeats if d > current_time]
                        nearest = future_beats[0] if future_beats else target_end

                    actual_duration = nearest - current_time

                    synced_shots.append({
                        "shot_index": i,
                        "start": round(current_time, 3),
                        "end": round(nearest, 3),
                        "original_duration": round(duration, 3),
                        "synced_duration": round(actual_duration, 3),
                        "adjustment": round(actual_duration - duration, 3),
                    })

                    current_time = nearest

            elif shot_count:
                # Distribute shots evenly across downbeats
                if len(downbeats) < shot_count:
                    # Not enough downbeats, use evenly spaced times
                    cut_times = [
                        start_time + (i * total_duration / shot_count)
                        for i in range(shot_count + 1)
                    ]
                else:
                    # Select evenly spaced downbeats
                    step = len(downbeats) // shot_count
                    cut_times = [downbeats[i * step] for i in range(shot_count)]
                    cut_times.append(end_time)

                synced_shots = []
                for i in range(shot_count):
                    synced_shots.append({
                        "shot_index": i,
                        "start": round(cut_times[i], 3),
                        "end": round(cut_times[i + 1], 3),
                        "synced_duration": round(cut_times[i + 1] - cut_times[i], 3),
                    })

            else:
                return {
                    "success": False,
                    "error": "Provide either shot_durations or shot_count",
                    "hint": "Use shot_durations=[5.0, 3.0, 4.0] for specific durations, or shot_count=4 for even distribution.",
                }

            # Add segment info for each shot
            for shot in synced_shots:
                mid_time = (shot["start"] + shot["end"]) / 2
                segment = analysis.get_segment_at(mid_time)
                shot["segment"] = segment.name if segment else "unknown"
                shot["energy"] = round(analysis.get_energy_at(mid_time), 2)

            return {
                "success": True,
                "synced_shots": synced_shots,
                "total_shots": len(synced_shots),
                "tempo_bpm": round(analysis.tempo, 1),
                "message": f"Synced {len(synced_shots)} shots to {analysis.tempo:.0f} BPM music.",
            }

        except MusicAnalysisError as e:
            return {
                "success": False,
                "error": str(e),
                "hint": "Run music_analyze first to validate the audio file.",
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Unexpected error: {e}",
                "hint": "Provide either shot_durations (list of floats) or shot_count (integer), not both.",
            }


class GetBeatTimesTool(BaseTool):
    """Get exact beat timestamps for precise video editing."""

    def __init__(self, analysis_service: MusicAnalysisService):
        self._service = analysis_service

    @property
    def name(self) -> str:
        return "music_get_beat_times"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["beats", "downbeats", "timing", "cuts", "sync", "precise"]

    @property
    def description(self) -> str:
        return """Get exact downbeat timestamps - USE THESE AS CLIP BOUNDARIES!

For rhythmic music (electronic, dance, hip-hop), cuts must land ON the downbeat.
The downbeat is the strong beat where the kick drum hits (beat 1 of each measure).

**HOW TO USE THE RESULTS:**
```
beat_times: [0.0, 1.951, 3.902, 5.853, 7.804, ...]

Clip 1: start=0.0,    end=1.951  (duration: 1.951s)
Clip 2: start=1.951,  end=3.902  (duration: 1.951s)
Clip 3: start=3.902,  end=5.853  (duration: 1.951s)
```

**IF CUTS FEEL OFF-BEAT:**
The downbeat detection might be 1-2 beats off. Use `phase_offset` to shift:
- phase_offset=0: Default (kick should be detected automatically)
- phase_offset=1: Shift forward 1 beat
- phase_offset=2: Shift forward 2 beats (common fix!)
- phase_offset=3: Shift forward 3 beats

Listen to the track - the downbeat is where you tap your foot (kick drum).
If cuts feel like they're on the snare instead of kick, try phase_offset=2.

**CRITICAL:** Use the EXACT values from this list!
- DON'T round 1.951 to 2.0
- DON'T approximate "about 2 seconds"
- The clip must START and END on actual beat times"""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Path to the audio file (use the SPLICED/EDITED version!)",
                },
                "start_time": {
                    "type": "number",
                    "default": 0,
                    "description": "Start time in seconds",
                },
                "end_time": {
                    "type": "number",
                    "description": "End time in seconds (defaults to track end)",
                },
                "beat_type": {
                    "type": "string",
                    "enum": ["downbeats", "all_beats"],
                    "default": "downbeats",
                    "description": "downbeats (strong beats, best for cuts) or all_beats",
                },
                "phase_offset": {
                    "type": "integer",
                    "enum": [0, 1, 2, 3],
                    "default": 0,
                    "description": "Shift downbeat phase by N beats. Use if cuts feel off-beat: try 1, 2, or 3.",
                },
            },
            "required": ["audio_path"],
        }

    async def execute(
        self,
        audio_path: str,
        start_time: float = 0,
        end_time: Optional[float] = None,
        beat_type: str = "downbeats",
        phase_offset: int = 0,
    ) -> dict:
        """Get exact beat timestamps."""
        try:
            analysis = await self._service.analyze(audio_path)

            if end_time is None:
                end_time = analysis.duration

            if beat_type == "downbeats":
                beats = analysis.get_downbeats_in_range(start_time, end_time)
            else:
                beats = [b.timestamp for b in analysis.get_beats_in_range(start_time, end_time)]

            # Apply phase offset if specified (shifts which beat is considered "1")
            if phase_offset > 0 and beat_type == "downbeats":
                # Get all beats to recalculate downbeats with offset
                all_beats = [b.timestamp for b in analysis.get_beats_in_range(start_time, end_time)]
                # Start from the offset position and take every 4th beat
                beats = [all_beats[i] for i in range(phase_offset, len(all_beats), 4)]
                logger.info("beat_times.phase_offset_applied", offset=phase_offset)

            # Calculate intervals between beats
            intervals = []
            for i in range(len(beats) - 1):
                intervals.append(round(beats[i + 1] - beats[i], 3))

            # Round beat times for cleaner output
            beat_times = [round(b, 3) for b in beats]

            result = {
                "success": True,
                "beat_times": beat_times,
                "beat_count": len(beat_times),
                "intervals": intervals,
                "avg_interval": round(sum(intervals) / len(intervals), 3) if intervals else 0,
                "tempo_bpm": round(analysis.tempo, 1),
                "track_duration": round(analysis.duration, 3),
                "tip": "Use consecutive beat times as clip START and END. E.g., clip1: start=beat_times[0], end=beat_times[1]",
            }

            if phase_offset > 0:
                result["phase_offset"] = phase_offset
                result["note"] = f"Downbeats shifted by {phase_offset} beats. If still off, try a different offset."

            return result

        except MusicAnalysisError as e:
            return {
                "success": False,
                "error": str(e),
                "hint": "Make sure to analyze the SPLICED audio file, not the original.",
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Unexpected error: {e}",
            }


class GetPhraseBoundariesTool(BaseTool):
    """Get musical phrase boundaries for natural cut points."""

    def __init__(self, analysis_service: MusicAnalysisService):
        self._service = analysis_service

    @property
    def name(self) -> str:
        return "music_get_phrases"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["phrases", "bars", "structure", "cuts", "natural", "boundaries"]

    @property
    def description(self) -> str:
        return """Get musical phrase boundaries - the BEST places to cut for natural-sounding edits.

Music is organized in phrases (typically 4 or 8 bars). Cutting at phrase boundaries
sounds natural; cutting mid-phrase sounds jarring and amateur.

Use this to plan your edit points BEFORE splicing or cutting the music."""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Path to audio file",
                },
                "bars_per_phrase": {
                    "type": "integer",
                    "enum": [4, 8],
                    "default": 4,
                    "description": "Bars per phrase (4 for verse/verse, 8 for longer sections)",
                },
            },
            "required": ["audio_path"],
        }

    async def execute(self, audio_path: str, bars_per_phrase: int = 4) -> dict:
        try:
            return await self._service.get_phrase_boundaries(audio_path, bars_per_phrase)
        except MusicAnalysisError as e:
            return {"success": False, "error": str(e)}


class DetectVocalActivityTool(BaseTool):
    """Detect vocal/instrumental segments to avoid cutting mid-lyric."""

    def __init__(self, analysis_service: MusicAnalysisService):
        self._service = analysis_service

    @property
    def name(self) -> str:
        return "music_detect_vocals"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["vocals", "lyrics", "singing", "instrumental", "cuts", "safe"]

    @property
    def description(self) -> str:
        return """Detect segments with vocals vs instrumental parts.

CRITICAL for avoiding awkward cuts mid-word or mid-lyric. Returns:
- Vocal segments (where singing occurs) - AVOID cutting here
- Instrumental segments - SAFE to cut
- Safe cut points (start of instrumental sections)

Always check this before cutting vocal music!"""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Path to audio file",
                },
            },
            "required": ["audio_path"],
        }

    async def execute(self, audio_path: str) -> dict:
        try:
            return await self._service.detect_vocal_activity(audio_path)
        except MusicAnalysisError as e:
            return {"success": False, "error": str(e)}


class FindSimilarSectionsTool(BaseTool):
    """Find harmonically similar sections for seamless cuts."""

    def __init__(self, analysis_service: MusicAnalysisService):
        self._service = analysis_service

    @property
    def name(self) -> str:
        return "music_find_similar"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["similar", "harmony", "chords", "seamless", "matching", "sections"]

    @property
    def description(self) -> str:
        return """Find sections of the song that sound similar (same chords/melody).

Use this to find "shortcut" points where you can jump from one part of the song
to another without a jarring transition. For example:
- Verse 1 often sounds like Verse 2
- Chorus repetitions sound the same
- Cut from time_a to time_b and the music will flow naturally!

This is how professional editors create seamless music edits."""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Path to audio file",
                },
                "min_similarity": {
                    "type": "number",
                    "default": 0.8,
                    "description": "Minimum similarity threshold (0-1). Higher = more similar.",
                },
            },
            "required": ["audio_path"],
        }

    async def execute(self, audio_path: str, min_similarity: float = 0.8) -> dict:
        try:
            return await self._service.find_similar_sections(audio_path, min_similarity)
        except MusicAnalysisError as e:
            return {"success": False, "error": str(e)}


class GetSafeCutPointsTool(BaseTool):
    """Get recommended safe cut points with quality scores."""

    def __init__(self, analysis_service: MusicAnalysisService):
        self._service = analysis_service

    @property
    def name(self) -> str:
        return "music_safe_cuts"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["safe", "cuts", "recommended", "quality", "edit", "splice"]

    @property
    def description(self) -> str:
        return """Get recommended safe cut points with quality scores.

Combines multiple analyses to score each potential cut point:
- Phrase boundaries (score boost)
- Vocal detection (score boost for instrumental sections)
- Energy levels

Returns cut points sorted by quality score. Higher score = cleaner edit.
Use score >= 0.8 for professional-quality cuts."""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Path to audio file",
                },
            },
            "required": ["audio_path"],
        }

    async def execute(self, audio_path: str) -> dict:
        try:
            return await self._service.get_safe_cut_points(audio_path)
        except MusicAnalysisError as e:
            return {"success": False, "error": str(e)}


class DetectImpactsTool(BaseTool):
    """Detect percussive impacts (hits, booms, stingers) for sync points."""

    def __init__(self, analysis_service: MusicAnalysisService):
        self._service = analysis_service

    @property
    def name(self) -> str:
        return "music_detect_impacts"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["impacts", "hits", "booms", "stingers", "sync", "percussive"]

    @property
    def description(self) -> str:
        return """💥 Detect percussive impacts - the big HITS in the music.

These are the key sync points for trailer editing:
- Drum hits, cymbal crashes, bass drops
- Orchestral stingers and brass hits
- Electronic impacts and risers landing

**PERFECT FOR SYNCING:**
- Title card reveals (sync title to biggest hit!)
- Big visual moments (explosions, punches)
- Scene transitions (whoosh + cut on impact)
- Action hits (sync fight choreography)

EXAMPLES:

1. **Find all impacts in the track**:
```python
music_detect_impacts(
    audio_path="/output/trailer/music/spliced_final.wav"
)
```

2. **Find impacts then plan title card placement**:
```python
# First, detect impacts
impacts = music_detect_impacts(audio_path="spliced.wav")
# Then, use the strongest impact time for your title card
# impacts["impacts"][0]["time"] → best title reveal moment
```

**OUTPUT:**
Returns timestamps of strongest impacts sorted by strength (strongest first).
Each impact includes: time, strength (0-1), and classification.

**PRO TIP:** The strongest impact is usually the best place for your title card!"""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Path to audio file",
                },
            },
            "required": ["audio_path"],
        }

    async def execute(self, audio_path: str) -> dict:
        try:
            return await self._service.detect_impacts(audio_path)
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "hint": "Ensure the audio file exists and is a valid format (wav, mp3).",
                "example": 'music_detect_impacts(audio_path="/path/to/audio.wav")',
            }


class DetectBuildsAndDropsTool(BaseTool):
    """Detect build-up sections and drops for trailer structure."""

    def __init__(self, analysis_service: MusicAnalysisService):
        self._service = analysis_service

    @property
    def name(self) -> str:
        return "music_detect_builds"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["builds", "drops", "tension", "climax", "structure", "energy"]

    @property
    def description(self) -> str:
        return """📈 Detect build-up sections and drops - THE key to professional trailer timing!

**BUILDS** are rising tension:
- Filter sweeps opening up
- Snare rolls intensifying
- Instruments layering in
- **Use for:** Montage sequences, quick cuts leading to reveal

**DROPS** are the payoff:
- The moment the bass/beat comes in
- The climax after the build
- **Use for:** Title reveals, big action moments, hero shots

EXAMPLES:

1. **Find all builds and drops**:
```python
music_detect_builds(
    audio_path="/output/trailer/music/spliced_final.wav"
)
```

2. **Structure your trailer around builds/drops**:
```python
# Detect the musical structure
result = music_detect_builds(audio_path="spliced.wav")

# Plan your trailer:
# BUILD section → rapid montage (quick cuts)
# DROP moment → TITLE CARD or BIG REVEAL
# Second BUILD → action montage
# Second DROP → "COMING SOON"
```

**OUTPUT:**
- `builds`: List of build sections with start/end times and energy curve
- `drops`: List of drop moments (exact timestamps)
- `build_to_drop_pairs`: Matched pairs showing which build leads to which drop

**THE FORMULA:**
1. Start trailer in a quiet/normal section
2. As BUILD starts → increase cut pace
3. At DROP → reveal title or biggest moment
4. Repeat for second act if longer trailer"""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Path to audio file",
                },
            },
            "required": ["audio_path"],
        }

    async def execute(self, audio_path: str) -> dict:
        try:
            return await self._service.detect_builds_and_drops(audio_path)
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "hint": "Ensure the audio file exists and is a valid format.",
                "example": 'music_detect_builds(audio_path="/path/to/audio.wav")',
            }


class GetDynamicsTool(BaseTool):
    """Get dynamic sections (quiet vs loud) for footage matching."""

    def __init__(self, analysis_service: MusicAnalysisService):
        self._service = analysis_service

    @property
    def name(self) -> str:
        return "music_get_dynamics"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["dynamics", "quiet", "loud", "intensity", "volume", "sections"]

    @property
    def description(self) -> str:
        return """Get dynamic sections - where music is quiet vs loud.

Returns sections classified as:
- QUIET: For dialogue, intimate moments, establishing shots
- MEDIUM: For transitions, story progression
- LOUD: For action, reveals, climax moments

Use this to match footage intensity to music intensity.
Quiet music + loud footage = tension/irony.
Loud music + quiet footage = feels wrong."""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Path to audio file",
                },
            },
            "required": ["audio_path"],
        }

    async def execute(self, audio_path: str) -> dict:
        try:
            return await self._service.get_dynamics(audio_path)
        except Exception as e:
            return {"success": False, "error": str(e)}


class GetMusicalMoodTool(BaseTool):
    """Analyze the mood/emotion of the music."""

    def __init__(self, analysis_service: MusicAnalysisService):
        self._service = analysis_service

    @property
    def name(self) -> str:
        return "music_get_mood"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["mood", "emotion", "feel", "tone", "atmosphere", "valence"]

    @property
    def description(self) -> str:
        return """Analyze the emotional mood of the music.

Returns:
- Primary mood (triumphant, intense, melancholic, peaceful, etc.)
- Valence (positive/negative emotion spectrum)
- Arousal (energy/intensity level)
- Recommended trailer use (what footage fits this mood)

Use this to ensure footage matches the music's emotional tone.
Mismatched mood = audience feels something is "off"."""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Path to audio file",
                },
            },
            "required": ["audio_path"],
        }

    async def execute(self, audio_path: str) -> dict:
        try:
            return await self._service.get_musical_mood(audio_path)
        except Exception as e:
            return {"success": False, "error": str(e)}


class InsertSilenceTool(BaseTool):
    """Insert dramatic silence/pause into audio."""

    def __init__(self, music_editor: MusicEditor):
        self._editor = music_editor

    @property
    def name(self) -> str:
        return "music_insert_silence"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["silence", "pause", "dramatic", "tension", "breath", "gap"]

    @property
    def description(self) -> str:
        return """🔇 Insert a dramatic silence/pause at a specific point in the audio.

**Common uses:**
- Dramatic pause before the title card reveal
- Brief silence for a text card interstitial

EXAMPLE:
```python
music_insert_silence(
    audio_path="spliced.wav",
    insert_time=25.0,  # Where to insert silence
    silence_duration=1.5,  # Duration of the pause
    fade_duration=0.1  # Small fade prevents click artifacts
)
```

**Tips:**
- Silence duration should match your visual interstitial duration
- Be intentional — every silence should serve a purpose, not just fill time
- Don't use silence to pad duration — select better music sections instead
- Consider using a quieter music section instead of full silence for "breathing room" """

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Path to source audio file",
                },
                "insert_time": {
                    "type": "number",
                    "description": "Time in seconds where to insert silence",
                },
                "silence_duration": {
                    "type": "number",
                    "default": 1.0,
                    "description": "Duration of silence in seconds (0.5-3.0 recommended)",
                },
                "fade_duration": {
                    "type": "number",
                    "default": 0,
                    "description": "Fade out/in duration (seconds). Default 0 = HARD CUT (recommended for trailers). Set > 0 for gradual fade.",
                },
            },
            "required": ["audio_path", "insert_time"],
        }

    async def execute(
        self,
        audio_path: str,
        insert_time: float,
        silence_duration: float = 1.0,
        fade_duration: float = 0,
    ) -> dict:
        try:
            # Extract part before silence
            before_path = await self._editor.extract_section(
                audio_path, 0, insert_time, fade_out=fade_duration
            )

            # Generate silence
            silence_path = await self._editor.generate_silence(silence_duration)

            # Extract part after silence
            # First get total duration
            import subprocess
            result = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration",
                 "-of", "default=noprint_wrappers=1:nokey=1", audio_path],
                capture_output=True, text=True
            )
            total_duration = float(result.stdout.strip())

            after_path = await self._editor.extract_section(
                audio_path, insert_time, total_duration, fade_in=fade_duration
            )

            # Splice together
            from video_editor.services.music_editor import SpliceSpec, AudioSection
            spec = SpliceSpec(sections=[
                AudioSection(source_path=before_path, start_time=0, end_time=insert_time),
                AudioSection(source_path=silence_path, start_time=0, end_time=silence_duration),
                AudioSection(source_path=after_path, start_time=0, end_time=total_duration - insert_time),
            ])

            output_path = await self._editor.splice(spec)

            return {
                "success": True,
                "output_path": output_path,
                "original_duration": round(total_duration, 3),
                "new_duration": round(total_duration + silence_duration, 3),
                "silence_at": round(insert_time, 3),
                "silence_duration": silence_duration,
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "hint": "Check that the audio file exists and insert_time is within the track duration.",
            }


class ListMusicMoodsTool(BaseTool):
    """List available music moods and genres."""

    @property
    def name(self) -> str:
        return "music_list_options"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["list", "options", "moods", "genres", "help", "reference"]

    @property
    def description(self) -> str:
        return "List available music moods, genres, and structure presets for music_generate."

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {},
            "required": [],
        }

    async def execute(self, **kwargs) -> dict:
        return {
            "moods": [
                {"value": m.value, "description": self._mood_description(m)}
                for m in MusicMood
            ],
            "genres": [
                {"value": g.value, "description": self._genre_description(g)}
                for g in MusicGenre
            ],
            "structures": [
                {
                    "value": "build_to_climax",
                    "description": "Starts quiet, builds intensity, peaks at climax, then resolves. Best for dramatic trailers.",
                },
                {
                    "value": "constant_energy",
                    "description": "High energy throughout. Good for action trailers.",
                },
                {
                    "value": "bookend",
                    "description": "Quiet start/end with high energy middle. Good for emotional reveals.",
                },
            ],
            "recommendation": "For trailers, use 'cinematic' or 'orchestral' genre with 'epic' or 'tense' mood and 'build_to_climax' structure.",
        }

    def _mood_description(self, mood: MusicMood) -> str:
        descriptions = {
            MusicMood.EPIC: "Grand, powerful, heroic",
            MusicMood.TENSE: "Suspenseful, anxious, edge-of-seat",
            MusicMood.MELANCHOLIC: "Sad, reflective, emotional",
            MusicMood.UPLIFTING: "Hopeful, inspiring, positive",
            MusicMood.MYSTERIOUS: "Intriguing, curious, unknown",
            MusicMood.ACTION: "Fast-paced, energetic, intense",
            MusicMood.ROMANTIC: "Warm, loving, tender",
            MusicMood.DARK: "Ominous, foreboding, sinister",
            MusicMood.HOPEFUL: "Optimistic, bright, promising",
            MusicMood.ETHEREAL: "Dreamlike, otherworldly, floating",
        }
        return descriptions.get(mood, "")

    def _genre_description(self, genre: MusicGenre) -> str:
        descriptions = {
            MusicGenre.CINEMATIC: "Film score style, versatile",
            MusicGenre.ORCHESTRAL: "Full orchestra, classical instruments",
            MusicGenre.ELECTRONIC: "Synths, electronic beats",
            MusicGenre.AMBIENT: "Atmospheric, textural",
            MusicGenre.ROCK: "Guitars, drums, powerful",
            MusicGenre.HIP_HOP: "Beats, bass, urban",
            MusicGenre.POP: "Catchy, accessible, modern",
            MusicGenre.CLASSICAL: "Traditional orchestral forms",
            MusicGenre.HYBRID: "Orchestra + electronic fusion",
        }
        return descriptions.get(genre, "")


# =============================================================================
# Music Editing Tools
# =============================================================================


class ExtractSectionTool(BaseTool):
    """Extract a section from an audio file."""

    def __init__(self, music_editor: MusicEditor):
        self._editor = music_editor

    @property
    def name(self) -> str:
        return "music_extract_section"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["extract", "cut", "trim", "section", "edit", "splice"]

    @property
    def description(self) -> str:
        return """Extract a section from a longer audio file.

Use this to pull specific time ranges from a track. For example, extract
the intro (0-10s), a build section (45-60s), or the climax (80-95s).

Combine extracted sections with music_splice_sections to create edited trailers.
Optional fade_in/fade_out create smooth transitions."""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "source_path": {
                    "type": "string",
                    "description": "Path to the source audio file",
                },
                "start_time": {
                    "type": "number",
                    "description": "Start time in seconds",
                },
                "end_time": {
                    "type": "number",
                    "description": "End time in seconds",
                },
                "fade_in": {
                    "type": "number",
                    "default": 0,
                    "description": "Fade in duration at start (seconds)",
                },
                "fade_out": {
                    "type": "number",
                    "default": 0,
                    "description": "Fade out duration at end (seconds)",
                },
            },
            "required": ["source_path", "start_time", "end_time"],
        }

    async def execute(
        self,
        source_path: str,
        start_time: float,
        end_time: float,
        fade_in: float = 0,
        fade_out: float = 0,
    ) -> dict:
        try:
            output_path = await self._editor.extract_section(
                source_path=source_path,
                start_time=start_time,
                end_time=end_time,
                fade_in=fade_in,
                fade_out=fade_out,
            )

            duration = end_time - start_time

            return {
                "success": True,
                "output_path": output_path,
                "duration_seconds": round(duration, 2),
                "source_range": {"start": start_time, "end": end_time},
                "message": f"Extracted {duration:.1f}s section from {start_time:.1f}s to {end_time:.1f}s",
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "hint": "Check that source_path exists and start_time < end_time within the track duration.",
            }


class SpliceSectionsTool(BaseTool):
    """Splice multiple audio sections together."""

    def __init__(self, music_editor: MusicEditor):
        self._editor = music_editor

    @property
    def name(self) -> str:
        return "music_splice_sections"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["splice", "combine", "join", "merge", "edit", "crossfade"]

    @property
    def description(self) -> str:
        return """Splice audio sections together - USE SPARINGLY!

⚠️ **LESS IS MORE: Maximum 2-3 splice points per trailer!**

**BEFORE SPLICING, ASK YOURSELF:**
1. Can I use ONE continuous section instead? (BEST option)
2. Do I really need multiple splices, or am I overcomplicating?

**INSERTING SILENCE BETWEEN SECTIONS:**
Use `silence_after_section` to insert silence gaps (e.g., dramatic pause before title).
Music crossfades smoothly into/out of silence (fade-out → silence → fade-in).
```
silence_after_section: [
  {after_index: 0, duration: 2.5}  // 2.5s silence after section 0
]
```

**⚠️ CRITICAL: Silence duration MUST EXACTLY MATCH your interstitial clip duration!**
- If your black screen is 1.8 seconds → silence must be 1.8 seconds
- Mismatched durations = music plays during text OR awkward timing after

**WHEN TO SPLICE (only if necessary):**
- Skip a slow intro to start with energy
- Jump from one chorus to another (similar sections)
- Cut out a long instrumental break

**WHEN NOT TO SPLICE:**
- Creating 4+ section "remixes" (sounds choppy/amateur)
- Rearranging for creative effect (you're shortening, not remixing)
- When a continuous section would work

**IF YOU MUST SPLICE:**
1. Maximum 2-3 sections (not 5-6!)
2. Sections should add up to target duration (±10%)
3. Use `music_detect_vocals` - NEVER cut mid-word
4. Cut at phrase boundaries only
5. Use `music_find_similar` to find sections that blend

**EXAMPLE - GOOD:**
- Extract ONE section: 45s-105s (60s continuous) ✓

**EXAMPLE - ACCEPTABLE WITH SILENCE:**
- Section 0: Intro 0-15s
- SILENCE: 2.5s (matches "TRUST NO ONE" text card)
- Section 1: Climax 90-135s
= 62.5s total with dramatic pause ✓

**EXAMPLE - BAD:**
- 0-8s + 71-76s + 120-135s + 180-195s + 244-260s = choppy mess ✗

EXAMPLES:

1. **Simple two-section splice** (skip intro):
```python
music_splice_sections(
    sections=[
        {"source_path": "/samples/music.wav", "start_time": 15.0, "end_time": 45.0, "label": "verse"},
        {"source_path": "/samples/music.wav", "start_time": 90.0, "end_time": 120.0, "label": "climax"}
    ],
    crossfade_duration=0.5
)
```

2. **With silence for interstitial text card** (dramatic pause):
```python
music_splice_sections(
    sections=[
        {"source_path": "/samples/music.wav", "start_time": 0.0, "end_time": 25.0, "label": "intro"},
        {"source_path": "/samples/music.wav", "start_time": 85.0, "end_time": 120.0, "label": "climax"}
    ],
    silence_after_section=[
        {"after_index": 0, "duration": 2.5}  # 2.5s silence for "TRUST NO ONE" text
    ],
    crossfade_duration=0.3
)
```

3. **Single section extract** (best approach - no splice needed):
```python
music_extract_section(
    source_path="/samples/music.wav",
    start_time=30.0,
    end_time=90.0
)
# → Clean 60s with no splice artifacts
```"""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "sections": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "source_path": {"type": "string"},
                            "start_time": {"type": "number"},
                            "end_time": {"type": "number"},
                            "label": {"type": "string"},
                        },
                        "required": ["source_path", "start_time", "end_time"],
                    },
                    "description": "List of sections to splice in order",
                },
                "crossfade_duration": {
                    "type": "number",
                    "default": 0.5,
                    "description": "Duration of crossfade between sections (seconds). Set to 0 for hard cuts.",
                },
                "silence_after_section": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "after_index": {
                                "type": "integer",
                                "description": "Insert silence after this section index (0-based)",
                            },
                            "duration": {
                                "type": "number",
                                "description": "Silence duration in seconds (MUST match your interstitial clip duration!)",
                            },
                        },
                        "required": ["after_index", "duration"],
                    },
                    "description": "Insert silence gaps between sections. E.g., [{after_index: 0, duration: 2.5}] inserts 2.5s silence after section 0. Duration MUST match your black screen / text card duration EXACTLY!",
                },
            },
            "required": ["sections"],
        }

    async def execute(
        self,
        sections: list[dict],
        crossfade_duration: float = 0.5,
        silence_after_section: Optional[list[dict]] = None,
    ) -> dict:
        try:
            # Build silence lookup: after_index -> duration
            silence_map = {}
            if silence_after_section:
                for gap in silence_after_section:
                    idx = gap.get("after_index", 0)
                    dur = gap.get("duration", 1.0)
                    silence_map[idx] = dur

            # Convert to AudioSection objects, inserting silence where needed
            audio_sections = []
            total_silence = 0

            for i, s in enumerate(sections):
                # Add the music section
                audio_sections.append(
                    AudioSection(
                        source_path=s["source_path"],
                        start_time=s["start_time"],
                        end_time=s["end_time"],
                        label=s.get("label"),
                    )
                )

                # Check if we need to insert silence after this section
                if i in silence_map:
                    silence_dur = silence_map[i]
                    # Generate a silence file
                    silence_path = await self._editor.generate_silence(silence_dur)
                    audio_sections.append(
                        AudioSection(
                            source_path=silence_path,
                            start_time=0,
                            end_time=silence_dur,
                            label=f"SILENCE ({silence_dur:.1f}s)",
                        )
                    )
                    total_silence += silence_dur
                    logger.info(
                        "splice.silence_inserted",
                        after_section=i,
                        duration=silence_dur,
                    )

            # Always apply crossfade — even with silence sections.
            # Crossfading between music and silence naturally creates
            # fade-out/fade-in, which sounds much better than hard cuts.
            spec = SpliceSpec(
                sections=audio_sections,
                crossfade_duration=crossfade_duration,
            )

            output_path = await self._editor.splice(spec)

            # Calculate expected duration
            total_duration = spec.total_duration

            result = {
                "success": True,
                "output_path": output_path,
                "section_count": len(sections),
                "total_duration_seconds": round(total_duration, 2),
                "crossfade_duration": crossfade_duration,
                "message": f"Spliced {len(sections)} sections into {total_duration:.1f}s track",
            }

            if silence_map:
                result["silence_gaps_added"] = len(silence_map)
                result["total_silence_seconds"] = round(total_silence, 2)
                result["message"] += f" with {len(silence_map)} silence gap(s) ({total_silence:.1f}s total)"
                result["note"] = "Silence gaps use crossfade for smooth fade-out/fade-in transitions"

            return result

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "hint": "Ensure all source_path files exist and time ranges are valid.",
            }


class TimeStretchTool(BaseTool):
    """Time-stretch audio to fit a target duration."""

    def __init__(self, music_editor: MusicEditor):
        self._editor = music_editor

    @property
    def name(self) -> str:
        return "music_time_stretch"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["stretch", "tempo", "duration", "fit", "timing", "speed"]

    @property
    def description(self) -> str:
        return """⚠️ LAST RESORT: Time-stretch audio to fit a target duration.

**WARNING: Time-stretching almost always sounds bad!**
- Electronic/dance music: ANY stretch is audible (precise tempo)
- Vocals: Stretching makes voices sound unnatural
- Even 5% stretch is noticeable to listeners

**INSTEAD OF STRETCHING, DO THIS:**
1. Choose different music sections that add up closer to target
2. Accept the natural duration (57s is better than stretched 60s)
3. Add ONE silence for artistic effect (not padding)

**ONLY use time-stretch for:**
- Minor adjustments (<5%) on orchestral/ambient music
- When absolutely no other option exists

If you're stretching >5%, you're doing it wrong. Go back and re-splice."""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "source_path": {
                    "type": "string",
                    "description": "Path to the source audio file",
                },
                "target_duration": {
                    "type": "number",
                    "description": "Desired output duration in seconds",
                },
                "preserve_pitch": {
                    "type": "boolean",
                    "default": True,
                    "description": "Keep original pitch while stretching",
                },
            },
            "required": ["source_path", "target_duration"],
        }

    async def execute(
        self,
        source_path: str,
        target_duration: float,
        preserve_pitch: bool = True,
    ) -> dict:
        try:
            # Get source duration to calculate stretch factor
            import asyncio
            proc = await asyncio.create_subprocess_exec(
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                source_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await proc.communicate()
            source_duration = float(stdout.decode().strip())

            # Calculate stretch factor (>1 = slower, <1 = faster)
            stretch_factor = target_duration / source_duration
            tempo_change_pct = abs(1 - stretch_factor) * 100

            # Warn about ANY stretching - it's almost always wrong
            warning = None
            if tempo_change_pct > 5:
                warning = (
                    f"⚠️ STRETCH WARNING: {tempo_change_pct:.1f}% tempo change WILL BE AUDIBLE! "
                    f"The music will sound {'slower/dragging' if stretch_factor > 1 else 'faster/rushed'}. "
                    f"This is almost certainly wrong. Go back and choose different music sections "
                    f"that add up closer to {target_duration}s, or accept {source_duration:.1f}s as your duration."
                )
                logger.warning(
                    "music_time_stretch.bad_stretch",
                    source_duration=source_duration,
                    target_duration=target_duration,
                    stretch_factor=stretch_factor,
                    tempo_change_pct=tempo_change_pct,
                )
            elif tempo_change_pct > 2:
                warning = (
                    f"Note: {tempo_change_pct:.1f}% stretch may be noticeable on electronic/rhythmic music. "
                    f"Consider using {source_duration:.1f}s duration instead."
                )

            output_path = await self._editor.time_stretch(
                source_path=source_path,
                target_duration=target_duration,
                preserve_pitch=preserve_pitch,
            )

            result = {
                "success": True,
                "output_path": output_path,
                "source_duration_seconds": round(source_duration, 2),
                "target_duration_seconds": target_duration,
                "stretch_factor": round(stretch_factor, 3),
                "tempo_change_percent": round(tempo_change_pct, 1),
                "preserve_pitch": preserve_pitch,
                "message": f"Stretched audio from {source_duration:.1f}s to {target_duration:.1f}s ({stretch_factor:.2f}x)",
            }

            if warning:
                result["warning"] = warning

            return result

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "hint": "Keep stretch ratio between 0.85x and 1.15x (±15%) for best quality. Splice music closer to target duration instead of aggressive stretching.",
            }


class AddRiserTool(BaseTool):
    """Generate a tension-building riser/sweep."""

    def __init__(self, music_editor: MusicEditor):
        self._editor = music_editor

    @property
    def name(self) -> str:
        return "music_add_riser"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["riser", "sweep", "tension", "build", "transition", "effect"]

    @property
    def description(self) -> str:
        return """Generate a rising frequency sweep (riser) for building tension.

Risers are common in trailers before big moments - a rising tone that
creates anticipation before a drop or reveal.

Use music_splice_sections to insert the riser before a climax section."""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "duration": {
                    "type": "number",
                    "description": "Riser duration in seconds",
                },
                "start_freq": {
                    "type": "number",
                    "default": 100,
                    "description": "Starting frequency in Hz",
                },
                "end_freq": {
                    "type": "number",
                    "default": 2000,
                    "description": "Ending frequency in Hz",
                },
            },
            "required": ["duration"],
        }

    async def execute(
        self,
        duration: float,
        start_freq: float = 100,
        end_freq: float = 2000,
    ) -> dict:
        try:
            output_path = await self._editor.add_riser(
                duration=duration,
                start_freq=start_freq,
                end_freq=end_freq,
            )

            return {
                "success": True,
                "output_path": output_path,
                "duration_seconds": duration,
                "frequency_range": {"start_hz": start_freq, "end_hz": end_freq},
                "message": f"Generated {duration:.1f}s riser ({start_freq}Hz → {end_freq}Hz)",
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "hint": "Duration should be positive. Typical values: 2-5 seconds.",
            }


class AddHitTool(BaseTool):
    """Generate an impact/boom sound effect."""

    def __init__(self, music_editor: MusicEditor):
        self._editor = music_editor

    @property
    def name(self) -> str:
        return "sfx_add_hit"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["hit", "boom", "impact", "punch", "effect", "sfx", "transition"]

    @property
    def description(self) -> str:
        return """💥 Generate an impact/boom sound effect.

Hits are essential trailer punctuation - use them for:
- Title card reveals (BIGGEST hit - use "heavy")
- Scene transitions (use "medium")
- Action beats (punches, explosions)
- Text slams (use "light" or "medium")

**INTENSITY OPTIONS:**
- `light`: Subtle accent (0.3s) - for small moments
- `medium`: Standard impact (0.5s) - most versatile
- `heavy`: Big cinematic boom (0.8s) - for title reveals!

EXAMPLES:

1. **Heavy hit for title reveal**:
```python
sfx_add_hit(intensity="heavy")
# → Creates big cinematic boom for "COMING SOON" or title card
```

2. **Medium hit for scene transition**:
```python
sfx_add_hit(intensity="medium")
# → Standard impact for action moments
```

3. **Use in workflow** (generate then mix):
```python
# Step 1: Generate the hit
hit = sfx_add_hit(intensity="heavy")

# Step 2: Mix onto music at the title reveal moment
music_mix_sfx(
    music_path="spliced.wav",
    sfx_layers=[
        {"sfx_path": hit["output_path"], "timestamp": 55.0, "volume": 1.0}
    ],
    duck_style="aggressive"
)
```"""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "intensity": {
                    "type": "string",
                    "enum": ["light", "medium", "heavy"],
                    "default": "medium",
                    "description": "Impact intensity: light, medium, or heavy",
                },
            },
            "required": [],
        }

    async def execute(self, intensity: str = "medium") -> dict:
        try:
            output_path = await self._editor.add_hit(intensity=intensity)

            durations = {"light": 0.3, "medium": 0.5, "heavy": 0.8}
            return {
                "success": True,
                "output_path": output_path,
                "intensity": intensity,
                "duration_seconds": durations.get(intensity, 0.5),
                "message": f"Generated {intensity} hit/boom",
                "tip": "Layer this at title reveals, scene transitions, or action beats.",
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
            }


class AddWhooshTool(BaseTool):
    """Generate a whoosh/swoosh transition sound."""

    def __init__(self, music_editor: MusicEditor):
        self._editor = music_editor

    @property
    def name(self) -> str:
        return "sfx_add_whoosh"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["whoosh", "swoosh", "swipe", "transition", "effect", "sfx"]

    @property
    def description(self) -> str:
        return """💨 Generate a whoosh/swoosh transition sound.

Whooshes smooth transitions between scenes. Use them for:
- Scene changes (especially with motion blur or wipes)
- Text flying in/out
- Camera movements
- Quick cuts in montage sequences

**DURATION GUIDE:**
- `0.3s`: Quick snap transition
- `0.5s`: Standard whoosh (most common)
- `0.8-1.0s`: Slow, dramatic swoosh

EXAMPLES:

1. **Standard whoosh**:
```python
sfx_add_whoosh(duration=0.5)
```

2. **Quick snap whoosh for fast montage**:
```python
sfx_add_whoosh(duration=0.3)
```

3. **Multiple whooshes for a montage**:
```python
# Generate whoosh once, reuse at multiple timestamps
whoosh = sfx_add_whoosh(duration=0.5)

music_mix_sfx(
    music_path="spliced.wav",
    sfx_layers=[
        {"sfx_path": whoosh["output_path"], "timestamp": 5.2, "volume": 0.5},
        {"sfx_path": whoosh["output_path"], "timestamp": 12.8, "volume": 0.5},
        {"sfx_path": whoosh["output_path"], "timestamp": 18.3, "volume": 0.5}
    ],
    duck_style="subtle"
)
```"""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "duration": {
                    "type": "number",
                    "default": 0.5,
                    "description": "Whoosh duration in seconds (0.3-1.0 typical)",
                },
            },
            "required": [],
        }

    async def execute(self, duration: float = 0.5) -> dict:
        try:
            output_path = await self._editor.add_whoosh(duration=duration)

            return {
                "success": True,
                "output_path": output_path,
                "duration_seconds": duration,
                "message": f"Generated {duration:.1f}s whoosh",
                "tip": "Place at scene transitions, sync to visual movement.",
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
            }


class AddSuckbackTool(BaseTool):
    """Generate a suckback/reverse tension sound."""

    def __init__(self, music_editor: MusicEditor):
        self._editor = music_editor

    @property
    def name(self) -> str:
        return "sfx_add_suckback"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["suckback", "reverse", "tension", "anticipation", "effect", "sfx"]

    @property
    def description(self) -> str:
        return """🌀 Generate a suckback/reverse tension sound.

The "inhale before the hit" - creates anticipation right before an impact.
**Classic trailer pattern:** suckback → hit → title card

Use for:
- Building tension before title reveal
- The moment before a big action beat
- Creating a "pulling in" sensation before release

**DURATION GUIDE:**
- `0.5s`: Quick tension hit
- `1.0s`: Standard anticipation (most common)
- `1.5-2.0s`: Long dramatic build

EXAMPLES:

1. **Standard suckback before title**:
```python
sfx_add_suckback(duration=1.0)
```

2. **Classic trailer ending** (suckback → hit → title):
```python
# Generate effects
suckback = sfx_add_suckback(duration=1.0)
hit = sfx_add_hit(intensity="heavy")

# Mix: suckback ends right when hit starts (at 55s)
music_mix_sfx(
    music_path="spliced.wav",
    sfx_layers=[
        {"sfx_path": suckback["output_path"], "timestamp": 54.0, "volume": 0.8},  # 1s before hit
        {"sfx_path": hit["output_path"], "timestamp": 55.0, "volume": 1.0}  # The big moment
    ],
    duck_style="aggressive"
)
```

3. **Short tension hit for action beat**:
```python
sfx_add_suckback(duration=0.5)
```"""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "duration": {
                    "type": "number",
                    "default": 1.0,
                    "description": "Suckback duration in seconds (0.5-2.0 typical)",
                },
            },
            "required": [],
        }

    async def execute(self, duration: float = 1.0) -> dict:
        try:
            output_path = await self._editor.add_suckback(duration=duration)

            return {
                "success": True,
                "output_path": output_path,
                "duration_seconds": duration,
                "message": f"Generated {duration:.1f}s suckback",
                "tip": "Place immediately before a hit for classic trailer tension: suckback → hit → title",
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
            }


class DetectRhythmChangesTool(BaseTool):
    """Detect rhythm changes (double-time, half-time) for variable cut pacing."""

    def __init__(self, analysis_service: MusicAnalysisService):
        self._service = analysis_service

    @property
    def name(self) -> str:
        return "music_detect_rhythm_changes"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["rhythm", "double-time", "half-time", "tempo", "pacing", "cuts", "variation"]

    @property
    def description(self) -> str:
        return """🥁 Detect rhythm changes to match cut pacing to the music feel!

**The Problem:**
Many songs don't have constant rhythm. They have:
- **Double-time sections**: Beat feels twice as fast (build-ups, climaxes)
- **Half-time sections**: Beat feels half as fast (breakdowns, intros)
- **Triplets**: 3 notes per beat (adds urgency)

**How Pro Trailers Handle This:**
| Section Type | Rhythm Feel | Cuts Every | Shot Length |
|--------------|-------------|------------|-------------|
| Intro/Outro | Half-time | 8 beats | ~4 seconds |
| Verse | Normal | 4 beats | ~2 seconds |
| Build-up | Accelerating | 2 beats | ~1 second |
| Drop/Climax | Double-time | 2 beats | ~1 second |
| Breakdown | Half-time | 8 beats | ~4 seconds |

**When to use this tool:**
- BEFORE generating your cut pattern
- To understand where the music "feels" faster or slower
- To plan rapid-fire vs. lingering shots

**The rhythm CHANGE is a KEY MOMENT:**
- When beat doubles → cue for rapid montage
- When beat halves → cue for dramatic hold

**Example output:**
```
Section 0.0-15.0s (intro): HALF-TIME → cuts every 8 beats (~4s)
Section 15.0-35.0s (build): NORMAL → cuts every 4 beats (~2s)
Section 35.0-50.0s (drop): DOUBLE-TIME → cuts every 2 beats (~1s)
Section 50.0-60.0s (outro): HALF-TIME → cuts every 8 beats (~4s)
```"""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Path to the audio file (use your SPLICED audio)",
                },
            },
            "required": ["audio_path"],
        }

    async def execute(self, audio_path: str) -> dict:
        try:
            return await self._service.detect_rhythm_changes(audio_path)
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "hint": "Make sure to analyze your spliced/edited audio, not the original.",
            }


class GetCutPatternTool(BaseTool):
    """Generate a consistent rhythmic cut pattern for the trailer."""

    def __init__(self, analysis_service: MusicAnalysisService):
        self._service = analysis_service

    @property
    def name(self) -> str:
        return "music_get_cut_pattern"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["rhythm", "pattern", "cuts", "consistent", "grid", "timing", "beats"]

    @property
    def description(self) -> str:
        return """🎯 CRITICAL: Generate a CONSISTENT cut pattern for rhythmic music.

**THE PROBLEM THIS SOLVES:**
When music has a steady beat (like electronic/dance music), using arbitrary
shot durations (2.3s, 5.1s, 1.8s) feels OFF even if they land on beats.
The human ear expects CONSISTENT rhythm - every cut the same duration.

**HOW IT WORKS:**
1. Analyzes the track's tempo (e.g., 122 BPM)
2. Calculates beat duration (e.g., 0.49s per beat)
3. Returns cuts at consistent intervals (e.g., every 4 beats = 1.97s)
4. Every shot is EXACTLY the same duration (with minor variation at climax)

**USE THIS FOR:**
- Electronic/dance music (We Are Your Friends, etc.)
- Any music with a strong, steady beat
- When you want trailer cuts to feel "locked in" to the rhythm

**EXAMPLE OUTPUT:**
For 60s trailer at 122 BPM with 4-beat rhythm:
- Shot 1: 0.000s - 1.967s (1.967s)
- Shot 2: 1.967s - 3.934s (1.967s)
- Shot 3: 3.934s - 5.901s (1.967s)
... all shots ~2 seconds, perfectly rhythmic!

**base_rhythm OPTIONS:**
- 2 = cut every 2 beats (~1s at 120BPM) - FAST, action-heavy
- 4 = cut every 4 beats (~2s at 120BPM) - STANDARD, most trailers
- 8 = cut every 8 beats (~4s at 120BPM) - SLOW, dramatic"""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Path to the audio file (use your SPLICED/FINAL audio)",
                },
                "target_duration": {
                    "type": "number",
                    "description": "Target trailer duration in seconds",
                },
                "base_rhythm": {
                    "type": "integer",
                    "enum": [2, 4, 8],
                    "default": 4,
                    "description": "Beats per cut: 2 (fast), 4 (standard), or 8 (slow)",
                },
                "variation_at_climax": {
                    "type": "boolean",
                    "default": True,
                    "description": "If true, doubles cut rate during high-energy sections",
                },
            },
            "required": ["audio_path", "target_duration"],
        }

    async def execute(
        self,
        audio_path: str,
        target_duration: float,
        base_rhythm: int = 4,
        variation_at_climax: bool = True,
    ) -> dict:
        try:
            return await self._service.get_cut_pattern(
                audio_path=audio_path,
                target_duration=target_duration,
                base_rhythm=base_rhythm,
                variation_at_climax=variation_at_climax,
            )
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "hint": "Make sure to analyze the FINAL spliced audio, not the original track.",
            }


class DetectOnsetsTool(BaseTool):
    """Detect ALL rhythmic events (onsets), not just the beat grid."""

    def __init__(self, analysis_service: MusicAnalysisService):
        self._service = analysis_service

    @property
    def name(self) -> str:
        return "music_detect_onsets"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["onsets", "transients", "hits", "percussion", "fills", "rhythm", "sub-beat"]

    @property
    def description(self) -> str:
        return """🥁 Detect ALL rhythmic events (onsets), not just the beat grid.

**WHY THIS MATTERS:**
The beat grid only gives you kick/snare hits. But music has MANY more rhythmic events:
- Hi-hats (off-beat eighth notes, sixteenths)
- Fills and rolls (rapid bursts before transitions)
- Cymbals, percussion hits
- Stabs and accents

Professional trailers cut on ANY of these - not just the main beat!

**USE THIS WHEN:**
- The music has fills or rapid percussion sections
- You want cuts to feel more "alive" and responsive
- You're getting cuts that feel "off" with regular beat detection

**SENSITIVITY OPTIONS:**
- "low": Only major beats (kick/snare)
- "medium": Beats + prominent percussion (DEFAULT - use this)
- "high": All transients (very granular, for rapid-fire sections)

EXAMPLES:

1. **Standard onset detection** (find fills and percussion):
```python
music_detect_onsets(
    audio_path="/output/trailer/music/spliced_final.wav"
)
```

2. **High sensitivity for rapid-fire sections**:
```python
music_detect_onsets(
    audio_path="/output/trailer/music/spliced_final.wav",
    sensitivity="high"
)
```

3. **Concise output** (just onset times):
```python
music_detect_onsets(
    audio_path="/output/trailer/music/spliced_final.wav",
    response_format="concise"
)
```

**OUTPUT INCLUDES:**
- All onset times with strength ratings (0-1)
- Density analysis (finds fill sections automatically)
- Which onsets are on vs off the beat grid
- Fill section timestamps (high-density rhythmic bursts)"""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Path to the audio file",
                },
                "sensitivity": {
                    "type": "string",
                    "enum": ["low", "medium", "high"],
                    "default": "medium",
                    "description": "Detection sensitivity: low (beats only), medium (beats + major percussion), high (all transients)",
                },
                "response_format": {
                    "type": "string",
                    "enum": ["concise", "detailed"],
                    "default": "detailed",
                    "description": "'concise' returns onset times + fill sections only, 'detailed' includes full metadata",
                },
            },
            "required": ["audio_path"],
        }

    async def execute(
        self,
        audio_path: str,
        sensitivity: str = "medium",
        response_format: str = "detailed",
    ) -> dict:
        try:
            result = await self._service.detect_onsets(
                audio_path=audio_path,
                sensitivity=sensitivity,
            )

            if response_format == "concise" and result.get("success", True):
                return {
                    "success": True,
                    "total_onsets": result.get("total_onsets", 0),
                    "onset_times": [o["time"] for o in result.get("onsets", [])],
                    "fills_detected": result.get("fills_detected", 0),
                    "fill_times": result.get("fill_times", []),
                    "message": result.get("message", ""),
                }
            return result
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "hint": "Make sure the audio file exists and is a valid format.",
                "example": 'music_detect_onsets(audio_path="/path/to/audio.wav")',
            }


class DetectAccentsTool(BaseTool):
    """Find the strongest rhythmic accents - moments that DEMAND a cut."""

    def __init__(self, analysis_service: MusicAnalysisService):
        self._service = analysis_service

    @property
    def name(self) -> str:
        return "music_detect_accents"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["accents", "hits", "impacts", "strong", "emphasis", "key-moments"]

    @property
    def description(self) -> str:
        return """💥 Find the strongest rhythmic accents - the "big hits" that DEMAND a cut.

**WHY THIS MATTERS:**
Not all beats are equal. Some hits are massive impacts that viewers EXPECT a cut on.
Missing these makes your trailer feel disconnected from the music.

**WHAT IT FINDS:**
- Downbeat accents: The "1" of each bar - usually the strongest
- Beat accents: Strong hits on the beat grid
- Syncopated accents: Strong hits BETWEEN beats (surprise/energy)

**PRIORITY LEVELS:**
- HIGH: Must cut here - these are key moments
- MEDIUM: Cut here for emphasis or in faster sections
- LOW: Optional cut points

EXAMPLES:

1. **Find top 20 accents** (default):
```python
music_detect_accents(
    audio_path="/output/trailer/music/spliced_final.wav"
)
```

2. **Find more accents for a longer trailer**:
```python
music_detect_accents(
    audio_path="/output/trailer/music/spliced_final.wav",
    top_n=40
)
```

3. **Concise output** (just times and priorities):
```python
music_detect_accents(
    audio_path="/output/trailer/music/spliced_final.wav",
    response_format="concise"
)
```

**USE THIS FOR:**
- Finding the KEY MOMENTS in the music
- Planning your most impactful shots (save best footage for high-priority accents)
- Understanding the music's natural emphasis pattern

**PRO TIP:** Save your best/most dramatic footage for HIGH priority accents!"""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Path to the audio file",
                },
                "top_n": {
                    "type": "integer",
                    "default": 20,
                    "description": "Number of top accents to return (default 20)",
                },
                "response_format": {
                    "type": "string",
                    "enum": ["concise", "detailed"],
                    "default": "detailed",
                    "description": "'concise' returns times + priorities only, 'detailed' includes full metadata",
                },
            },
            "required": ["audio_path"],
        }

    async def execute(
        self,
        audio_path: str,
        top_n: int = 20,
        response_format: str = "detailed",
    ) -> dict:
        try:
            result = await self._service.detect_accents(
                audio_path=audio_path,
                top_n=top_n,
            )

            if response_format == "concise" and result.get("success", True):
                accents = result.get("accents", [])
                return {
                    "success": True,
                    "accent_count": len(accents),
                    "high_priority_times": [a["time"] for a in accents if a.get("priority") == "high"],
                    "medium_priority_times": [a["time"] for a in accents if a.get("priority") == "medium"],
                    "all_times": [a["time"] for a in accents],
                    "message": result.get("message", ""),
                }
            return result
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "hint": "Make sure the audio file exists and is a valid format.",
                "example": 'music_detect_accents(audio_path="/path/to/audio.wav")',
            }


class GetDynamicCutPointsTool(BaseTool):
    """Generate cut points that ADAPT to the music's rhythmic density."""

    def __init__(self, analysis_service: MusicAnalysisService):
        self._service = analysis_service

    @property
    def name(self) -> str:
        return "music_get_dynamic_cuts"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["cuts", "dynamic", "adaptive", "fills", "density", "professional", "rhythm"]

    @property
    def description(self) -> str:
        return """🎬 Generate cut points that ADAPT to the music's rhythmic density.

**THE PROBLEM WITH RIGID CUTTING:**
Cutting "every 4 beats" ignores what makes professional trailers feel alive:
- When there's a drum fill, cuts should SPEED UP
- When there's a sparse breakdown, cuts should SLOW DOWN
- Key accents should ALWAYS get a cut

**HOW THIS WORKS:**
1. Detects all onsets (not just beats) to find rhythmic density
2. Identifies fill sections, sparse sections, and accents
3. Generates cuts that:
   - Speed up during fills (rapid-fire cuts)
   - Slow down during sparse sections (lingering shots)
   - Always land on strong rhythmic events (never arbitrary positions)

**STYLE OPTIONS:**
- "adaptive" (DEFAULT): Varies naturally with the music
- "aggressive": More cuts overall, faster during fills
- "cinematic": Fewer cuts, longer shots, still music-responsive

**OUTPUT:**
Returns a shot list with EXACT timings you can copy directly to your plan.
Each cut tells you if it lands on an accent, downbeat, or beat.

**USE INSTEAD OF music_get_cut_pattern WHEN:**
- The music has fills, breakdowns, or varying density
- You want cuts that feel "alive" and responsive
- Regular beat-based cutting feels too rigid"""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Path to the audio file (use your SPLICED/FINAL audio)",
                },
                "target_duration": {
                    "type": "number",
                    "description": "Target trailer duration in seconds",
                },
                "min_shot_duration": {
                    "type": "number",
                    "default": 0.3,
                    "description": "Minimum shot length in seconds (for rapid cuts)",
                },
                "max_shot_duration": {
                    "type": "number",
                    "default": 8.0,
                    "description": "Maximum shot length in seconds (for slow sections)",
                },
                "style": {
                    "type": "string",
                    "enum": ["adaptive", "aggressive", "cinematic"],
                    "default": "adaptive",
                    "description": "Cutting style: adaptive (varies with music), aggressive (more cuts), cinematic (fewer, longer cuts)",
                },
            },
            "required": ["audio_path", "target_duration"],
        }

    async def execute(
        self,
        audio_path: str,
        target_duration: float,
        min_shot_duration: float = 0.3,
        max_shot_duration: float = 8.0,
        style: str = "adaptive",
    ) -> dict:
        try:
            return await self._service.get_dynamic_cut_points(
                audio_path=audio_path,
                target_duration=target_duration,
                min_shot_duration=min_shot_duration,
                max_shot_duration=max_shot_duration,
                style=style,
            )
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "hint": "Make sure to use the FINAL spliced audio, not the original track.",
            }


class GetCutsTool(BaseTool):
    """🎬 UNIFIED: Generate video cut points with multiple strategies.

    This is the PRIMARY tool for finding where to cut your video to match the music.
    Choose a strategy based on your music type and desired feel.
    """

    def __init__(self, analysis_service: MusicAnalysisService):
        self._service = analysis_service

    @property
    def name(self) -> str:
        return "music_get_cuts"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["cuts", "edit", "timing", "rhythm", "pattern", "dynamic", "sync", "shots"]

    @property
    def description(self) -> str:
        return """🎬 Generate video cut points - the PRIMARY tool for shot timing!

Choose a STRATEGY based on your music type:

**STRATEGIES:**

| Strategy | Best For | How It Works |
|----------|----------|--------------|
| `narrative` | **TRAILERS (RECOMMENDED)** | BUILD section fastest, CLIMAX slows down - professional feel |
| `dynamic` | Complex music with fills/breaks | Adapts to rhythmic density - faster during fills |
| `pattern` | Steady beat (electronic, pop) | Consistent rhythm - every N beats, locked-in feel |
| `safe` | Any music, finding clean cuts | Ranks cuts by quality - avoids vocals/sustained notes |

**WHEN TO USE EACH:**
- `narrative` (BEST FOR TRAILERS): Creates human-like pacing with fast BUILD→slow CLIMAX
- `dynamic`: Hip-hop, orchestral, anything with varying energy
- `pattern`: EDM, dance, pop - steady 4-on-the-floor beats
- `safe`: When you need the cleanest possible edit points

EXAMPLES:

1. **RECOMMENDED: Narrative cuts for a trailer** (human-like pacing):
```python
music_get_cuts(
    audio_path="/output/trailer/music/spliced_final.wav",
    target_duration=60.0,
    strategy="narrative"  # INTRO ~1.3s, BUILD ~0.7s (fastest!), CLIMAX ~1.5s, OUTRO ~5.5s
)
```

2. **Dynamic cuts for hip-hop** (adapts to fills/breaks):
```python
music_get_cuts(
    audio_path="/output/trailer/music/spliced_final.wav",
    target_duration=60.0,
    strategy="dynamic"
)
```

3. **Consistent pattern for electronic music** (locked to beat grid):
```python
music_get_cuts(
    audio_path="/output/trailer/music/spliced_final.wav",
    target_duration=60.0,
    strategy="pattern",
    base_rhythm=4  # Cut every 4 beats (~2s at 120 BPM)
)
```

4. **Fast pattern for action climax**:
```python
music_get_cuts(
    audio_path="/output/trailer/music/spliced_final.wav",
    target_duration=60.0,
    strategy="pattern",
    base_rhythm=2  # Cut every 2 beats (~1s) - rapid fire!
)
```

5. **Safe cuts for a drama trailer** (cleanest edit points):
```python
music_get_cuts(
    audio_path="/output/trailer/music/spliced_final.wav",
    target_duration=60.0,
    strategy="safe"
)
```

6. **Cinematic style with longer shots**:
```python
music_get_cuts(
    audio_path="/output/trailer/music/spliced_final.wav",
    target_duration=60.0,
    strategy="dynamic",
    style="cinematic",  # Fewer, longer cuts
    min_shot_duration=1.0,
    max_shot_duration=10.0
)
```

**OUTPUT:**
Returns a list of cuts with EXACT timings. Copy these directly to your shot list!
Each cut includes: start, end, duration, and what it lands on (beat/accent/downbeat).

**IMPORTANT:** Always use your SPLICED/FINAL audio, not the original track!
Beat positions change after splicing."""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Path to the audio file (use your SPLICED/FINAL audio, not original)",
                },
                "target_duration": {
                    "type": "number",
                    "description": "Target trailer duration in seconds",
                },
                "strategy": {
                    "type": "string",
                    "enum": ["narrative", "dynamic", "pattern", "safe"],
                    "default": "narrative",
                    "description": "Cut strategy: 'narrative' (RECOMMENDED for trailers - fast BUILD, slow CLIMAX), 'dynamic' (adapts to density), 'pattern' (consistent rhythm), 'safe' (quality-ranked)",
                },
                # Pattern strategy options
                "base_rhythm": {
                    "type": "integer",
                    "enum": [2, 4, 8],
                    "default": 4,
                    "description": "[pattern only] Beats per cut: 2 (fast ~1s), 4 (standard ~2s), 8 (slow ~4s)",
                },
                "variation_at_climax": {
                    "type": "boolean",
                    "default": True,
                    "description": "[pattern only] Double cut rate during high-energy sections",
                },
                # Dynamic strategy options
                "style": {
                    "type": "string",
                    "enum": ["adaptive", "aggressive", "cinematic"],
                    "default": "adaptive",
                    "description": "[dynamic only] 'adaptive' (varies naturally), 'aggressive' (more cuts), 'cinematic' (fewer, longer)",
                },
                "min_shot_duration": {
                    "type": "number",
                    "default": 0.3,
                    "description": "[dynamic only] Minimum shot length in seconds",
                },
                "max_shot_duration": {
                    "type": "number",
                    "default": 8.0,
                    "description": "[dynamic only] Maximum shot length in seconds",
                },
                # Output control
                "response_format": {
                    "type": "string",
                    "enum": ["concise", "detailed"],
                    "default": "concise",
                    "description": "'concise' returns durations list only, 'detailed' returns full cut metadata",
                },
            },
            "required": ["audio_path", "target_duration"],
        }

    async def execute(
        self,
        audio_path: str,
        target_duration: float,
        strategy: str = "narrative",
        # Pattern options
        base_rhythm: int = 4,
        variation_at_climax: bool = True,
        # Dynamic options
        style: str = "adaptive",
        min_shot_duration: float = 0.3,
        max_shot_duration: float = 8.0,
        # Output control
        response_format: str = "concise",
    ) -> dict:
        try:
            if strategy == "narrative":
                result = await self._service.get_narrative_cut_points(
                    audio_path=audio_path,
                    target_duration=target_duration,
                    min_shot_duration=min_shot_duration,
                    max_shot_duration=max_shot_duration,
                )
            elif strategy == "dynamic":
                result = await self._service.get_dynamic_cut_points(
                    audio_path=audio_path,
                    target_duration=target_duration,
                    min_shot_duration=min_shot_duration,
                    max_shot_duration=max_shot_duration,
                    style=style,
                )
            elif strategy == "pattern":
                result = await self._service.get_cut_pattern(
                    audio_path=audio_path,
                    target_duration=target_duration,
                    base_rhythm=base_rhythm,
                    variation_at_climax=variation_at_climax,
                )
            elif strategy == "safe":
                result = await self._service.get_safe_cut_points(audio_path=audio_path)
                # Transform safe cuts to match expected format
                if result.get("success") and "cut_points" in result:
                    cuts = []
                    cut_points = result["cut_points"]
                    for i in range(len(cut_points) - 1):
                        if cut_points[i + 1]["time"] <= target_duration:
                            cuts.append({
                                "shot": i + 1,
                                "start": round(cut_points[i]["time"], 3),
                                "end": round(cut_points[i + 1]["time"], 3),
                                "duration": round(cut_points[i + 1]["time"] - cut_points[i]["time"], 3),
                                "quality_score": cut_points[i].get("score", 0.5),
                            })
                    result["cuts"] = cuts
                    result["durations_only"] = [c["duration"] for c in cuts]
                    result["total_shots"] = len(cuts)
            else:
                return {
                    "success": False,
                    "error": f"Unknown strategy: {strategy}",
                    "hint": "Use 'narrative' (trailers), 'dynamic', 'pattern', or 'safe'",
                }

            # Apply response format
            if response_format == "concise" and result.get("success", True):
                response = {
                    "success": True,
                    "strategy": strategy,
                    "total_shots": result.get("total_shots", len(result.get("cuts", []))),
                    "durations": result.get("durations_only", [c["duration"] for c in result.get("cuts", [])]),
                    "avg_duration": result.get("avg_shot_duration", 0),
                    "tempo_bpm": result.get("tempo_bpm"),
                    "message": result.get("message", f"Generated {result.get('total_shots', 0)} cuts using {strategy} strategy"),
                    "tip": "Use response_format='detailed' to see full cut metadata with start/end times.",
                }
                # Include section stats for narrative strategy
                if strategy == "narrative" and "section_stats" in result:
                    response["section_stats"] = result["section_stats"]
                return response
            else:
                result["strategy"] = strategy
                return result

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "hint": "Make sure to use the FINAL spliced audio, not the original track. Beat positions change after splicing!",
                "example": f'music_get_cuts(audio_path="/output/trailer/music/spliced.wav", target_duration={target_duration}, strategy="{strategy}")',
            }


class PrependSilenceTool(BaseTool):
    """Delay music start by prepending silence - creates SFX-only intros."""

    def __init__(self, music_editor: MusicEditor):
        self._editor = music_editor

    @property
    def name(self) -> str:
        return "music_delay_start"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["delay", "silence", "intro", "sfx-only", "kick-in", "prepend"]

    @property
    def description(self) -> str:
        return """🎬 Delay music start to create SFX-only intro sections!

**The Classic Trailer Technique:**
Many trailers don't start with music. They build tension with:
- Ambient atmosphere
- Dialogue snippets
- SFX (impacts, whooshes)
Then the music KICKS IN for maximum impact!

**Example from "Stone Hand" trailer:**
```
[00:00-00:10] SFX only: slaps, gasps, dialogue
[00:10]       🎵 Van Halen "Jump" KICKS IN!
[00:10-00:27] Full music section
```

**How to use:**
```python
# 1. Splice your music (50s of actual music)
music_splice_sections(...)  # → spliced_music.wav (50s)

# 2. Delay the music start by 10s
music_delay_start(
    audio_path="spliced_music.wav",
    delay_seconds=10.0
)  # → delayed_10.0s.wav (60s total, music starts at 10s)

# 3. Mix SFX - some in the silent intro, some over music
music_mix_sfx(
    music_path="delayed_10.0s.wav",
    sfx_layers=[
        # Pre-music SFX (00:00-00:10)
        {"sfx_path": "hit.wav", "timestamp": 1.0, "volume": 0.8},
        {"sfx_path": "whoosh.wav", "timestamp": 5.0, "volume": 0.6},
        # Post-music-start SFX (00:10+)
        {"sfx_path": "hit_heavy.wav", "timestamp": 27.0, "volume": 1.0},
    ],
    duck_music=True
)
```

**Result:** Tense SFX intro → music KICKS IN at 10s → professional trailer feel!

**COMPLETE PROFESSIONAL 4-PHASE WORKFLOW:**
```python
# STEP 1: Splice your music (targeting ~46s of music for 60s trailer)
music_splice_sections(...)  # → spliced.wav (46s)

# STEP 2: Delay music by 8s for Phase I (SFX-only intro)
music_delay_start(
    audio_path="spliced.wav",
    delay_seconds=8.0
)  # → delayed.wav (54s total, music starts at 8s)

# STEP 3: Insert 8s silence mid-track for Phase III (emotional beat)
music_insert_silence(
    audio_path="delayed.wav",
    insert_time=29.0,  # After 21s of music
    silence_duration=8.0
)  # → final_music.wav (62s total)

# STEP 4: Mix SFX across all 4 phases
music_mix_sfx(
    music_path="final_music.wav",
    sfx_layers=[
        # Phase I: Pre-music (0-8s)
        {"sfx_path": "drone_dark.wav", "timestamp": 0.0, "volume": 0.3},
        {"sfx_path": "hit_medium.wav", "timestamp": 2.0, "volume": 0.9},
        # Phase II: Anthem (8-29s)
        {"sfx_path": "whoosh.wav", "timestamp": 15.0, "volume": 0.5},
        # Phase III: Quiet (29-37s) - music is silent here
        {"sfx_path": "drone_dark.wav", "timestamp": 29.0, "volume": 0.4},
        # Phase IV: Finale (37-60s)
        {"sfx_path": "suckback.wav", "timestamp": 56.0, "volume": 0.8},
        {"sfx_path": "hit_heavy.wav", "timestamp": 57.0, "volume": 1.0},
    ]
)
```

See RULE 4E in the agent guidelines for the full 4-phase professional structure."""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Path to the music file",
                },
                "delay_seconds": {
                    "type": "number",
                    "description": "How long to delay the music start (seconds of silence to prepend)",
                },
            },
            "required": ["audio_path", "delay_seconds"],
        }

    async def execute(
        self,
        audio_path: str,
        delay_seconds: float,
    ) -> dict:
        try:
            # Get original duration
            original_duration = await self._editor.get_duration(audio_path)

            output_path = await self._editor.prepend_silence(
                audio_path=audio_path,
                silence_duration=delay_seconds,
            )

            new_duration = await self._editor.get_duration(output_path)

            return {
                "success": True,
                "output_path": output_path,
                "delay_seconds": delay_seconds,
                "original_duration": round(original_duration, 3),
                "new_duration": round(new_duration, 3),
                "music_starts_at": delay_seconds,
                "message": f"Music now starts at {delay_seconds}s (total duration: {new_duration:.1f}s)",
                "tip": "Now mix SFX onto this track - SFX at 0-{delay_seconds}s will play over silence!",
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
            }


class CreateSfxBedTool(BaseTool):
    """Create atmospheric bed for SFX-only sections."""

    def __init__(self, music_editor: MusicEditor):
        self._editor = music_editor

    @property
    def name(self) -> str:
        return "sfx_create_bed"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["atmosphere", "bed", "ambient", "tension", "intro", "sfx-only"]

    @property
    def description(self) -> str:
        return """Create atmospheric bed for SFX-only sections.

Use this for pre-music intros or dramatic pauses where you want subtle
atmosphere (not silence) under your SFX.

**Atmosphere types:**
- `tension`: Low rumble, unsettling (thriller/horror intros)
- `ambient`: Subtle room tone (drama, quieter moments)
- `silence`: Pure silence (for maximum SFX impact)

**Example - Thriller intro:**
```python
# Create 10s tension bed
sfx_create_bed(duration=10.0, atmosphere="tension")

# Layer SFX onto it
music_mix_sfx(
    music_path="sfx_bed_tension_10.0s.wav",
    sfx_layers=[
        {"sfx_path": "hit.wav", "timestamp": 1.0},
        {"sfx_path": "whoosh.wav", "timestamp": 5.0},
    ]
)

# Then layer this with your delayed music
music_layer_tracks([
    {"path": "sfx_intro.wav", "volume": 1.0},
    {"path": "music.wav", "volume": 1.0, "delay": 10.0}
])
```"""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "duration": {
                    "type": "number",
                    "description": "Duration of the bed in seconds",
                },
                "atmosphere": {
                    "type": "string",
                    "enum": ["tension", "ambient", "silence"],
                    "default": "tension",
                    "description": "Type of atmosphere",
                },
            },
            "required": ["duration"],
        }

    async def execute(
        self,
        duration: float,
        atmosphere: str = "tension",
    ) -> dict:
        try:
            output_path = await self._editor.create_sfx_bed(
                duration=duration,
                atmosphere=atmosphere,
            )

            return {
                "success": True,
                "output_path": output_path,
                "duration_seconds": duration,
                "atmosphere": atmosphere,
                "message": f"Created {duration}s {atmosphere} bed for SFX",
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
            }


class MixSfxTool(BaseTool):
    """Mix SFX onto music at specific timestamps with professional ducking."""

    def __init__(self, music_editor: MusicEditor):
        self._editor = music_editor

    @property
    def name(self) -> str:
        return "music_mix_sfx"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["mix", "sfx", "layer", "duck", "sidechain", "professional", "sound design"]

    @property
    def description(self) -> str:
        return """🎬 THE KEY TO PROFESSIONAL TRAILER SOUND - Mix SFX onto music with ducking.

**What this does:**
- Layers SFX (hits, whooshes, booms) onto your music track at precise timestamps
- Automatically "ducks" (lowers) the music when SFX play so they punch through
- Uses smooth exponential curves so ducking sounds natural, not jarring

**Duck Style Presets:**
| Style | Music Volume | Best For |
|-------|-------------|----------|
| `subtle` | 75% | Whooshes, transitions, background hits |
| `moderate` | 55% | Standard hits, scene changes |
| `aggressive` | 35% | Title reveals, BIG impacts |

**Example:**
```python
music_mix_sfx(
    music_path="spliced_music.wav",
    sfx_layers=[
        {"sfx_path": "whoosh.wav", "timestamp": 5.5, "volume": 0.6},
        {"sfx_path": "hit_heavy.wav", "timestamp": 27.0, "volume": 1.0},
    ],
    duck_style="subtle",  # Barely noticeable - natural sound
)
```

**For different SFX types, you might want:**
- Whooshes, transitions: `duck_style="subtle"` (barely noticeable)
- Action hits, scene changes: `duck_style="moderate"`
- Title reveal, big moments: `duck_style="aggressive"` (dramatic dip)

**How ducking works:**
- Music starts fading down ~80ms before SFX (lookahead)
- Uses exponential curve (fast down, slow recovery) for natural sound
- Music smoothly returns over ~350ms after SFX ends
- No "pumping" artifact like cheap sidechain compression

EXAMPLES:

1. **Basic SFX mix** (whooshes and a hit):
```python
music_mix_sfx(
    music_path="/output/trailer/music/spliced_final.wav",
    sfx_layers=[
        {"sfx_path": "/output/trailer/music/whoosh.wav", "timestamp": 5.5, "volume": 0.6},
        {"sfx_path": "/output/trailer/music/hit_heavy.wav", "timestamp": 27.0, "volume": 1.0}
    ],
    duck_style="subtle"
)
```

2. **Full trailer sound design** (multiple SFX types):
```python
music_mix_sfx(
    music_path="/output/trailer/music/spliced_final.wav",
    sfx_layers=[
        # Whooshes for transitions
        {"sfx_path": "whoosh.wav", "timestamp": 8.2, "volume": 0.5},
        {"sfx_path": "whoosh.wav", "timestamp": 15.7, "volume": 0.5},
        # Suckback before title reveal
        {"sfx_path": "suckback.wav", "timestamp": 25.0, "volume": 0.7},
        # BIG HIT on title card (at 27s)
        {"sfx_path": "hit_heavy.wav", "timestamp": 27.0, "volume": 1.0}
    ],
    duck_style="moderate"  # Noticeable but natural
)
```

3. **Aggressive ducking for title reveal**:
```python
music_mix_sfx(
    music_path="spliced.wav",
    sfx_layers=[
        {"sfx_path": "hit_heavy.wav", "timestamp": 55.0, "volume": 1.0}
    ],
    duck_style="aggressive"  # Music drops to 35% - dramatic!
)
```

4. **PROFESSIONAL 4-PHASE TRAILER PATTERN** (from Stone Hand analysis):
```python
# This example shows the complete professional workflow:
# Phase I (0-8s): SFX only - no music yet
# Phase II (8-29s): Music + rhythm accents
# Phase III (29-38s): Music drop - quiet emotional moment
# Phase IV (38-54s): Epic finale with title

music_mix_sfx(
    music_path="music_with_delay_and_silence.wav",  # Music delayed 8s, silence at 21-29s
    sfx_layers=[
        # PHASE I: Pre-music tension (SFX-only, music not playing yet)
        {"sfx_path": "drone_dark.wav", "timestamp": 0.0, "volume": 0.3},  # Atmospheric bed
        {"sfx_path": "hit_medium.wav", "timestamp": 2.0, "volume": 0.9},  # Slap/impact
        {"sfx_path": "hit_light.wav", "timestamp": 3.0, "volume": 0.7},  # Body fall

        # PHASE II: Anthem begins (music kicks in at 8s)
        {"sfx_path": "hit_medium.wav", "timestamp": 10.0, "volume": 0.8},  # Drum entrance accent
        {"sfx_path": "whoosh.wav", "timestamp": 15.0, "volume": 0.5},  # Transition
        {"sfx_path": "whoosh.wav", "timestamp": 18.0, "volume": 0.5},  # Transition

        # PHASE III: The Quiet (music silent, emotional moment)
        {"sfx_path": "drone_dark.wav", "timestamp": 29.0, "volume": 0.4},  # Under dialogue
        {"sfx_path": "hit_light.wav", "timestamp": 36.0, "volume": 0.3},  # Single piano-like note

        # PHASE IV: Epic finale
        {"sfx_path": "rise.wav", "timestamp": 45.0, "volume": 0.8},  # Building to title
        {"sfx_path": "suckback.wav", "timestamp": 52.0, "volume": 0.8},  # Pre-title tension
        {"sfx_path": "hit_heavy.wav", "timestamp": 53.0, "volume": 1.0},  # TITLE CARD!
    ],
    duck_style="moderate"
)
```"""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "music_path": {
                    "type": "string",
                    "description": "Path to the music track",
                },
                "sfx_layers": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "sfx_path": {
                                "type": "string",
                                "description": "Path to the SFX file",
                            },
                            "timestamp": {
                                "type": "number",
                                "description": "When to place the SFX (seconds)",
                            },
                            "volume": {
                                "type": "number",
                                "default": 1.0,
                                "description": "SFX volume (0.0-1.0)",
                            },
                        },
                        "required": ["sfx_path", "timestamp"],
                    },
                    "description": "List of SFX to layer with timestamps",
                },
                "duck_music": {
                    "type": "boolean",
                    "default": True,
                    "description": "Lower music volume when SFX plays (recommended)",
                },
                "duck_style": {
                    "type": "string",
                    "enum": ["subtle", "moderate", "aggressive", "custom"],
                    "default": "subtle",
                    "description": "Ducking intensity preset: 'subtle' (barely noticeable), 'moderate' (noticeable but natural), 'aggressive' (dramatic dip for big hits), 'custom' (use duck_amount)",
                },
                "duck_amount": {
                    "type": "number",
                    "description": "Custom music volume during SFX (0.0=silent, 1.0=full). Only used if duck_style='custom'. Higher = more subtle.",
                },
            },
            "required": ["music_path", "sfx_layers"],
        }

    async def execute(
        self,
        music_path: str,
        sfx_layers: list[dict],
        duck_music: bool = True,
        duck_style: str = "subtle",
        duck_amount: Optional[float] = None,
    ) -> dict:
        try:
            # Duck style presets - these have been tuned for natural sound
            duck_presets = {
                "subtle": {
                    "amount": 0.75,    # Music at 75% - barely noticeable
                    "attack": 0.08,
                    "release": 0.4,
                },
                "moderate": {
                    "amount": 0.55,    # Music at 55% - noticeable but natural
                    "attack": 0.06,
                    "release": 0.35,
                },
                "aggressive": {
                    "amount": 0.35,    # Music at 35% - dramatic for big hits
                    "attack": 0.04,
                    "release": 0.3,
                },
                "custom": {
                    "amount": duck_amount if duck_amount is not None else 0.65,
                    "attack": 0.08,
                    "release": 0.35,
                },
            }

            preset = duck_presets.get(duck_style, duck_presets["subtle"])
            actual_duck_amount = preset["amount"]

            output_path = await self._editor.mix_sfx(
                music_path=music_path,
                sfx_layers=sfx_layers,
                duck_music=duck_music,
                duck_amount=actual_duck_amount,
                duck_attack=preset["attack"],
                duck_release=preset["release"],
            )

            # Calculate new duration
            duration = await self._editor.get_duration(output_path)

            return {
                "success": True,
                "output_path": output_path,
                "sfx_count": len(sfx_layers),
                "duration_seconds": round(duration, 3),
                "duck_music": duck_music,
                "duck_style": duck_style if duck_music else None,
                "duck_amount": actual_duck_amount if duck_music else None,
                "message": f"Mixed {len(sfx_layers)} SFX onto music{f' with {duck_style} ducking' if duck_music else ''}",
                "tip": "Use this output as your final audio for video assembly!",
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "hint": "Ensure all SFX paths exist and timestamps are within the music duration.",
            }


class DuckAtTool(BaseTool):
    """Duck (lower) music volume at specific time ranges."""

    def __init__(self, music_editor: MusicEditor):
        self._editor = music_editor

    @property
    def name(self) -> str:
        return "music_duck_at"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["duck", "volume", "automation", "dialogue", "emphasis", "space"]

    @property
    def description(self) -> str:
        return """Lower music volume at specific time ranges.

**Use cases:**
- Create space for dialogue/narration (duck to ~20%)
- Dramatic silence before a reveal (duck to 0%)
- Emphasize a specific moment by making music quieter around it

**Example:**
```python
music_duck_at(
    audio_path="track.wav",
    duck_points=[
        {"start": 5.0, "end": 8.0, "volume": 0.2},   # Quiet for dialogue
        {"start": 27.0, "end": 29.0, "volume": 0.0}, # Complete silence
    ]
)
```

**Note:** For ducking during SFX, use `music_mix_sfx` instead - it handles
both the SFX placement AND the ducking automatically."""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "audio_path": {
                    "type": "string",
                    "description": "Path to audio file",
                },
                "duck_points": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "start": {
                                "type": "number",
                                "description": "Start time in seconds",
                            },
                            "end": {
                                "type": "number",
                                "description": "End time in seconds",
                            },
                            "volume": {
                                "type": "number",
                                "description": "Volume during duck (0.0=silent, 1.0=full)",
                            },
                        },
                        "required": ["start", "end", "volume"],
                    },
                    "description": "List of time ranges to duck",
                },
            },
            "required": ["audio_path", "duck_points"],
        }

    async def execute(
        self,
        audio_path: str,
        duck_points: list[dict],
    ) -> dict:
        try:
            output_path = await self._editor.duck_at(
                audio_path=audio_path,
                duck_points=duck_points,
            )

            return {
                "success": True,
                "output_path": output_path,
                "duck_points_applied": len(duck_points),
                "message": f"Applied {len(duck_points)} volume duck point(s)",
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
            }


class LayerTracksTool(BaseTool):
    """Layer multiple audio tracks together."""

    def __init__(self, music_editor: MusicEditor):
        self._editor = music_editor

    @property
    def name(self) -> str:
        return "music_layer_tracks"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["layer", "mix", "combine", "tracks", "multi-track", "bed"]

    @property
    def description(self) -> str:
        return """Layer multiple audio tracks together with volume control.

**More flexible than mix_sfx** - use this when you need to:
- Combine music + ambient bed (drone) + SFX track
- Layer two music tracks
- Mix any combination of audio files

**Example:**
```python
music_layer_tracks([
    {"path": "music.wav", "volume": 0.7},       # Main music at 70%
    {"path": "drone.wav", "volume": 0.3},       # Ambient bed at 30%
    {"path": "sfx_mixed.wav", "volume": 1.0},   # Pre-mixed SFX at full
])
```

**When to use this vs music_mix_sfx:**
- Use `music_mix_sfx` for: placing individual SFX at specific timestamps with ducking
- Use `music_layer_tracks` for: combining pre-built audio tracks/beds together"""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "tracks": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "path": {
                                "type": "string",
                                "description": "Path to audio file",
                            },
                            "volume": {
                                "type": "number",
                                "default": 1.0,
                                "description": "Volume level (0.0-1.0)",
                            },
                            "delay": {
                                "type": "number",
                                "default": 0,
                                "description": "Delay before track starts (seconds)",
                            },
                        },
                        "required": ["path"],
                    },
                    "description": "List of tracks to layer",
                },
            },
            "required": ["tracks"],
        }

    async def execute(self, tracks: list[dict]) -> dict:
        try:
            output_path = await self._editor.layer_tracks(tracks=tracks)

            duration = await self._editor.get_duration(output_path)

            return {
                "success": True,
                "output_path": output_path,
                "track_count": len(tracks),
                "duration_seconds": round(duration, 3),
                "message": f"Layered {len(tracks)} tracks together",
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
            }


class AddDroneTool(BaseTool):
    """Generate an ambient drone/pad sound."""

    def __init__(self, music_editor: MusicEditor):
        self._editor = music_editor

    @property
    def name(self) -> str:
        return "sfx_add_drone"

    @property
    def category(self) -> ToolCategory:
        return ToolCategory.MUSIC

    @property
    def tags(self) -> list[str]:
        return ["drone", "pad", "ambient", "atmosphere", "foundation", "effect", "sfx"]

    @property
    def description(self) -> str:
        return """🎵 Generate an ambient drone/pad sound.

Drones are the foundation layer that sets mood and fills sonic space.
Use them:
- Under dialogue moments
- During quiet/tense sections
- As a bed throughout the trailer (mixed low)
- To establish atmosphere before music kicks in

**TONE OPTIONS:**
- `dark`: Low, ominous (55Hz base) - horror, thriller, crime
- `neutral`: Middle ground (110Hz base) - drama, sci-fi, action
- `bright`: Higher, ethereal (220Hz base) - fantasy, romance, uplifting

EXAMPLES:

1. **Dark drone for thriller intro**:
```python
sfx_add_drone(duration=10.0, tone="dark")
```

2. **Atmospheric bed for SFX-only intro** (before music kicks in):
```python
# Create a 10-second atmosphere
drone = sfx_add_drone(duration=10.0, tone="dark")

# Use it as the base before music kicks in
music_mix_sfx(
    music_path="delayed_music.wav",  # Music starts at 10s
    sfx_layers=[
        {"sfx_path": drone["output_path"], "timestamp": 0.0, "volume": 0.3}  # Low volume bed
    ],
    duck_style="subtle"
)
```

3. **Ethereal drone for fantasy trailer**:
```python
sfx_add_drone(duration=8.0, tone="bright")
```"""

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "duration": {
                    "type": "number",
                    "default": 5.0,
                    "description": "Drone duration in seconds",
                },
                "tone": {
                    "type": "string",
                    "enum": ["dark", "neutral", "bright"],
                    "default": "dark",
                    "description": "Tonal character: dark, neutral, or bright",
                },
            },
            "required": [],
        }

    async def execute(self, duration: float = 5.0, tone: str = "dark") -> dict:
        try:
            output_path = await self._editor.add_drone(duration=duration, tone=tone)

            return {
                "success": True,
                "output_path": output_path,
                "duration_seconds": duration,
                "tone": tone,
                "message": f"Generated {duration:.1f}s {tone} drone",
                "tip": "Mix low under other elements. Great for quiet moments or as atmosphere.",
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
            }
