"""FFmpeg-based video assembly service for trailer creation."""

import asyncio
import json
import shutil
import tempfile
from pathlib import Path
from typing import Callable, Optional

import structlog

from video_editor.models.assembly import (
    AssemblyProgress,
    AssemblyResult,
    AssemblySpec,
    AudioSpec,
    ClipSpec,
    TransitionType,
)

logger = structlog.get_logger(__name__)


class AssemblyError(Exception):
    """Error during video assembly."""

    pass


class FFmpegNotFoundError(AssemblyError):
    """FFmpeg binary not found."""

    pass


class AssemblyService:
    """Service for assembling video clips into a final trailer using FFmpeg.

    This service handles:
    - Trimming clips to exact timings
    - Adding transitions (cut, fade, crossfade)
    - Concatenating clips
    - Mixing audio track
    - Adding fade in/out
    - Exporting final video
    """

    def __init__(
        self,
        ffmpeg_path: str = "ffmpeg",
        ffprobe_path: str = "ffprobe",
        temp_dir: Optional[str] = None,
    ):
        self.ffmpeg_path = ffmpeg_path
        self.ffprobe_path = ffprobe_path
        self.temp_dir = temp_dir
        self._verified = False

    async def connect(self) -> None:
        """Verify FFmpeg is available."""
        await self._verify_ffmpeg()
        logger.info("assembly_service.connected")

    async def close(self) -> None:
        """Clean up resources."""
        logger.info("assembly_service.closed")

    async def _verify_ffmpeg(self) -> None:
        """Verify FFmpeg and FFprobe are available."""
        if self._verified:
            return

        # Check ffmpeg
        try:
            proc = await asyncio.create_subprocess_exec(
                self.ffmpeg_path,
                "-version",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await proc.communicate()

            if proc.returncode != 0:
                raise FFmpegNotFoundError(f"FFmpeg returned error code {proc.returncode}")

            # Extract version
            version_line = stdout.decode().split("\n")[0]
            logger.info("ffmpeg.found", version=version_line)

        except FileNotFoundError:
            raise FFmpegNotFoundError(
                f"FFmpeg not found at '{self.ffmpeg_path}'. "
                "Install with: brew install ffmpeg (macOS) or apt install ffmpeg (Linux)"
            )

        # Check ffprobe
        try:
            proc = await asyncio.create_subprocess_exec(
                self.ffprobe_path,
                "-version",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await proc.communicate()

            if proc.returncode != 0:
                raise FFmpegNotFoundError(f"FFprobe returned error code {proc.returncode}")

        except FileNotFoundError:
            raise FFmpegNotFoundError(f"FFprobe not found at '{self.ffprobe_path}'")

        self._verified = True

    async def get_video_duration(self, path: str) -> float:
        """Get duration of a video file in seconds."""
        await self._verify_ffmpeg()

        proc = await asyncio.create_subprocess_exec(
            self.ffprobe_path,
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()

        if proc.returncode != 0:
            raise AssemblyError(f"Failed to get duration: {stderr.decode()}")

        return float(stdout.decode().strip())

    async def get_video_info(self, path: str) -> dict:
        """Get video file information (duration, resolution, fps)."""
        await self._verify_ffmpeg()

        proc = await asyncio.create_subprocess_exec(
            self.ffprobe_path,
            "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=width,height,r_frame_rate,duration",
            "-show_entries", "format=duration",
            "-of", "json",
            path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()

        if proc.returncode != 0:
            raise AssemblyError(f"Failed to get video info: {stderr.decode()}")

        data = json.loads(stdout.decode())

        # Extract info
        stream = data.get("streams", [{}])[0]
        format_info = data.get("format", {})

        # Parse frame rate (e.g., "30/1" or "30000/1001")
        fps_str = stream.get("r_frame_rate", "30/1")
        if "/" in fps_str:
            num, den = fps_str.split("/")
            fps = float(num) / float(den)
        else:
            fps = float(fps_str)

        return {
            "width": stream.get("width", 1920),
            "height": stream.get("height", 1080),
            "fps": fps,
            "duration": float(format_info.get("duration", stream.get("duration", 0))),
        }

    async def assemble(
        self,
        spec: AssemblySpec,
        progress_callback: Optional[Callable[[AssemblyProgress], None]] = None,
    ) -> AssemblyResult:
        """Assemble clips into a final video.

        Args:
            spec: Assembly specification with clips, audio, and settings.
            progress_callback: Optional callback for progress updates.

        Returns:
            AssemblyResult with success status and output path.
        """
        await self._verify_ffmpeg()

        if not spec.clips:
            return AssemblyResult(success=False, error="No clips provided")

        # Create temp directory for intermediate files
        temp_base = self.temp_dir or tempfile.gettempdir()
        work_dir = Path(tempfile.mkdtemp(prefix="video_assembly_", dir=temp_base))

        try:
            def report_progress(stage: str, progress: float, message: str = "", clip: Optional[int] = None):
                if progress_callback:
                    progress_callback(AssemblyProgress(
                        stage=stage,
                        progress=progress,
                        current_clip=clip,
                        total_clips=len(spec.clips),
                        message=message,
                    ))

            report_progress("preparing", 0.0, "Starting assembly...")

            # Step 1: Trim and prepare each clip
            trimmed_clips = []
            for i, clip in enumerate(spec.clips):
                report_progress(
                    "trimming",
                    i / len(spec.clips) * 0.3,
                    f"Trimming clip {i + 1}/{len(spec.clips)}",
                    clip=i,
                )
                trimmed_path = work_dir / f"clip_{i:03d}.mp4"
                await self._trim_clip(clip, trimmed_path, spec)
                trimmed_clips.append(trimmed_path)

            # Step 2: Apply transitions and concatenate
            report_progress("concatenating", 0.3, "Concatenating clips...")

            if len(trimmed_clips) == 1:
                # Single clip, no concatenation needed
                concat_path = trimmed_clips[0]
            else:
                concat_path = work_dir / "concatenated.mp4"
                await self._concatenate_with_transitions(
                    trimmed_clips, spec.clips, concat_path, spec
                )

            # Step 3: Mix audio if provided
            if spec.audio:
                report_progress("mixing", 0.6, "Mixing audio...")
                mixed_path = work_dir / "mixed.mp4"
                await self._mix_audio(concat_path, spec.audio, mixed_path, spec)
            else:
                mixed_path = concat_path

            # Step 4: Apply global effects and finalize
            report_progress("finalizing", 0.8, "Applying final effects...")
            output_path = Path(spec.output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)

            await self._finalize(mixed_path, output_path, spec)

            # Get final file info
            file_size = output_path.stat().st_size
            duration = await self.get_video_duration(str(output_path))

            report_progress("finalizing", 1.0, "Assembly complete!")

            logger.info(
                "assembly.complete",
                output_path=str(output_path),
                duration=duration,
                file_size=file_size,
            )

            return AssemblyResult(
                success=True,
                output_path=str(output_path),
                duration=duration,
                file_size=file_size,
            )

        except Exception as e:
            logger.error("assembly.failed", error=str(e))
            return AssemblyResult(success=False, error=str(e))

        finally:
            # Clean up temp directory
            shutil.rmtree(work_dir, ignore_errors=True)

    async def _trim_clip(
        self,
        clip: ClipSpec,
        output_path: Path,
        spec: AssemblySpec,
    ) -> None:
        """Trim a single clip to the specified timing."""
        cmd = [self.ffmpeg_path, "-y"]

        # Input seeking (fast)
        if clip.start_time > 0:
            cmd.extend(["-ss", str(clip.start_time)])

        cmd.extend(["-i", clip.source_path])

        # Duration or end time
        if clip.duration is not None:
            cmd.extend(["-t", str(clip.duration)])
        elif clip.end_time is not None:
            duration = clip.end_time - clip.start_time
            cmd.extend(["-t", str(duration)])

        # Speed adjustment
        if clip.speed != 1.0:
            # Video speed filter
            video_filter = f"setpts={1/clip.speed}*PTS"
            # Audio speed filter
            audio_filter = f"atempo={clip.speed}"
            cmd.extend(["-filter:v", video_filter, "-filter:a", audio_filter])

        # Resolution normalization if specified
        if spec.resolution:
            w, h = spec.resolution
            cmd.extend([
                "-vf", f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2"
            ])

        # Output settings
        cmd.extend([
            "-c:v", spec.video_codec,
            "-c:a", spec.audio_codec,
            "-preset", spec.preset,
            str(output_path),
        ])

        await self._run_ffmpeg(cmd)

    async def _concatenate_with_transitions(
        self,
        clip_paths: list[Path],
        clip_specs: list[ClipSpec],
        output_path: Path,
        spec: AssemblySpec,
    ) -> None:
        """Concatenate clips with transitions."""
        # Check if all transitions are CUT (simple concat)
        all_cuts = all(c.transition == TransitionType.CUT for c in clip_specs[:-1])

        if all_cuts:
            # Simple concatenation using concat demuxer
            await self._simple_concat(clip_paths, output_path, spec)
        else:
            # Complex concatenation with transitions using filter_complex
            await self._complex_concat(clip_paths, clip_specs, output_path, spec)

    async def _simple_concat(
        self,
        clip_paths: list[Path],
        output_path: Path,
        spec: AssemblySpec,
    ) -> None:
        """Simple concatenation without transitions."""
        # Create concat file
        concat_file = output_path.parent / "concat_list.txt"
        with open(concat_file, "w") as f:
            for path in clip_paths:
                f.write(f"file '{path}'\n")

        cmd = [
            self.ffmpeg_path, "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_file),
            "-c:v", spec.video_codec,
            "-c:a", spec.audio_codec,
            "-preset", spec.preset,
            str(output_path),
        ]

        try:
            await self._run_ffmpeg(cmd)
        finally:
            concat_file.unlink(missing_ok=True)

    async def _complex_concat(
        self,
        clip_paths: list[Path],
        clip_specs: list[ClipSpec],
        output_path: Path,
        spec: AssemblySpec,
    ) -> None:
        """Concatenation with transitions using filter_complex."""
        # Build filter_complex for transitions
        inputs = []
        filter_parts = []

        for i, path in enumerate(clip_paths):
            inputs.extend(["-i", str(path)])

        # Build xfade chain for transitions
        n = len(clip_paths)

        if n == 2:
            # Simple case: two clips with one transition
            transition = clip_specs[0].transition
            duration = clip_specs[0].transition_duration

            if transition == TransitionType.CROSSFADE:
                filter_parts.append(
                    f"[0:v][1:v]xfade=transition=fade:duration={duration}:offset=0[outv];"
                    f"[0:a][1:a]acrossfade=d={duration}[outa]"
                )
            elif transition == TransitionType.FADE:
                # Fade to black then fade in
                filter_parts.append(
                    f"[0:v]fade=t=out:st=0:d={duration/2}[v0];"
                    f"[1:v]fade=t=in:st=0:d={duration/2}[v1];"
                    f"[v0][v1]concat=n=2:v=1:a=0[outv];"
                    f"[0:a][1:a]concat=n=2:v=0:a=1[outa]"
                )
            else:
                # Default to crossfade
                filter_parts.append(
                    f"[0:v][1:v]xfade=transition=fade:duration={duration}[outv];"
                    f"[0:a][1:a]acrossfade=d={duration}[outa]"
                )
        else:
            # Multiple clips: chain xfade filters
            # Get duration of each clip for offset calculation
            clip_durations = []
            for path in clip_paths:
                duration = await self.get_video_duration(str(path))
                clip_durations.append(duration)

            # Build chained xfade filter for video
            video_filters = []
            audio_filters = []

            # Track cumulative duration for offset calculation
            cumulative_duration = clip_durations[0]

            for i in range(n - 1):
                transition = clip_specs[i].transition
                trans_duration = clip_specs[i].transition_duration

                # Offset is when the transition starts (end of current minus transition)
                offset = cumulative_duration - trans_duration

                # Determine xfade transition type
                if transition == TransitionType.CROSSFADE:
                    xfade_type = "fade"
                elif transition == TransitionType.FADE:
                    xfade_type = "fadeblack"
                elif transition == TransitionType.FADE_WHITE:
                    xfade_type = "fadewhite"
                else:
                    xfade_type = "fade"  # Default

                # Input labels for this xfade
                if i == 0:
                    input_label = "[0:v]"
                else:
                    input_label = f"[v{i-1}]"

                next_label = f"[{i+1}:v]"

                # Output label
                if i == n - 2:
                    output_label = "[outv]"
                else:
                    output_label = f"[v{i}]"

                video_filters.append(
                    f"{input_label}{next_label}xfade=transition={xfade_type}:duration={trans_duration}:offset={offset:.3f}{output_label}"
                )

                # Audio crossfade (simpler - just chain acrossfade)
                if i == 0:
                    a_input = "[0:a]"
                else:
                    a_input = f"[a{i-1}]"

                a_next = f"[{i+1}:a]"

                if i == n - 2:
                    a_output = "[outa]"
                else:
                    a_output = f"[a{i}]"

                audio_filters.append(
                    f"{a_input}{a_next}acrossfade=d={trans_duration}{a_output}"
                )

                # Update cumulative duration (add next clip, subtract overlap)
                cumulative_duration = cumulative_duration + clip_durations[i + 1] - trans_duration

            filter_parts = [";".join(video_filters) + ";" + ";".join(audio_filters)]

        filter_complex = "".join(filter_parts)

        cmd = [
            self.ffmpeg_path, "-y",
            *inputs,
            "-filter_complex", filter_complex,
            "-map", "[outv]",
            "-map", "[outa]",
            "-c:v", spec.video_codec,
            "-c:a", spec.audio_codec,
            "-preset", spec.preset,
            str(output_path),
        ]

        await self._run_ffmpeg(cmd)

    async def _mix_audio(
        self,
        video_path: Path,
        audio: AudioSpec,
        output_path: Path,
        spec: AssemblySpec,
    ) -> None:
        """Mix audio track with video."""
        # Get video duration
        video_duration = await self.get_video_duration(str(video_path))

        # Build audio filter
        audio_filters = []

        # Trim audio if needed
        if audio.start_time > 0 or audio.end_time is not None:
            end = audio.end_time or video_duration
            audio_filters.append(f"atrim=start={audio.start_time}:end={end}")
            audio_filters.append("asetpts=PTS-STARTPTS")

        # Volume adjustment
        if audio.volume != 1.0:
            audio_filters.append(f"volume={audio.volume}")

        # Fade in/out
        if audio.fade_in > 0:
            audio_filters.append(f"afade=t=in:st=0:d={audio.fade_in}")

        if audio.fade_out > 0:
            fade_start = video_duration - audio.fade_out
            audio_filters.append(f"afade=t=out:st={fade_start}:d={audio.fade_out}")

        # Build command
        cmd = [
            self.ffmpeg_path, "-y",
            "-i", str(video_path),
            "-i", audio.source_path,
            "-map", "0:v",  # Video from first input
            "-map", "1:a",  # Audio from second input
        ]

        if audio_filters:
            cmd.extend(["-af", ",".join(audio_filters)])

        # Match audio duration to video
        cmd.extend(["-shortest"])

        cmd.extend([
            "-c:v", "copy",  # Copy video stream
            "-c:a", spec.audio_codec,
            "-b:a", spec.audio_bitrate,
            str(output_path),
        ])

        await self._run_ffmpeg(cmd)

    async def _finalize(
        self,
        input_path: Path,
        output_path: Path,
        spec: AssemblySpec,
    ) -> None:
        """Apply final effects and encode output."""
        video_filters = []

        # Global fade in/out
        if spec.fade_in > 0 or spec.fade_out > 0:
            if spec.fade_in > 0:
                video_filters.append(f"fade=t=in:st=0:d={spec.fade_in}")

            if spec.fade_out > 0:
                duration = await self.get_video_duration(str(input_path))
                fade_start = duration - spec.fade_out
                video_filters.append(f"fade=t=out:st={fade_start}:d={spec.fade_out}")

        # Build command
        if video_filters or input_path != output_path:
            cmd = [
                self.ffmpeg_path, "-y",
                "-i", str(input_path),
            ]

            if video_filters:
                cmd.extend(["-vf", ",".join(video_filters)])
                cmd.extend(["-c:v", spec.video_codec, "-b:v", spec.video_bitrate])
            else:
                cmd.extend(["-c:v", "copy"])

            cmd.extend([
                "-c:a", "copy",
                "-preset", spec.preset,
                str(output_path),
            ])

            await self._run_ffmpeg(cmd)
        else:
            # Just copy
            shutil.copy(input_path, output_path)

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
            error_msg = stderr.decode()[-500:]  # Last 500 chars of error
            logger.error("ffmpeg.failed", returncode=proc.returncode, stderr=error_msg)
            raise AssemblyError(f"FFmpeg failed: {error_msg}")


class MockAssemblyService:
    """Mock assembly service for testing."""

    def __init__(self):
        self.assemblies: list[AssemblySpec] = []

    async def connect(self) -> None:
        logger.info("mock_assembly_service.connected")

    async def close(self) -> None:
        logger.info("mock_assembly_service.closed")

    async def get_video_duration(self, path: str) -> float:
        return 10.0  # Mock 10 second duration

    async def get_video_info(self, path: str) -> dict:
        return {
            "width": 1920,
            "height": 1080,
            "fps": 30.0,
            "duration": 10.0,
        }

    async def assemble(
        self,
        spec: AssemblySpec,
        progress_callback: Optional[Callable[[AssemblyProgress], None]] = None,
    ) -> AssemblyResult:
        self.assemblies.append(spec)

        if progress_callback:
            progress_callback(AssemblyProgress(
                stage="preparing",
                progress=0.5,
                message="Mock assembly in progress",
            ))

        return AssemblyResult(
            success=True,
            output_path=spec.output_path,
            duration=spec.total_duration(),
            file_size=1024 * 1024 * 10,  # Mock 10MB
        )
