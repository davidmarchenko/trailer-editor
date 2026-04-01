"""Advanced audio mixing service for professional trailer sound design."""

import asyncio
import tempfile
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional

import structlog

logger = structlog.get_logger(__name__)


class AudioEffectType(Enum):
    """Available audio effects."""

    COMPRESSOR = "compressor"
    LIMITER = "limiter"
    LOW_PASS = "lowpass"
    HIGH_PASS = "highpass"
    REVERB = "reverb"
    DELAY = "delay"
    EQ = "eq"


@dataclass
class VolumePoint:
    """A single point in a volume envelope curve."""

    timestamp: float  # Seconds from start
    volume: float  # 0.0 to 2.0 (1.0 = unity gain)
    curve: str = "linear"  # "linear", "exponential", "hold"


@dataclass
class AudioEffect:
    """An audio effect to apply."""

    effect_type: AudioEffectType
    params: dict = field(default_factory=dict)

    def to_ffmpeg_filter(self) -> str:
        """Convert to FFmpeg filter string."""
        if self.effect_type == AudioEffectType.COMPRESSOR:
            # Trailer-style compression: fast attack, medium release, high ratio
            threshold = self.params.get("threshold", -20)
            ratio = self.params.get("ratio", 4)
            attack = self.params.get("attack", 5)
            release = self.params.get("release", 100)
            makeup = self.params.get("makeup", 4)
            return f"acompressor=threshold={threshold}dB:ratio={ratio}:attack={attack}:release={release}:makeup={makeup}dB"

        elif self.effect_type == AudioEffectType.LIMITER:
            limit = self.params.get("limit", -1)
            return f"alimiter=limit={limit}dB:level=false"

        elif self.effect_type == AudioEffectType.LOW_PASS:
            freq = self.params.get("frequency", 1000)
            return f"lowpass=f={freq}"

        elif self.effect_type == AudioEffectType.HIGH_PASS:
            freq = self.params.get("frequency", 80)
            return f"highpass=f={freq}"

        elif self.effect_type == AudioEffectType.REVERB:
            # Use FFmpeg's aecho for reverb-like effect
            # Format: in_gain:out_gain:delays:decays
            wet = self.params.get("wet", 0.3)
            delay_ms = self.params.get("delay_ms", 60)
            decay = self.params.get("decay", 0.4)
            return f"aecho=0.8:{wet}:{delay_ms}:{decay}"

        elif self.effect_type == AudioEffectType.DELAY:
            delay_ms = self.params.get("delay_ms", 250)
            decay = self.params.get("decay", 0.3)
            return f"adelay={delay_ms}|{delay_ms},aecho=0.8:0.9:{delay_ms}:{decay}"

        elif self.effect_type == AudioEffectType.EQ:
            # Basic 3-band EQ
            low_gain = self.params.get("low_gain", 0)
            mid_gain = self.params.get("mid_gain", 0)
            high_gain = self.params.get("high_gain", 0)
            filters = []
            if low_gain != 0:
                filters.append(f"equalizer=f=100:t=h:w=200:g={low_gain}")
            if mid_gain != 0:
                filters.append(f"equalizer=f=1000:t=h:w=1000:g={mid_gain}")
            if high_gain != 0:
                filters.append(f"equalizer=f=8000:t=h:w=4000:g={high_gain}")
            return ",".join(filters) if filters else "anull"

        return "anull"


@dataclass
class AudioTrack:
    """An audio track with volume automation and effects."""

    source_path: str
    name: str = "audio"
    volume_envelope: list[VolumePoint] = field(default_factory=list)
    effects: list[AudioEffect] = field(default_factory=list)
    start_time: float = 0.0  # When to start in the timeline
    trim_start: float = 0.0  # Where to start in the source file
    trim_end: Optional[float] = None  # Where to end in the source file
    fade_in: float = 0.0
    fade_out: float = 0.0

    def get_volume_at(self, timestamp: float) -> float:
        """Get interpolated volume at a specific timestamp."""
        if not self.volume_envelope:
            return 1.0

        # Find surrounding points
        before = None
        after = None

        for point in sorted(self.volume_envelope, key=lambda p: p.timestamp):
            if point.timestamp <= timestamp:
                before = point
            elif after is None:
                after = point
                break

        if before is None and after is None:
            return 1.0
        if before is None:
            return after.volume
        if after is None:
            return before.volume

        # Linear interpolation
        t = (timestamp - before.timestamp) / (after.timestamp - before.timestamp)
        return before.volume + t * (after.volume - before.volume)


@dataclass
class SoundEffect:
    """A sound effect to layer into the mix."""

    source_path: str
    timestamp: float  # When to trigger
    volume: float = 1.0
    fade_in: float = 0.0
    fade_out: float = 0.0


@dataclass
class MixSpec:
    """Specification for a complete audio mix."""

    music_track: AudioTrack
    sound_effects: list[SoundEffect] = field(default_factory=list)
    master_effects: list[AudioEffect] = field(default_factory=list)
    output_path: str = ""
    duration: Optional[float] = None  # Total duration, None = auto from music


class AudioMixer:
    """Service for professional audio mixing with automation and effects.

    Supports:
    - Volume envelope/automation curves
    - Audio effects chain (compression, EQ, reverb)
    - Multi-track mixing (music + SFX)
    - Master bus processing
    """

    def __init__(self, ffmpeg_path: str = "ffmpeg"):
        self.ffmpeg_path = ffmpeg_path
        self._verified = False

    async def connect(self) -> None:
        """Verify FFmpeg is available."""
        proc = await asyncio.create_subprocess_exec(
            self.ffmpeg_path, "-version",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, _ = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError("FFmpeg not found")
        logger.info("audio_mixer.connected")
        self._verified = True

    async def close(self) -> None:
        """Clean up resources."""
        logger.info("audio_mixer.closed")

    async def mix(self, spec: MixSpec) -> str:
        """Mix audio tracks according to specification.

        Returns:
            Path to the mixed audio file.
        """
        if not self._verified:
            await self.connect()

        work_dir = Path(tempfile.mkdtemp(prefix="audio_mix_"))

        try:
            # Step 1: Process music track with volume automation
            music_processed = work_dir / "music_processed.wav"
            await self._process_track(spec.music_track, music_processed, spec.duration)

            # Step 2: Process and mix sound effects if any
            if spec.sound_effects:
                sfx_mixed = work_dir / "sfx_mixed.wav"
                await self._mix_sound_effects(
                    spec.sound_effects, sfx_mixed, spec.duration
                )

                # Step 3: Mix music with SFX
                premix = work_dir / "premix.wav"
                await self._combine_tracks(
                    [str(music_processed), str(sfx_mixed)],
                    str(premix),
                )
            else:
                premix = music_processed

            # Step 4: Apply master effects
            if spec.master_effects:
                final = spec.output_path or str(work_dir / "final.wav")
                await self._apply_effects(str(premix), final, spec.master_effects)
            else:
                final = spec.output_path or str(premix)
                if spec.output_path and str(premix) != spec.output_path:
                    # Copy to output
                    await self._run_ffmpeg([
                        self.ffmpeg_path, "-y",
                        "-i", str(premix),
                        "-c:a", "pcm_s16le",
                        final,
                    ])

            logger.info("audio_mix.complete", output=final)
            return final

        except Exception as e:
            logger.error("audio_mix.failed", error=str(e))
            raise

    async def _process_track(
        self,
        track: AudioTrack,
        output_path: Path,
        duration: Optional[float],
    ) -> None:
        """Process a single track with volume automation and effects."""
        filters = []

        # Trim if needed
        input_opts = []
        if track.trim_start > 0:
            input_opts.extend(["-ss", str(track.trim_start)])
        if track.trim_end:
            input_opts.extend(["-t", str(track.trim_end - track.trim_start)])
        elif duration:
            input_opts.extend(["-t", str(duration)])

        # Volume envelope using FFmpeg's volume filter with enable expressions
        if track.volume_envelope:
            volume_expr = self._build_volume_expression(track.volume_envelope)
            filters.append(f"volume='{volume_expr}':eval=frame")
        else:
            filters.append("volume=1.0")

        # Fade in/out
        if track.fade_in > 0:
            filters.append(f"afade=t=in:st=0:d={track.fade_in}")
        if track.fade_out > 0 and duration:
            fade_start = duration - track.fade_out
            filters.append(f"afade=t=out:st={fade_start}:d={track.fade_out}")

        # Track effects
        for effect in track.effects:
            filters.append(effect.to_ffmpeg_filter())

        # Build command
        cmd = [self.ffmpeg_path, "-y"]
        cmd.extend(input_opts)
        cmd.extend(["-i", track.source_path])

        if filters:
            cmd.extend(["-af", ",".join(filters)])

        cmd.extend(["-c:a", "pcm_s16le", str(output_path)])

        await self._run_ffmpeg(cmd)

    def _build_volume_expression(self, envelope: list[VolumePoint]) -> str:
        """Build FFmpeg volume expression from envelope points.

        Creates a piecewise linear interpolation using FFmpeg's expression syntax.
        """
        if not envelope:
            return "1.0"

        points = sorted(envelope, key=lambda p: p.timestamp)

        # Build expression using if/then/else chain
        # Format: if(lt(t,t1),v1,if(lt(t,t2),lerp(v1,v2,(t-t1)/(t2-t1)),...))

        def lerp_expr(v1: float, v2: float, t1: float, t2: float) -> str:
            """Linear interpolation expression."""
            if t2 == t1:
                return str(v1)
            return f"({v1}+({v2}-{v1})*(t-{t1})/({t2}-{t1}))"

        if len(points) == 1:
            return str(points[0].volume)

        # Build from end to beginning
        expr = str(points[-1].volume)  # Final value

        for i in range(len(points) - 2, -1, -1):
            p1 = points[i]
            p2 = points[i + 1]
            interp = lerp_expr(p1.volume, p2.volume, p1.timestamp, p2.timestamp)
            expr = f"if(lt(t,{p2.timestamp}),{interp},{expr})"

        # Handle before first point
        expr = f"if(lt(t,{points[0].timestamp}),{points[0].volume},{expr})"

        return expr

    async def _mix_sound_effects(
        self,
        effects: list[SoundEffect],
        output_path: Path,
        duration: Optional[float],
    ) -> None:
        """Mix multiple sound effects into a single track."""
        if not effects:
            return

        # Create silent base track
        dur = duration or max(e.timestamp + 5.0 for e in effects)

        # Build complex filter for mixing
        inputs = []
        filter_parts = []
        mix_inputs = []

        # Silent base
        inputs.extend(["-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo:d={dur}"])
        mix_inputs.append("[0:a]")

        for i, sfx in enumerate(effects):
            idx = i + 1
            inputs.extend(["-i", sfx.source_path])

            # Apply delay, volume, and fades
            filters = [f"adelay={int(sfx.timestamp * 1000)}|{int(sfx.timestamp * 1000)}"]

            if sfx.volume != 1.0:
                filters.append(f"volume={sfx.volume}")

            if sfx.fade_in > 0:
                filters.append(f"afade=t=in:st=0:d={sfx.fade_in}")

            if sfx.fade_out > 0:
                # Need to know duration for fade out - skip for now
                pass

            filter_parts.append(f"[{idx}:a]{','.join(filters)}[sfx{i}]")
            mix_inputs.append(f"[sfx{i}]")

        # Mix all together
        filter_parts.append(f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:normalize=0[out]")

        filter_complex = ";".join(filter_parts)

        cmd = [
            self.ffmpeg_path, "-y",
            *inputs,
            "-filter_complex", filter_complex,
            "-map", "[out]",
            "-c:a", "pcm_s16le",
            "-t", str(dur),
            str(output_path),
        ]

        await self._run_ffmpeg(cmd)

    async def _combine_tracks(
        self,
        track_paths: list[str],
        output_path: str,
    ) -> None:
        """Combine multiple audio tracks via mixing."""
        inputs = []
        for path in track_paths:
            inputs.extend(["-i", path])

        filter_complex = f"amix=inputs={len(track_paths)}:normalize=0[out]"

        cmd = [
            self.ffmpeg_path, "-y",
            *inputs,
            "-filter_complex", filter_complex,
            "-map", "[out]",
            "-c:a", "pcm_s16le",
            output_path,
        ]

        await self._run_ffmpeg(cmd)

    async def _apply_effects(
        self,
        input_path: str,
        output_path: str,
        effects: list[AudioEffect],
    ) -> None:
        """Apply master effects chain."""
        filter_chain = ",".join(e.to_ffmpeg_filter() for e in effects)

        cmd = [
            self.ffmpeg_path, "-y",
            "-i", input_path,
            "-af", filter_chain,
            "-c:a", "pcm_s16le",
            output_path,
        ]

        await self._run_ffmpeg(cmd)

    async def _run_ffmpeg(self, cmd: list[str]) -> None:
        """Run an FFmpeg command."""
        logger.debug("ffmpeg.running", cmd=" ".join(cmd))

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()

        if proc.returncode != 0:
            error_msg = stderr.decode()[-500:]
            logger.error("ffmpeg.failed", returncode=proc.returncode, stderr=error_msg)
            raise RuntimeError(f"FFmpeg failed: {error_msg}")

    # =========================================================================
    # Convenience methods for common trailer patterns
    # =========================================================================

    def create_trailer_envelope(
        self,
        duration: float,
        segments: list[dict],
    ) -> list[VolumePoint]:
        """Create volume envelope based on music segments.

        Args:
            duration: Total duration in seconds
            segments: List of segment dicts with 'name', 'start_time', 'end_time'

        Returns:
            Volume envelope tuned for trailer feel
        """
        envelope = []

        for seg in segments:
            start = seg["start_time"]
            end = seg["end_time"]
            name = seg["name"].lower()

            # Segment-specific volume curves
            if name == "intro":
                envelope.append(VolumePoint(timestamp=start, volume=0.6))
                envelope.append(VolumePoint(timestamp=end, volume=0.8))
            elif name == "build":
                envelope.append(VolumePoint(timestamp=start, volume=0.8))
                envelope.append(VolumePoint(timestamp=end, volume=1.0))
            elif name == "climax":
                envelope.append(VolumePoint(timestamp=start, volume=1.0))
                envelope.append(VolumePoint(timestamp=start + (end - start) * 0.7, volume=1.2))
                envelope.append(VolumePoint(timestamp=end, volume=1.0))
            elif name in ("outro", "resolve"):
                envelope.append(VolumePoint(timestamp=start, volume=1.0))
                envelope.append(VolumePoint(timestamp=end, volume=0.5))
            else:
                # Default: unity gain
                envelope.append(VolumePoint(timestamp=start, volume=1.0))
                envelope.append(VolumePoint(timestamp=end, volume=1.0))

        return envelope

    def create_trailer_master_chain(self) -> list[AudioEffect]:
        """Create standard trailer master effects chain."""
        return [
            # High-pass to remove rumble
            AudioEffect(AudioEffectType.HIGH_PASS, {"frequency": 40}),
            # EQ: slight bass boost, presence boost
            AudioEffect(AudioEffectType.EQ, {
                "low_gain": 2,
                "mid_gain": 0,
                "high_gain": 1,
            }),
            # Compression for punch
            AudioEffect(AudioEffectType.COMPRESSOR, {
                "threshold": -18,
                "ratio": 4,
                "attack": 10,
                "release": 100,
                "makeup": 3,
            }),
            # Limiter for safety
            AudioEffect(AudioEffectType.LIMITER, {"limit": -1}),
        ]
