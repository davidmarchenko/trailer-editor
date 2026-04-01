#!/usr/bin/env python3
"""
Prototype Trailer Generator

Creates a 30-second trailer prototype using:
- ElevenLabs for AI music generation (or mock mode for testing)
- Colored rectangles as placeholder visuals
- Professional audio mixing with envelope curves and effects

Usage:
    python examples/prototype_trailer.py --idea "A sci-fi thriller about AI awakening"
    python examples/prototype_trailer.py --idea "Romantic comedy in Paris" --mood uplifting
    python examples/prototype_trailer.py --idea "Action movie" --mock  # Skip music generation
"""

import argparse
import asyncio
import os
import sys
from pathlib import Path

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import structlog

from video_editor.config import Config
from video_editor.models.music import MusicMood, MusicGenre
from video_editor.models.assembly import AssemblySpec, ClipSpec, AudioSpec, TransitionType
from video_editor.services import (
    MusicGenerationService,
    MusicAnalysisService,
    AssemblyService,
    AudioMixer,
    AudioTrack,
    AudioEffect,
    AudioEffectType,
    MixSpec,
    VolumePoint,
    ColorClipGenerator,
    ColorClip,
    get_palette_for_mood,
)
from video_editor.services.music_generation_service import FalMusicGenerationService

# Configure logging
structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="%H:%M:%S"),
        structlog.dev.ConsoleRenderer(colors=True),
    ],
    wrapper_class=structlog.BoundLogger,
    context_class=dict,
    logger_factory=structlog.PrintLoggerFactory(),
)

logger = structlog.get_logger(__name__)


# ============================================================================
# Idea to Trailer Planning (Simple Rule-Based)
# ============================================================================

def plan_trailer_from_idea(idea: str, mood: str = None, duration: int = 30) -> dict:
    """
    Convert a movie/show idea into a trailer plan.

    In a full system, this would use an LLM for creative planning.
    For the prototype, we use rule-based planning.
    """
    idea_lower = idea.lower()

    # Detect mood from idea if not provided
    if not mood:
        if any(w in idea_lower for w in ["horror", "thriller", "dark", "scary", "terror"]):
            mood = "tense"
        elif any(w in idea_lower for w in ["comedy", "funny", "laugh", "romantic comedy"]):
            mood = "uplifting"
        elif any(w in idea_lower for w in ["romance", "love", "heart"]):
            mood = "romantic"
        elif any(w in idea_lower for w in ["action", "fight", "war", "battle", "chase"]):
            mood = "intense"
        elif any(w in idea_lower for w in ["sci-fi", "space", "future", "ai", "robot"]):
            mood = "epic"
        elif any(w in idea_lower for w in ["drama", "emotional", "family", "life"]):
            mood = "emotional"
        else:
            mood = "epic"

    # Detect genre for music
    if any(w in idea_lower for w in ["sci-fi", "space", "future"]):
        genre = "electronic"
    elif any(w in idea_lower for w in ["orchestra", "classic", "period", "historical"]):
        genre = "orchestral"
    elif any(w in idea_lower for w in ["hip-hop", "urban", "street"]):
        genre = "hip_hop"
    else:
        genre = "cinematic"

    # Plan segment structure based on mood
    if mood in ["tense", "horror"]:
        structure = [
            {"name": "intro", "pct": 0.25, "description": "Establishing dread"},
            {"name": "build", "pct": 0.35, "description": "Rising tension"},
            {"name": "climax", "pct": 0.25, "description": "Peak horror"},
            {"name": "outro", "pct": 0.15, "description": "Title reveal"},
        ]
    elif mood in ["uplifting", "comedy"]:
        structure = [
            {"name": "intro", "pct": 0.20, "description": "Meet characters"},
            {"name": "build", "pct": 0.40, "description": "Comedic situations"},
            {"name": "climax", "pct": 0.25, "description": "Big laughs"},
            {"name": "outro", "pct": 0.15, "description": "Happy ending tease"},
        ]
    else:
        # Default epic structure
        structure = [
            {"name": "intro", "pct": 0.20, "description": "World introduction"},
            {"name": "build", "pct": 0.35, "description": "Rising action"},
            {"name": "climax", "pct": 0.30, "description": "Epic moments"},
            {"name": "outro", "pct": 0.15, "description": "Title and release"},
        ]

    # Calculate actual timings
    segments = []
    current_time = 0.0
    for seg in structure:
        seg_duration = duration * seg["pct"]
        segments.append({
            "name": seg["name"],
            "start_time": current_time,
            "end_time": current_time + seg_duration,
            "duration": seg_duration,
            "description": seg["description"],
        })
        current_time += seg_duration

    return {
        "idea": idea,
        "mood": mood,
        "genre": genre,
        "duration": duration,
        "segments": segments,
        "music_structure": "build_to_climax",
    }


# ============================================================================
# Main Trailer Generator
# ============================================================================

class PrototypeTrailerGenerator:
    """Generates a prototype trailer with colored rectangles and AI music."""

    def __init__(self, config: Config, output_dir: str = "./output"):
        self.config = config
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Services - use Fal backend if available (no terms acceptance required)
        if config.use_fal_backend():
            logger.info("prototype_generator.using_fal_backend")
            self.music_gen = FalMusicGenerationService(
                api_key=config.fal_api_key,
                output_dir=str(self.output_dir / "music"),
            )
        else:
            self.music_gen = MusicGenerationService(
                api_key=config.get_music_api_key(),
                output_dir=str(self.output_dir / "music"),
            )
        self.music_analysis = MusicAnalysisService()
        self.assembly = AssemblyService()
        self.audio_mixer = AudioMixer()
        self.clip_gen = ColorClipGenerator(output_dir=str(self.output_dir / "clips"))

    async def connect(self):
        """Initialize all services."""
        await self.music_gen.connect()
        await self.music_analysis.connect()
        await self.assembly.connect()
        await self.audio_mixer.connect()
        await self.clip_gen.connect()
        logger.info("prototype_generator.connected")

    async def close(self):
        """Clean up services."""
        await self.music_gen.close()
        await self.music_analysis.close()
        await self.assembly.close()
        await self.audio_mixer.close()
        await self.clip_gen.close()
        logger.info("prototype_generator.closed")

    async def generate(
        self,
        idea: str,
        mood: str = None,
        duration: int = 30,
        mock_mode: bool = False,
        existing_music: str = None,
    ) -> str:
        """
        Generate a complete prototype trailer.

        Args:
            idea: The movie/show concept
            mood: Optional mood override (epic, tense, uplifting, etc.)
            duration: Trailer duration in seconds
            mock_mode: If True, generate silent placeholder audio
            existing_music: Path to existing audio file to use

        Returns:
            Path to the final trailer video
        """
        logger.info("trailer.starting", idea=idea, mood=mood, duration=duration, mock=mock_mode)

        # Step 1: Plan the trailer
        logger.info("trailer.step", step="1/6", action="Planning trailer structure")
        plan = plan_trailer_from_idea(idea, mood, duration)
        logger.info("trailer.planned", mood=plan["mood"], genre=plan["genre"])

        # Step 2: Generate or load music
        if existing_music:
            logger.info("trailer.step", step="2/6", action="Using existing music file")
            music_path = existing_music
        elif mock_mode:
            logger.info("trailer.step", step="2/6", action="Generating mock audio")
            music_path = await self._generate_mock_audio(plan)
        else:
            logger.info("trailer.step", step="2/6", action="Generating AI music")
            music_track = await self._generate_music(plan)
            music_path = music_track.file_path

        logger.info("trailer.music_ready", path=music_path)

        # Step 3: Analyze music
        logger.info("trailer.step", step="3/6", action="Analyzing music")
        analysis = await self.music_analysis.analyze(music_path)
        logger.info(
            "trailer.analysis_complete",
            tempo=analysis.tempo,
            beats=len(analysis.beats),
            segments=len(analysis.segments),
        )

        # Step 4: Generate colored clips
        logger.info("trailer.step", step="4/6", action="Generating visual segments")
        clip_paths = await self._generate_clips(plan, analysis)
        logger.info("trailer.clips_ready", count=len(clip_paths))

        # Step 5: Mix audio with professional processing
        logger.info("trailer.step", step="5/6", action="Mixing audio")
        mixed_audio_path = await self._mix_audio(music_path, analysis, plan)
        logger.info("trailer.audio_mixed", path=mixed_audio_path)

        # Step 6: Assemble final trailer
        logger.info("trailer.step", step="6/6", action="Assembling final video")
        output_path = await self._assemble_trailer(clip_paths, mixed_audio_path, plan)
        logger.info("trailer.complete", output=output_path)

        return output_path

    async def _generate_music(self, plan: dict):
        """Generate music based on the trailer plan."""
        # Map plan mood/genre to MusicMood/MusicGenre enums
        mood_map = {
            "epic": MusicMood.EPIC,
            "tense": MusicMood.TENSE,
            "uplifting": MusicMood.UPLIFTING,
            "emotional": MusicMood.MELANCHOLIC,
            "romantic": MusicMood.ROMANTIC,
            "intense": MusicMood.ACTION,  # Map intense to action
            "mysterious": MusicMood.MYSTERIOUS,
            "dark": MusicMood.DARK,
            "hopeful": MusicMood.HOPEFUL,
        }
        genre_map = {
            "cinematic": MusicGenre.CINEMATIC,
            "orchestral": MusicGenre.ORCHESTRAL,
            "electronic": MusicGenre.ELECTRONIC,
            "hip_hop": MusicGenre.HIP_HOP,
            "ambient": MusicGenre.AMBIENT,
        }

        mood = mood_map.get(plan["mood"], MusicMood.EPIC)
        genre = genre_map.get(plan["genre"], MusicGenre.CINEMATIC)

        return await self.music_gen.generate_trailer_music(
            mood=mood,
            genre=genre,
            duration_seconds=plan["duration"],
            structure=plan["music_structure"],
        )

    async def _generate_mock_audio(self, plan: dict) -> str:
        """Generate a simple mock audio track for testing.

        Creates a sine wave tone that varies by segment for visual feedback.
        """
        import subprocess

        # Ensure output directory exists
        self.output_dir.mkdir(parents=True, exist_ok=True)
        output_path = str(self.output_dir / "mock_audio.wav")
        duration = plan["duration"]

        # Generate a simple rising tone audio using FFmpeg lavfi
        # This creates a basic audio that rises in pitch - good for testing
        cmd = [
            "ffmpeg", "-y",
            "-f", "lavfi",
            "-i", f"sine=frequency=220:duration={duration}",
            "-af", "volume=0.3,afade=t=in:st=0:d=1,afade=t=out:st={0}:d=2".format(duration - 2),
            "-c:a", "pcm_s16le",
            "-ar", "44100",
            "-ac", "2",
            output_path,
        ]

        logger.info("mock_audio.generating", duration=duration)

        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            logger.error("mock_audio.failed", stderr=proc.stderr[-200:])
            raise RuntimeError(f"Failed to generate mock audio: {proc.stderr[-200:]}")

        logger.info("mock_audio.complete", path=output_path)
        return output_path

    async def _generate_clips(self, plan: dict, analysis) -> list[str]:
        """Generate colored clips synced to music beats."""
        palette = get_palette_for_mood(plan["mood"])

        # Build cut points from multiple sources
        cut_points = self._build_cut_points(analysis)

        logger.info("clips.using_beat_mode", cut_count=len(cut_points) - 1)

        clips = []
        for i in range(len(cut_points) - 1):
            start = cut_points[i]
            end = cut_points[i + 1]
            duration = end - start

            # Get energy at this point to influence color selection
            energy = analysis.get_energy_at(start)

            # Select color based on position and energy
            # Higher energy = later colors in palette (typically more intense)
            color_idx = int(energy * (len(palette) - 1))
            # Add some variation based on clip index
            color_idx = (color_idx + i) % len(palette)
            color = palette[color_idx]

            # Get segment name for label
            segment = analysis.get_segment_at(start)
            label = segment.name.upper() if segment else f"CUT {i+1}"

            clips.append(ColorClip(
                color=color,
                duration=duration,
                label=label,
            ))

        logger.info("clips.generated", count=len(clips))
        return await self.clip_gen.generate_batch(clips)

    def _build_cut_points(self, analysis) -> list[float]:
        """Build cut points from beats, filling gaps with tempo-based cuts."""
        duration = analysis.duration
        tempo = analysis.tempo or 90.0  # Default tempo if not detected

        # Calculate beat interval from tempo
        beat_interval = 60.0 / tempo

        # For trailers, cut every 2 beats feels good (not too frenetic)
        cut_interval = beat_interval * 2

        # Start with detected beats
        detected_beats = [b.timestamp for b in analysis.beats] if analysis.beats else []

        # Generate tempo-based cuts for the entire track
        tempo_cuts = []
        t = 0.0
        while t < duration:
            tempo_cuts.append(t)
            t += cut_interval

        # Merge: use detected beats where available, tempo cuts elsewhere
        # A detected beat "claims" the surrounding region
        all_cuts = set([0.0])

        for tc in tempo_cuts:
            # Check if there's a detected beat near this tempo cut
            nearby_beat = None
            for db in detected_beats:
                if abs(db - tc) < cut_interval * 0.4:  # Within 40% of interval
                    nearby_beat = db
                    break

            if nearby_beat is not None:
                all_cuts.add(nearby_beat)
            else:
                all_cuts.add(tc)

        # Add end point
        all_cuts.add(duration)

        # Sort and filter very short clips
        cut_points = sorted(all_cuts)

        # Filter out clips shorter than 0.5s
        filtered = [cut_points[0]]
        for cp in cut_points[1:]:
            if cp - filtered[-1] >= 0.5:
                filtered.append(cp)

        # Ensure we end at the right time
        if filtered[-1] < duration - 0.1:
            filtered.append(duration)

        logger.info(
            "clips.cut_points_built",
            detected_beats=len(detected_beats),
            tempo_cuts=len(tempo_cuts),
            final_cuts=len(filtered),
        )

        return filtered

    async def _generate_segment_clips(self, plan: dict, analysis, palette: list[str]) -> list[str]:
        """Fallback: generate clips based on segments only."""
        if analysis.segments:
            segments = [
                {
                    "name": seg.name,
                    "start_time": seg.start_time,
                    "end_time": seg.end_time,
                }
                for seg in analysis.segments
            ]
        else:
            segments = plan["segments"]

        clips = []
        for i, seg in enumerate(segments):
            duration = seg["end_time"] - seg["start_time"]
            color = palette[i % len(palette)]

            clips.append(ColorClip(
                color=color,
                duration=duration,
                label=seg["name"].upper(),
            ))

        return await self.clip_gen.generate_batch(clips)

    async def _mix_audio(self, music_path: str, analysis, plan: dict) -> str:
        """Mix audio with professional trailer processing."""
        output_path = str(self.output_dir / "audio_mixed.wav")

        # Create volume envelope based on segments
        envelope = self._create_trailer_envelope(analysis, plan)

        # Create audio track with envelope
        music_track = AudioTrack(
            source_path=music_path,
            name="music",
            volume_envelope=envelope,
            fade_in=0.5,
            fade_out=1.5,
            effects=[
                # Slight compression on the music track
                AudioEffect(AudioEffectType.COMPRESSOR, {
                    "threshold": -24,
                    "ratio": 2,
                    "attack": 20,
                    "release": 200,
                    "makeup": 2,
                }),
            ],
        )

        # Master effects chain for trailer punch
        master_effects = [
            # High-pass to clean up rumble
            AudioEffect(AudioEffectType.HIGH_PASS, {"frequency": 35}),
            # EQ for trailer presence
            AudioEffect(AudioEffectType.EQ, {
                "low_gain": 3,      # Boost sub bass
                "mid_gain": 1,      # Slight mid presence
                "high_gain": 2,     # Air/sparkle
            }),
            # Master compression for loudness
            AudioEffect(AudioEffectType.COMPRESSOR, {
                "threshold": -12,
                "ratio": 3,
                "attack": 10,
                "release": 150,
                "makeup": 4,
            }),
            # Final limiter for protection
            AudioEffect(AudioEffectType.LIMITER, {"limit": -0.5}),
        ]

        # Mix specification
        mix_spec = MixSpec(
            music_track=music_track,
            sound_effects=[],  # Could add whooshes/impacts here
            master_effects=master_effects,
            output_path=output_path,
            duration=plan["duration"],
        )

        return await self.audio_mixer.mix(mix_spec)

    def _create_trailer_envelope(self, analysis, plan: dict) -> list[VolumePoint]:
        """Create volume automation curve for trailer feel."""
        envelope = []
        duration = plan["duration"]

        # Use analyzed segments if available
        if analysis.segments:
            segments = [
                {
                    "name": seg.name,
                    "start_time": seg.start_time,
                    "end_time": seg.end_time,
                }
                for seg in analysis.segments
            ]
        else:
            segments = plan["segments"]

        for seg in segments:
            start = seg["start_time"]
            end = seg["end_time"]
            name = seg["name"].lower()

            # Segment-specific volume shaping
            if name == "intro":
                # Start quiet, build up
                envelope.append(VolumePoint(timestamp=start, volume=0.5))
                envelope.append(VolumePoint(timestamp=start + (end - start) * 0.5, volume=0.7))
                envelope.append(VolumePoint(timestamp=end, volume=0.85))

            elif name == "build":
                # Steady increase with slight pumping
                envelope.append(VolumePoint(timestamp=start, volume=0.85))
                envelope.append(VolumePoint(timestamp=start + (end - start) * 0.3, volume=0.9))
                envelope.append(VolumePoint(timestamp=start + (end - start) * 0.6, volume=0.95))
                envelope.append(VolumePoint(timestamp=end, volume=1.0))

            elif name == "climax":
                # Full power with slight swell
                envelope.append(VolumePoint(timestamp=start, volume=1.0))
                # Push slightly above unity for impact
                envelope.append(VolumePoint(timestamp=start + (end - start) * 0.5, volume=1.15))
                envelope.append(VolumePoint(timestamp=end - 0.5, volume=1.1))
                envelope.append(VolumePoint(timestamp=end, volume=0.9))

            elif name in ("outro", "resolve"):
                # Dramatic drop then settle
                envelope.append(VolumePoint(timestamp=start, volume=0.9))
                envelope.append(VolumePoint(timestamp=start + 0.5, volume=0.7))
                envelope.append(VolumePoint(timestamp=end, volume=0.4))

            else:
                # Default: unity gain
                envelope.append(VolumePoint(timestamp=start, volume=1.0))
                envelope.append(VolumePoint(timestamp=end, volume=1.0))

        return envelope

    async def _assemble_trailer(
        self,
        clip_paths: list[str],
        audio_path: str,
        plan: dict,
    ) -> str:
        """Assemble the final trailer video."""
        output_path = str(self.output_dir / "trailer_prototype.mp4")

        # Create clip specs with crossfade transitions
        clips = []
        for i, path in enumerate(clip_paths):
            transition = TransitionType.CROSSFADE if i > 0 else TransitionType.CUT
            clips.append(ClipSpec(
                source_path=path,
                transition=transition,
                transition_duration=0.3,
            ))

        # Audio spec
        audio = AudioSpec(
            source_path=audio_path,
            volume=1.0,  # Already mixed
            fade_in=0.0,  # Already applied in mix
            fade_out=0.0,
        )

        # Assembly spec
        spec = AssemblySpec(
            clips=clips,
            audio=audio,
            output_path=output_path,
            resolution=(1920, 1080),
            fps=30.0,
            fade_in=0.5,
            fade_out=1.0,
        )

        result = await self.assembly.assemble(spec)

        if not result.success:
            raise RuntimeError(f"Assembly failed: {result.error}")

        return result.output_path


# ============================================================================
# CLI
# ============================================================================

async def main():
    parser = argparse.ArgumentParser(
        description="Generate a prototype trailer with AI music and colored visuals"
    )
    parser.add_argument(
        "--idea", "-i",
        required=True,
        help="The movie/show concept (e.g., 'A sci-fi thriller about AI awakening')"
    )
    parser.add_argument(
        "--mood", "-m",
        choices=["epic", "tense", "uplifting", "emotional", "romantic", "intense", "mysterious"],
        help="Override the auto-detected mood"
    )
    parser.add_argument(
        "--duration", "-d",
        type=int,
        default=30,
        help="Trailer duration in seconds (default: 30)"
    )
    parser.add_argument(
        "--output-dir", "-o",
        default="./output",
        help="Output directory (default: ./output)"
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Use mock audio instead of ElevenLabs (for testing)"
    )
    parser.add_argument(
        "--music-file",
        help="Use existing audio file instead of generating"
    )

    args = parser.parse_args()

    # Check for API keys (not required in mock mode)
    api_key = os.environ.get("ELEVENLABS_API_KEY", "")
    music_api_key = os.environ.get("ELEVENLABS_MUSIC_API_KEY", "")
    fal_api_key = os.environ.get("FAL_API_KEY", "")

    if not api_key and not music_api_key and not fal_api_key and not args.mock and not args.music_file:
        print("Error: No music generation API key found")
        print("Set one of: ELEVENLABS_API_KEY, ELEVENLABS_MUSIC_API_KEY, or FAL_API_KEY in .env")
        print("Or use --mock for testing without music generation")
        sys.exit(1)

    # Create config
    config = Config(
        elevenlabs_api_key=api_key or "mock_key",
        elevenlabs_music_api_key=music_api_key,
        fal_api_key=fal_api_key,
        music_output_dir=str(Path(args.output_dir) / "music"),
    )

    # Generate trailer
    generator = PrototypeTrailerGenerator(config, args.output_dir)

    try:
        await generator.connect()
        output_path = await generator.generate(
            idea=args.idea,
            mood=args.mood,
            duration=args.duration,
            mock_mode=args.mock,
            existing_music=args.music_file,
        )
        print(f"\n{'='*60}")
        print(f"Trailer generated successfully!")
        print(f"Output: {output_path}")
        print(f"{'='*60}\n")

    finally:
        await generator.close()


if __name__ == "__main__":
    asyncio.run(main())
