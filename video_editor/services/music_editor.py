"""Music editing service for creative audio manipulation.

This service provides building blocks for editing music tracks:
- Extract sections from longer pieces
- Splice multiple sections together
- Crossfade between sections
- Time-stretch or compress sections
- Add silence, risers, or hits

An agent can use these tools creatively to craft a trailer's audio arc
from a longer source track.
"""

import asyncio
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import structlog

logger = structlog.get_logger(__name__)


@dataclass
class AudioSection:
    """A section extracted from or to be placed in an audio track.

    Attributes:
        source_path: Path to the source audio file
        start_time: Start time in the source (seconds)
        end_time: End time in the source (seconds)
        label: Optional label for this section (e.g., "intro", "drop", "outro")

    The section represents audio from start_time to end_time in the source.
    """
    source_path: str
    start_time: float
    end_time: float
    label: Optional[str] = None

    @property
    def duration(self) -> float:
        return self.end_time - self.start_time


@dataclass
class SpliceSpec:
    """Specification for splicing multiple sections together.

    Attributes:
        sections: List of AudioSections to splice in order
        crossfade_duration: Duration of crossfade between sections (0 for hard cuts)
        output_format: Output audio format (wav, mp3, etc.)
    """
    sections: list[AudioSection]
    crossfade_duration: float = 0.5
    output_format: str = "wav"

    @property
    def total_duration(self) -> float:
        """Calculate total duration accounting for crossfades."""
        if not self.sections:
            return 0.0
        total = sum(s.duration for s in self.sections)
        # Subtract crossfade overlaps
        overlaps = (len(self.sections) - 1) * self.crossfade_duration
        return max(0, total - overlaps)


@dataclass
class TimeStretchSpec:
    """Specification for time-stretching audio.

    Attributes:
        source_path: Path to source audio
        target_duration: Desired output duration in seconds
        preserve_pitch: Whether to preserve pitch while stretching
    """
    source_path: str
    target_duration: float
    preserve_pitch: bool = True


class MusicEditor:
    """Service for creative music editing.

    Provides tools for an agent to edit longer music tracks into
    trailer-appropriate lengths and structures.

    Example workflow:
        1. Generate 2-minute track
        2. Analyze to find interesting sections
        3. Extract intro (0-15s), a build (45-60s), climax (90-105s)
        4. Splice them together with crossfades
        5. Result: 45s of edited music with intentional arc
    """

    def __init__(self, output_dir: str = "./output/music"):
        self.output_dir = Path(output_dir)
        # Don't create dir here - let _setup_project_dir handle it
        self._temp_dir: Optional[tempfile.TemporaryDirectory] = None

    async def connect(self) -> None:
        """Initialize the service."""
        self._temp_dir = tempfile.TemporaryDirectory(prefix="music_edit_")
        logger.info("music_editor.connected")

    async def close(self) -> None:
        """Clean up resources."""
        if self._temp_dir:
            self._temp_dir.cleanup()
            self._temp_dir = None
        logger.info("music_editor.closed")

    async def extract_section(
        self,
        source_path: str,
        start_time: float,
        end_time: float,
        output_path: Optional[str] = None,
        fade_in: float = 0.0,
        fade_out: float = 0.0,
    ) -> str:
        """Extract a section from an audio file.

        Args:
            source_path: Path to source audio
            start_time: Start time in seconds
            end_time: End time in seconds
            output_path: Optional output path (auto-generated if not provided)
            fade_in: Fade in duration at start
            fade_out: Fade out duration at end

        Returns:
            Path to extracted audio file
        """
        if output_path is None:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            output_path = str(self.output_dir / f"section_{start_time:.1f}_{end_time:.1f}.wav")

        duration = end_time - start_time

        # Build filter chain
        filters = []
        if fade_in > 0:
            filters.append(f"afade=t=in:st=0:d={fade_in}")
        if fade_out > 0:
            fade_start = duration - fade_out
            filters.append(f"afade=t=out:st={fade_start}:d={fade_out}")

        filter_str = ",".join(filters) if filters else None

        cmd = [
            "ffmpeg", "-y",
            "-ss", str(start_time),
            "-t", str(duration),
            "-i", source_path,
        ]

        if filter_str:
            cmd.extend(["-af", filter_str])

        cmd.extend(["-c:a", "pcm_s16le", output_path])

        logger.info(
            "music_editor.extracting",
            source=source_path,
            start=start_time,
            end=end_time,
            duration=duration,
        )

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()

        if proc.returncode != 0:
            raise RuntimeError(f"Extract failed: {stderr.decode()[-500:]}")

        logger.info("music_editor.extracted", output=output_path)
        return output_path

    async def splice(
        self,
        spec: SpliceSpec,
        output_path: Optional[str] = None,
    ) -> str:
        """Splice multiple audio sections together.

        Args:
            spec: SpliceSpec defining sections and crossfade settings
            output_path: Optional output path

        Returns:
            Path to spliced audio file
        """
        if not spec.sections:
            raise ValueError("No sections to splice")

        if len(spec.sections) == 1:
            # Single section - just extract it
            s = spec.sections[0]
            return await self.extract_section(s.source_path, s.start_time, s.end_time, output_path)

        if output_path is None:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            output_path = str(self.output_dir / f"spliced_{len(spec.sections)}sections.wav")

        # Extract each section to temp files
        temp_files = []
        for i, section in enumerate(spec.sections):
            temp_path = f"{self._temp_dir.name}/section_{i}.wav"
            await self.extract_section(
                section.source_path,
                section.start_time,
                section.end_time,
                temp_path,
            )
            temp_files.append(temp_path)

        # Build complex filter for crossfading
        if spec.crossfade_duration > 0:
            output_path = await self._splice_with_crossfade(temp_files, spec.crossfade_duration, output_path)
        else:
            output_path = await self._splice_concat(temp_files, output_path)

        logger.info(
            "music_editor.spliced",
            sections=len(spec.sections),
            total_duration=spec.total_duration,
            output=output_path,
        )

        return output_path

    async def _splice_with_crossfade(
        self,
        files: list[str],
        crossfade: float,
        output_path: str,
    ) -> str:
        """Splice files with crossfade transitions."""
        # Build ffmpeg command with acrossfade filters
        inputs = []
        for f in files:
            inputs.extend(["-i", f])

        # Build filter chain: [0][1]acrossfade=d=X[a0];[a0][2]acrossfade=d=X[a1];...
        filter_parts = []
        for i in range(len(files) - 1):
            if i == 0:
                prev = "[0:a][1:a]"
            else:
                prev = f"[a{i-1}][{i+1}:a]"

            if i == len(files) - 2:
                out = "[outa]"
            else:
                out = f"[a{i}]"

            filter_parts.append(f"{prev}acrossfade=d={crossfade}{out}")

        filter_complex = ";".join(filter_parts)

        cmd = [
            "ffmpeg", "-y",
            *inputs,
            "-filter_complex", filter_complex,
            "-map", "[outa]",
            "-c:a", "pcm_s16le",
            output_path,
        ]

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()

        if proc.returncode != 0:
            raise RuntimeError(f"Splice failed: {stderr.decode()[-500:]}")

        return output_path

    async def _splice_concat(self, files: list[str], output_path: str) -> str:
        """Splice files with hard cuts (no crossfade)."""
        # Create concat list file
        list_path = f"{self._temp_dir.name}/concat_list.txt"
        with open(list_path, "w") as f:
            for file_path in files:
                f.write(f"file '{file_path}'\n")

        cmd = [
            "ffmpeg", "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", list_path,
            "-c:a", "pcm_s16le",
            output_path,
        ]

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()

        if proc.returncode != 0:
            raise RuntimeError(f"Concat failed: {stderr.decode()[-500:]}")

        return output_path

    async def time_stretch(
        self,
        source_path: str,
        target_duration: float,
        output_path: Optional[str] = None,
        preserve_pitch: bool = True,
    ) -> str:
        """Time-stretch audio to a target duration.

        Useful for making a section fit a specific timing without
        changing the pitch (or with pitch change if desired).

        Args:
            source_path: Path to source audio
            target_duration: Desired duration in seconds
            output_path: Optional output path
            preserve_pitch: If True, preserve pitch while stretching

        Returns:
            Path to stretched audio file
        """
        if output_path is None:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            output_path = str(self.output_dir / f"stretched_{target_duration:.1f}s.wav")

        # Get source duration
        probe_cmd = [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            source_path,
        ]

        proc = await asyncio.create_subprocess_exec(
            *probe_cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, _ = await proc.communicate()
        source_duration = float(stdout.decode().strip())

        # Calculate tempo change
        tempo = source_duration / target_duration

        if preserve_pitch:
            # Use rubberband or atempo filter
            # atempo only supports 0.5-2.0 range, chain if needed
            filter_str = self._build_atempo_filter(tempo)
        else:
            # Simple speed change (affects pitch)
            filter_str = f"asetrate=44100*{tempo},aresample=44100"

        cmd = [
            "ffmpeg", "-y",
            "-i", source_path,
            "-af", filter_str,
            "-c:a", "pcm_s16le",
            output_path,
        ]

        logger.info(
            "music_editor.stretching",
            source_duration=source_duration,
            target_duration=target_duration,
            tempo_factor=tempo,
        )

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()

        if proc.returncode != 0:
            raise RuntimeError(f"Time stretch failed: {stderr.decode()[-500:]}")

        logger.info("music_editor.stretched", output=output_path)
        return output_path

    def _build_atempo_filter(self, tempo: float) -> str:
        """Build atempo filter chain for arbitrary tempo changes.

        atempo only supports 0.5-2.0 range, so we chain multiple
        filters for larger changes.
        """
        filters = []
        remaining = tempo

        while remaining > 2.0:
            filters.append("atempo=2.0")
            remaining /= 2.0
        while remaining < 0.5:
            filters.append("atempo=0.5")
            remaining /= 0.5

        filters.append(f"atempo={remaining}")
        return ",".join(filters)

    async def add_silence(
        self,
        duration: float,
        output_path: Optional[str] = None,
        sample_rate: int = 44100,
    ) -> str:
        """Generate a silent audio clip.

        Useful for adding pauses or padding in a splice.

        Args:
            duration: Duration of silence in seconds
            output_path: Optional output path
            sample_rate: Audio sample rate

        Returns:
            Path to silent audio file
        """
        if output_path is None:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            output_path = str(self.output_dir / f"silence_{duration:.1f}s.wav")

        cmd = [
            "ffmpeg", "-y",
            "-f", "lavfi",
            "-i", f"anullsrc=r={sample_rate}:cl=stereo",
            "-t", str(duration),
            "-c:a", "pcm_s16le",
            output_path,
        ]

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()

        if proc.returncode != 0:
            raise RuntimeError(f"Silence generation failed: {stderr.decode()[-500:]}")

        return output_path

    # Alias for backwards compatibility
    async def generate_silence(self, duration: float, output_path: Optional[str] = None) -> str:
        """Alias for add_silence."""
        return await self.add_silence(duration, output_path)

    async def add_riser(
        self,
        duration: float,
        output_path: Optional[str] = None,
        start_freq: float = 100,
        end_freq: float = 2000,
    ) -> str:
        """Generate a rising tone (riser/sweep).

        Common trailer technique for building tension before a drop.

        Args:
            duration: Duration in seconds
            output_path: Optional output path
            start_freq: Starting frequency in Hz
            end_freq: Ending frequency in Hz

        Returns:
            Path to riser audio file
        """
        if output_path is None:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            output_path = str(self.output_dir / f"riser_{duration:.1f}s.wav")

        # Generate sine sweep with volume envelope
        cmd = [
            "ffmpeg", "-y",
            "-f", "lavfi",
            "-i", f"sine=f={start_freq}:f_end={end_freq}:d={duration}",
            "-af", f"volume='0.3*(t/{duration})':eval=frame,afade=t=in:d=0.1,afade=t=out:st={duration-0.1}:d=0.1",
            "-c:a", "pcm_s16le",
            output_path,
        ]

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()

        if proc.returncode != 0:
            raise RuntimeError(f"Riser generation failed: {stderr.decode()[-500:]}")

        logger.info("music_editor.riser_created", duration=duration, output=output_path)
        return output_path

    async def add_hit(
        self,
        output_path: Optional[str] = None,
        intensity: str = "medium",
    ) -> str:
        """Generate an impact/boom sound.

        Classic trailer technique for punctuating moments - title reveals,
        scene transitions, action beats.

        Args:
            output_path: Optional output path
            intensity: "light", "medium", or "heavy"

        Returns:
            Path to hit audio file
        """
        if output_path is None:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            output_path = str(self.output_dir / f"hit_{intensity}.wav")

        # Configure based on intensity
        # Higher base volumes + normalization = SFX that punch through the mix
        configs = {
            "light": {"freq": 80, "duration": 0.3, "attack_mult": 3},
            "medium": {"freq": 60, "duration": 0.5, "attack_mult": 4},
            "heavy": {"freq": 40, "duration": 0.8, "attack_mult": 5},
        }
        cfg = configs.get(intensity, configs["medium"])

        # Generate low-frequency impact with fast attack and decay
        # Using sine wave with exponential decay, then NORMALIZE to -3dB
        # The attack_mult boosts the initial transient for punch
        cmd = [
            "ffmpeg", "-y",
            "-f", "lavfi",
            "-i", f"sine=frequency={cfg['freq']}:duration={cfg['duration']}",
            "-af", (
                # Exponential decay envelope with boosted attack
                f"volume='{cfg['attack_mult']}*exp(-4*t/{cfg['duration']})':eval=frame,"
                # Shape the sound
                f"lowpass=f=150,highpass=f=20,"
                # Quick fade in/out to avoid clicks
                f"afade=t=in:d=0.005,afade=t=out:st={cfg['duration']-0.03}:d=0.03,"
                # NORMALIZE to -3dB so it's audible against music
                "loudnorm=I=-14:TP=-3:LRA=7"
            ),
            "-c:a", "pcm_s16le",
            output_path,
        ]

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()

        if proc.returncode != 0:
            raise RuntimeError(f"Hit generation failed: {stderr.decode()[-500:]}")

        logger.info("music_editor.hit_created", intensity=intensity, output=output_path)
        return output_path

    async def add_whoosh(
        self,
        duration: float = 0.5,
        output_path: Optional[str] = None,
        direction: str = "left_to_right",
    ) -> str:
        """Generate a whoosh/swoosh transition sound.

        Used for scene transitions, accompanying visual swooshes, or
        adding movement to cuts.

        Args:
            duration: Duration in seconds (0.3-1.0 typical)
            output_path: Optional output path
            direction: "left_to_right", "right_to_left", or "center"

        Returns:
            Path to whoosh audio file
        """
        if output_path is None:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            output_path = str(self.output_dir / f"whoosh_{duration:.1f}s.wav")

        # Whoosh: pink noise with volume envelope that swells and fades
        # Using a bandpass filter centered at ~1kHz for that "air movement" sound
        # The volume envelope creates the whoosh sensation
        fade_out_start = max(0.01, duration - 0.1)
        cmd = [
            "ffmpeg", "-y",
            "-f", "lavfi",
            "-i", f"anoisesrc=d={duration}:c=pink:a=1.0",
            "-af", (
                # Bandpass around 800-2500Hz for "air" sound
                "highpass=f=400:width_type=o:width=1.5,"
                "lowpass=f=3000:width_type=o:width=1.5,"
                # Volume envelope: swell up then fade - creates the whoosh
                f"volume='2*sin(PI*t/{duration})^0.7':eval=frame,"
                f"afade=t=in:d=0.03,afade=t=out:st={fade_out_start}:d=0.1,"
                # NORMALIZE to -6dB so it's audible in the mix
                "loudnorm=I=-16:TP=-6:LRA=7"
            ),
            "-c:a", "pcm_s16le",
            output_path,
        ]

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()

        if proc.returncode != 0:
            raise RuntimeError(f"Whoosh generation failed: {stderr.decode()[-500:]}")

        logger.info("music_editor.whoosh_created", duration=duration, output=output_path)
        return output_path

    async def add_suckback(
        self,
        duration: float = 1.0,
        output_path: Optional[str] = None,
    ) -> str:
        """Generate a suckback/reverse tension sound.

        The "inhale before the hit" - builds anticipation right before
        an impact. Often used as: suckback → hit → title card.

        Args:
            duration: Duration in seconds (0.5-2.0 typical)
            output_path: Optional output path

        Returns:
            Path to suckback audio file
        """
        if output_path is None:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            output_path = str(self.output_dir / f"suckback_{duration:.1f}s.wav")

        # Suckback: descending tone with rising volume
        # Creates a "pulling in" / "inhale" sensation before a hit
        # Use aevalsrc for a frequency sweep from ~1500Hz down to ~150Hz
        fade_out_start = max(0.01, duration - 0.02)

        # Frequency sweep expression: starts at 1500Hz, ends at 150Hz
        freq_expr = f"sin(2*PI*(1500-1350*t/{duration})*t)"

        cmd = [
            "ffmpeg", "-y",
            "-f", "lavfi",
            "-i", f"aevalsrc='{freq_expr}':d={duration}:s=44100",
            "-f", "lavfi",
            "-i", f"anoisesrc=d={duration}:c=pink:a=0.3",
            "-filter_complex", (
                # Sine sweep: volume rises throughout (building tension)
                f"[0:a]volume='1.5*(t/{duration})^1.5':eval=frame[s];"
                # Noise: filtered and rising volume for texture
                f"[1:a]highpass=f=300,lowpass=f=1500,"
                f"volume='0.8*(t/{duration})^2':eval=frame[n];"
                # Mix them together
                f"[s][n]amix=inputs=2:duration=shortest,"
                f"afade=t=in:d=0.05,afade=t=out:st={fade_out_start}:d=0.02,"
                # NORMALIZE to -6dB so it builds tension audibly
                "loudnorm=I=-16:TP=-6:LRA=7[out]"
            ),
            "-map", "[out]",
            "-c:a", "pcm_s16le",
            output_path,
        ]

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()

        if proc.returncode != 0:
            raise RuntimeError(f"Suckback generation failed: {stderr.decode()[-500:]}")

        logger.info("music_editor.suckback_created", duration=duration, output=output_path)
        return output_path

    async def add_drone(
        self,
        duration: float = 5.0,
        output_path: Optional[str] = None,
        tone: str = "dark",
    ) -> str:
        """Generate an ambient drone/pad sound.

        Foundation layer that sets mood and fills sonic space.
        Used underneath dialogue, quiet moments, or throughout trailer.

        Args:
            duration: Duration in seconds
            output_path: Optional output path
            tone: "dark", "neutral", or "bright"

        Returns:
            Path to drone audio file
        """
        if output_path is None:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            output_path = str(self.output_dir / f"drone_{tone}_{duration:.1f}s.wav")

        # Configure based on tone
        configs = {
            "dark": {"base_freq": 55, "harmonics": [1, 0.5, 0.3], "filter_freq": 400},
            "neutral": {"base_freq": 110, "harmonics": [1, 0.4, 0.2], "filter_freq": 800},
            "bright": {"base_freq": 220, "harmonics": [1, 0.3, 0.15], "filter_freq": 2000},
        }
        cfg = configs.get(tone, configs["dark"])

        # Generate layered sine waves with slow modulation
        freq = cfg["base_freq"]
        fade_dur = min(2, duration / 4)
        cmd = [
            "ffmpeg", "-y",
            "-f", "lavfi",
            "-i", f"sine=frequency={freq}:duration={duration}",
            "-f", "lavfi",
            "-i", f"sine=frequency={freq*2}:duration={duration}",
            "-f", "lavfi",
            "-i", f"sine=frequency={freq*3}:duration={duration}",
            "-filter_complex", (
                # Mix harmonics with volumes (boosted for audibility)
                f"[0:a]volume={cfg['harmonics'][0] * 0.8}[h1];"
                f"[1:a]volume={cfg['harmonics'][1] * 0.8}[h2];"
                f"[2:a]volume={cfg['harmonics'][2] * 0.8}[h3];"
                f"[h1][h2][h3]amix=inputs=3:duration=longest,"
                # Add subtle modulation and filtering
                f"tremolo=f=0.5:d=0.3,"
                f"lowpass=f={cfg['filter_freq']},"
                # Fade in/out
                f"afade=t=in:d={fade_dur},afade=t=out:st={duration-fade_dur}:d={fade_dur},"
                # NORMALIZE to -12dB (drones should be subtle but audible)
                "loudnorm=I=-20:TP=-12:LRA=7[out]"
            ),
            "-map", "[out]",
            "-c:a", "pcm_s16le",
            output_path,
        ]

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()

        if proc.returncode != 0:
            raise RuntimeError(f"Drone generation failed: {stderr.decode()[-500:]}")

        logger.info("music_editor.drone_created", tone=tone, duration=duration, output=output_path)
        return output_path

    async def get_duration(self, audio_path: str) -> float:
        """Get the duration of an audio file in seconds."""
        cmd = [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            audio_path,
        ]
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, _ = await proc.communicate()
        return float(stdout.decode().strip())

    async def mix_sfx(
        self,
        music_path: str,
        sfx_layers: list[dict],
        output_path: Optional[str] = None,
        duck_music: bool = True,
        duck_amount: float = 0.65,
        duck_attack: float = 0.08,
        duck_release: float = 0.35,
    ) -> str:
        """Mix SFX onto a music track at specific timestamps with optional ducking.

        This is the key to professional trailer sound design - SFX (hits, whooshes)
        are layered on top of music, with the music "ducking" (lowering in volume)
        when SFX play so they punch through.

        Args:
            music_path: Path to the music track
            sfx_layers: List of SFX to layer, each dict with:
                - sfx_path: Path to the SFX file
                - timestamp: When to place the SFX (seconds)
                - volume: Volume level (0.0-1.0, default 1.0)
            output_path: Optional output path
            duck_music: If True, lower music volume when SFX plays
            duck_amount: Music volume during SFX (0.0=silent, 1.0=full, default 0.65)
                         Higher = more subtle. 0.65 means music drops to 65% (subtle)
                         Use 0.4-0.5 for aggressive ducking (big hits)
            duck_attack: How fast to duck (seconds, default 0.08)
                         Slightly slower attack sounds more natural
            duck_release: How fast to un-duck (seconds, default 0.35)
                         Longer release prevents "pumping" artifact

        Returns:
            Path to mixed audio file

        Example:
            mix_sfx(
                music_path="track.wav",
                sfx_layers=[
                    {"sfx_path": "hit.wav", "timestamp": 1.0, "volume": 0.8},
                    {"sfx_path": "whoosh.wav", "timestamp": 5.5, "volume": 0.6},
                    {"sfx_path": "boom.wav", "timestamp": 27.0, "volume": 1.0},
                ],
                duck_music=True,
                duck_amount=0.3,
            )
        """
        if not sfx_layers:
            # No SFX to add, just return original
            return music_path

        if output_path is None:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            # Use predictable name so LLM doesn't have to remember exact filename
            output_path = str(self.output_dir / "mixed_final.wav")

        # Get music duration
        music_duration = await self.get_duration(music_path)

        # Get duration of each SFX
        sfx_durations = []
        for layer in sfx_layers:
            sfx_dur = await self.get_duration(layer["sfx_path"])
            sfx_durations.append(sfx_dur)

        # Build ffmpeg command
        # Inputs: music + all SFX files
        inputs = ["-i", music_path]
        for layer in sfx_layers:
            inputs.extend(["-i", layer["sfx_path"]])

        # Build filter graph
        filter_parts = []

        # Step 1: Apply volume to each SFX and delay it to the right timestamp
        sfx_labels = []
        for i, layer in enumerate(sfx_layers):
            timestamp = layer.get("timestamp", 0)
            volume = layer.get("volume", 1.0)
            delay_ms = int(timestamp * 1000)

            # Delay the SFX to its timestamp and apply volume
            # adelay requires delay in milliseconds
            sfx_label = f"sfx{i}"
            filter_parts.append(
                f"[{i+1}:a]adelay={delay_ms}|{delay_ms},volume={volume}[{sfx_label}]"
            )
            sfx_labels.append(f"[{sfx_label}]")

        # Step 2: If ducking, apply volume envelope to music
        if duck_music and sfx_layers:
            # Build volume expression that ducks at each SFX timestamp
            # Use smooth transitions with attack/release
            duck_expr = self._build_duck_expression(
                sfx_layers, sfx_durations, duck_amount, duck_attack, duck_release
            )
            filter_parts.append(f"[0:a]volume='{duck_expr}':eval=frame[music_ducked]")
            music_label = "[music_ducked]"
        else:
            music_label = "[0:a]"

        # Step 3: Mix everything together
        # IMPORTANT: normalize=0 prevents volume spikes when SFX inputs end
        all_labels = music_label + "".join(sfx_labels)
        num_inputs = 1 + len(sfx_layers)
        filter_parts.append(
            f"{all_labels}amix=inputs={num_inputs}:duration=first:dropout_transition=0:normalize=0[out]"
        )

        filter_complex = ";".join(filter_parts)

        cmd = [
            "ffmpeg", "-y",
            *inputs,
            "-filter_complex", filter_complex,
            "-map", "[out]",
            "-c:a", "pcm_s16le",
            output_path,
        ]

        logger.info(
            "music_editor.mixing_sfx",
            music_path=music_path,
            sfx_count=len(sfx_layers),
            duck_music=duck_music,
        )

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()

        if proc.returncode != 0:
            raise RuntimeError(f"SFX mix failed: {stderr.decode()[-500:]}")

        logger.info(
            "music_editor.sfx_mixed",
            output=output_path,
            sfx_count=len(sfx_layers),
        )
        return output_path

    def _build_duck_expression(
        self,
        sfx_layers: list[dict],
        sfx_durations: list[float],
        duck_amount: float,
        attack: float,
        release: float,
    ) -> str:
        """Build FFmpeg volume expression for ducking at SFX timestamps.

        Creates smooth volume automation that ducks the music when SFX play.
        Uses exponential curves for natural-sounding attack/release.

        Key improvements over linear:
        - Exponential attack: Quick initial duck, then settles
        - Exponential release: Smooth recovery that doesn't "pump"
        - Slight lookahead: Duck starts just before SFX for cleaner transients
        """
        # For each SFX, we need to duck from (timestamp - attack) to (timestamp + duration + release)
        # Volume goes: 1.0 -> duck_amount -> 1.0

        # Build expression using min() of all duck envelopes
        envelope_parts = []

        # Small lookahead so duck is established before SFX transient hits
        lookahead = 0.02  # 20ms

        for i, (layer, sfx_dur) in enumerate(zip(sfx_layers, sfx_durations)):
            ts = layer.get("timestamp", 0)

            # Duck region with lookahead
            start = max(0, ts - attack - lookahead)
            duck_start = ts - lookahead
            duck_end = ts + sfx_dur
            end = ts + sfx_dur + release

            # Envelope shape using exponential curves:
            # t < start: 1.0
            # start <= t < duck_start: exponential decay from 1.0 to duck_amount
            # duck_start <= t < duck_end: duck_amount (sustain)
            # duck_end <= t < end: exponential rise from duck_amount to 1.0
            # t >= end: 1.0

            # Exponential factor for attack (faster initial duck)
            # exp(-3*x) gives nice curve where x goes 0->1
            # For attack: x = (duck_start - t) / attack, inverted so it ducks down

            # Exponential factor for release (smooth recovery)
            # Using (1 - exp(-3*x)) for smooth rise
            # For release: x = (t - duck_end) / release

            # Simplified using pow() for smoother curve:
            # attack: duck + (1-duck) * pow((duck_start-t)/attack, 0.5) - fast initial drop
            # release: duck + (1-duck) * pow((t-duck_end)/release, 2) - slow recovery

            duck_range = 1 - duck_amount

            env = (
                f"if(lt(t,{start}),1,"
                f"if(lt(t,{duck_start}),"
                    # Attack: fast initial duck using sqrt curve (aggressive start, settles)
                    f"{duck_amount}+{duck_range}*pow(({duck_start}-t)/{attack},0.7),"
                f"if(lt(t,{duck_end}),{duck_amount},"
                f"if(lt(t,{end}),"
                    # Release: slow recovery using squared curve (gentle start, accelerates)
                    f"{duck_amount}+{duck_range}*pow((t-{duck_end})/{release},1.5),"
                f"1))))"
            )
            envelope_parts.append(env)

        # Combine all envelopes with min() - the lowest envelope wins
        if len(envelope_parts) == 1:
            return envelope_parts[0]
        else:
            # Chain min() calls: min(env1, min(env2, min(env3, ...)))
            result = envelope_parts[-1]
            for env in reversed(envelope_parts[:-1]):
                result = f"min({env},{result})"
            return result

    async def duck_at(
        self,
        audio_path: str,
        duck_points: list[dict],
        output_path: Optional[str] = None,
    ) -> str:
        """Duck (lower) music volume at specific time ranges.

        Useful for creating space for dialogue, dramatic effect, or emphasis.

        Args:
            audio_path: Path to audio file
            duck_points: List of duck regions, each dict with:
                - start: Start time in seconds
                - end: End time in seconds
                - volume: Volume level during duck (0.0=silent, 1.0=full)
                - attack: Optional fade-in time (default 0.1s)
                - release: Optional fade-out time (default 0.1s)
            output_path: Optional output path

        Returns:
            Path to ducked audio file

        Example:
            duck_at(
                audio_path="track.wav",
                duck_points=[
                    {"start": 5.0, "end": 8.0, "volume": 0.2},  # Quiet for dialogue
                    {"start": 27.0, "end": 29.0, "volume": 0.0},  # Complete silence
                ]
            )
        """
        if not duck_points:
            return audio_path

        if output_path is None:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            output_path = str(self.output_dir / f"ducked_{len(duck_points)}pts.wav")

        # Build volume expression
        volume_expr = self._build_duck_points_expression(duck_points)

        cmd = [
            "ffmpeg", "-y",
            "-i", audio_path,
            "-af", f"volume='{volume_expr}':eval=frame",
            "-c:a", "pcm_s16le",
            output_path,
        ]

        logger.info(
            "music_editor.ducking",
            audio_path=audio_path,
            duck_points=len(duck_points),
        )

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()

        if proc.returncode != 0:
            raise RuntimeError(f"Ducking failed: {stderr.decode()[-500:]}")

        logger.info("music_editor.ducked", output=output_path)
        return output_path

    def _build_duck_points_expression(self, duck_points: list[dict]) -> str:
        """Build FFmpeg volume expression for duck points."""
        envelope_parts = []

        for point in duck_points:
            start = point["start"]
            end = point["end"]
            volume = point.get("volume", 0.3)
            attack = point.get("attack", 0.1)
            release = point.get("release", 0.1)

            attack_start = start - attack
            release_end = end + release

            # Same envelope shape as SFX ducking
            env = (
                f"if(lt(t,{attack_start}),1,"
                f"if(lt(t,{start}),{volume}+(1-{volume})*(({start}-t)/{attack}),"
                f"if(lt(t,{end}),{volume},"
                f"if(lt(t,{release_end}),{volume}+(1-{volume})*((t-{end})/{release}),"
                f"1))))"
            )
            envelope_parts.append(env)

        # Combine with min()
        if len(envelope_parts) == 1:
            return envelope_parts[0]
        else:
            result = envelope_parts[-1]
            for env in reversed(envelope_parts[:-1]):
                result = f"min({env},{result})"
            return result

    async def prepend_silence(
        self,
        audio_path: str,
        silence_duration: float,
        output_path: Optional[str] = None,
    ) -> str:
        """Prepend silence to the start of an audio track.

        This creates an "SFX-only intro" section before music kicks in.
        A classic trailer technique for building tension before the music hits.

        Args:
            audio_path: Path to the audio file
            silence_duration: Duration of silence to add at the start (seconds)
            output_path: Optional output path

        Returns:
            Path to the new audio file with silence prepended

        Example workflow:
            1. Splice music → 50s
            2. Prepend 10s silence → 60s total (music starts at 10s)
            3. Mix SFX at 0-10s (pre-music) and 10-60s (with music)
            4. Result: Tense SFX intro → music KICKS IN at 10s
        """
        if output_path is None:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            output_path = str(self.output_dir / f"delayed_{silence_duration:.1f}s.wav")

        # Use adelay filter instead of concat demuxer — handles any input
        # format (MP3, AAC, WAV) without requiring matching codecs/sample rates.
        delay_ms = int(silence_duration * 1000)
        cmd = [
            "ffmpeg", "-y",
            "-i", audio_path,
            "-af", f"adelay={delay_ms}:all=1",
            "-c:a", "pcm_s16le",
            output_path,
        ]

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()

        if proc.returncode != 0:
            raise RuntimeError(f"Prepend silence failed: {stderr.decode()[-500:]}")

        logger.info(
            "music_editor.silence_prepended",
            silence_duration=silence_duration,
            output=output_path,
        )
        return output_path

    async def create_sfx_bed(
        self,
        duration: float,
        atmosphere: str = "tension",
        output_path: Optional[str] = None,
    ) -> str:
        """Create an atmospheric bed for SFX-only sections.

        Use this for pre-music intros or dramatic pauses where you want
        atmosphere but no melodic music.

        Args:
            duration: Duration in seconds
            atmosphere: Type of atmosphere:
                - "tension": Low rumble, unsettling (thriller/horror)
                - "ambient": Subtle room tone (drama)
                - "silence": Pure silence (for maximum SFX impact)
            output_path: Optional output path

        Returns:
            Path to the atmospheric bed
        """
        if output_path is None:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            output_path = str(self.output_dir / f"sfx_bed_{atmosphere}_{duration:.1f}s.wav")

        if atmosphere == "silence":
            return await self.add_silence(duration, output_path)

        elif atmosphere == "tension":
            # Low rumble with subtle movement - classic thriller intro
            cmd = [
                "ffmpeg", "-y",
                "-f", "lavfi",
                "-i", f"anoisesrc=d={duration}:c=brown:a=0.15",
                "-af", (
                    f"lowpass=f=100,highpass=f=20,"
                    f"tremolo=f=0.1:d=0.4,"
                    f"afade=t=in:d={min(1, duration/4)},"
                    f"afade=t=out:st={duration-min(1, duration/4)}:d={min(1, duration/4)}"
                ),
                "-c:a", "pcm_s16le",
                output_path,
            ]
        elif atmosphere == "ambient":
            # Subtle room tone - very quiet, barely perceptible
            cmd = [
                "ffmpeg", "-y",
                "-f", "lavfi",
                "-i", f"anoisesrc=d={duration}:c=white:a=0.02",
                "-af", (
                    f"lowpass=f=2000,highpass=f=100,"
                    f"afade=t=in:d=0.5,afade=t=out:st={duration-0.5}:d=0.5"
                ),
                "-c:a", "pcm_s16le",
                output_path,
            ]
        else:
            # Default to silence
            return await self.add_silence(duration, output_path)

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()

        if proc.returncode != 0:
            raise RuntimeError(f"SFX bed generation failed: {stderr.decode()[-500:]}")

        logger.info("music_editor.sfx_bed_created", atmosphere=atmosphere, duration=duration)
        return output_path

    async def layer_tracks(
        self,
        tracks: list[dict],
        output_path: Optional[str] = None,
    ) -> str:
        """Layer multiple audio tracks together with individual volume control.

        More flexible than mix_sfx - allows mixing any number of full tracks
        (music, SFX beds, dialogue, etc.) with volume control for each.

        Args:
            tracks: List of tracks to layer, each dict with:
                - path: Path to audio file
                - volume: Volume level (0.0-1.0, default 1.0)
                - delay: Optional delay in seconds (default 0)
            output_path: Optional output path

        Returns:
            Path to layered audio file

        Example:
            layer_tracks([
                {"path": "music.wav", "volume": 0.8},
                {"path": "sfx_bed.wav", "volume": 0.5},
                {"path": "dialogue.wav", "volume": 1.0, "delay": 5.0},
            ])
        """
        if not tracks:
            raise ValueError("No tracks to layer")

        if len(tracks) == 1:
            return tracks[0]["path"]

        if output_path is None:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            output_path = str(self.output_dir / f"layered_{len(tracks)}tracks.wav")

        # Build ffmpeg command
        inputs = []
        for track in tracks:
            inputs.extend(["-i", track["path"]])

        # Build filter graph
        filter_parts = []
        track_labels = []

        for i, track in enumerate(tracks):
            volume = track.get("volume", 1.0)
            delay = track.get("delay", 0)

            label = f"t{i}"
            if delay > 0:
                delay_ms = int(delay * 1000)
                filter_parts.append(
                    f"[{i}:a]adelay={delay_ms}|{delay_ms},volume={volume}[{label}]"
                )
            else:
                filter_parts.append(f"[{i}:a]volume={volume}[{label}]")
            track_labels.append(f"[{label}]")

        # Mix all tracks
        all_labels = "".join(track_labels)
        filter_parts.append(
            f"{all_labels}amix=inputs={len(tracks)}:duration=longest:dropout_transition=0:normalize=0[out]"
        )

        filter_complex = ";".join(filter_parts)

        cmd = [
            "ffmpeg", "-y",
            *inputs,
            "-filter_complex", filter_complex,
            "-map", "[out]",
            "-c:a", "pcm_s16le",
            output_path,
        ]

        logger.info("music_editor.layering_tracks", track_count=len(tracks))

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()

        if proc.returncode != 0:
            raise RuntimeError(f"Track layering failed: {stderr.decode()[-500:]}")

        logger.info("music_editor.tracks_layered", output=output_path)
        return output_path


# Export for convenient importing
__all__ = [
    "MusicEditor",
    "AudioSection",
    "SpliceSpec",
    "TimeStretchSpec",
]
