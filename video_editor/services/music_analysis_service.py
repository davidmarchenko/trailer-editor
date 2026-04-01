"""Music analysis service using Essentia (primary) or Librosa (fallback).

This service analyzes audio files to extract:
- Tempo (BPM)
- Beat positions and downbeats
- Structural segments (intro, build, climax, etc.)
- Energy/loudness curve
- Recommended cut points for video editing

Essentia is preferred for production use due to superior accuracy,
especially for downbeat detection and structural segmentation.
Librosa is used as a fallback when Essentia is not available.
"""

import os
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

import numpy as np
import structlog

from video_editor.models.music import (
    Beat,
    MusicAnalysis,
    MusicSegment,
    MusicTrack,
)

logger = structlog.get_logger(__name__)


class MusicAnalysisError(Exception):
    """Error during music analysis."""

    pass


class BaseMusicAnalyzer(ABC):
    """Abstract base class for music analyzers."""

    @abstractmethod
    async def analyze(self, audio_path: str) -> MusicAnalysis:
        """Analyze an audio file and return structured analysis."""
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Check if this analyzer's dependencies are available."""
        pass


class EssentiaMusicAnalyzer(BaseMusicAnalyzer):
    """Music analyzer using Essentia library.

    Essentia provides superior accuracy for:
    - Beat and downbeat detection
    - Structural segmentation
    - Key detection
    - Energy/loudness analysis
    """

    def __init__(self):
        self._essentia = None
        self._available: Optional[bool] = None

    def is_available(self) -> bool:
        """Check if Essentia is installed."""
        if self._available is not None:
            return self._available

        try:
            import essentia
            import essentia.standard as es

            self._essentia = es
            self._available = True
            logger.info("essentia.available", version=essentia.__version__)
        except ImportError:
            self._available = False
            logger.debug("essentia.not_available", hint="pip install essentia")

        return self._available

    async def analyze(self, audio_path: str) -> MusicAnalysis:
        """Analyze audio file using Essentia algorithms."""
        if not self.is_available():
            raise MusicAnalysisError("Essentia is not available")

        es = self._essentia
        path = Path(audio_path)

        if not path.exists():
            raise MusicAnalysisError(f"Audio file not found: {audio_path}")

        logger.info("essentia.analyzing", path=audio_path)

        try:
            # Load audio (mono, 44100 Hz)
            loader = es.MonoLoader(filename=str(path), sampleRate=44100)
            audio = loader()

            duration = len(audio) / 44100.0

            # Beat tracking with BeatTrackerMultiFeature (most accurate)
            beat_tracker = es.BeatTrackerMultiFeature()
            beats, confidence = beat_tracker(audio)
            beats = beats.tolist()

            # Tempo estimation
            rhythm_extractor = es.RhythmExtractor2013(method="multifeature")
            bpm, beat_positions, beats_confidence, _, beats_intervals = rhythm_extractor(audio)

            # Downbeat detection with kick drum alignment for electronic music
            # The downbeat (beat 1) should align with the kick drum (low frequency)
            downbeats = await self._detect_downbeats_with_kick_alignment(
                audio, beats, es, bpm
            )

            # Key detection
            key_extractor = es.KeyExtractor()
            key, scale, key_strength = key_extractor(audio)
            key_str = f"{key} {scale}" if key_strength > 0.5 else None

            # Loudness/energy curve (computed in windows)
            window_size = int(44100 * 0.5)  # 500ms windows
            hop_size = int(44100 * 0.1)  # 100ms hop
            energy_curve = []

            for i in range(0, len(audio) - window_size, hop_size):
                window = audio[i : i + window_size]
                rms = np.sqrt(np.mean(window**2))
                timestamp = i / 44100.0
                energy_curve.append((timestamp, float(rms)))

            # Normalize energy to 0-1
            if energy_curve:
                max_energy = max(e for _, e in energy_curve)
                if max_energy > 0:
                    energy_curve = [(t, e / max_energy) for t, e in energy_curve]

            # Structural segmentation
            segments = await self._detect_segments(audio, energy_curve, duration)

            # Build beat list with downbeat flags
            beat_list = []
            downbeat_set = set(round(d, 2) for d in downbeats)
            for b in beats:
                is_downbeat = round(b, 2) in downbeat_set
                # Estimate beat strength from energy
                energy = self._get_energy_at(energy_curve, b)
                strength = 1.0 if is_downbeat else 0.5 + (energy * 0.3)
                beat_list.append(Beat(timestamp=b, strength=strength, is_downbeat=is_downbeat))

            # Recommended cut points (downbeats + segment boundaries)
            cut_points = sorted(set(downbeats + [s.start_time for s in segments]))

            logger.info(
                "essentia.analysis_complete",
                duration=duration,
                bpm=bpm,
                beat_count=len(beats),
                downbeat_count=len(downbeats),
                segment_count=len(segments),
            )

            return MusicAnalysis(
                duration=duration,
                tempo=float(bpm),
                key=key_str,
                beats=beat_list,
                downbeats=downbeats,
                segments=segments,
                energy_curve=energy_curve,
                cut_points=cut_points,
            )

        except Exception as e:
            logger.error("essentia.analysis_failed", error=str(e))
            raise MusicAnalysisError(f"Essentia analysis failed: {e}") from e

    async def _detect_downbeats_with_kick_alignment(
        self,
        audio: np.ndarray,
        beats: list[float],
        es,
        bpm: float,
    ) -> list[float]:
        """Detect downbeats aligned to kick drum for electronic music.

        The downbeat (beat 1) should align with the kick drum, which has
        the most low-frequency energy. This method finds which beat phase
        (0, 1, 2, or 3) has the strongest bass and uses that as beat 1.
        """
        if not beats or len(beats) < 8:
            return [beats[i] for i in range(0, len(beats), 4)] if beats else []

        sr = 44100

        # Extract low-frequency energy at each beat to find the kick
        # Kick drum is typically 50-100Hz
        low_freq_energies = [[], [], [], []]  # Energy for each beat phase (0-3)

        for i, beat_time in enumerate(beats[:min(len(beats), 64)]):  # Check first 64 beats
            phase = i % 4

            # Get a small window around the beat
            sample_idx = int(beat_time * sr)
            window_samples = int(0.05 * sr)  # 50ms window
            start_idx = max(0, sample_idx - window_samples // 2)
            end_idx = min(len(audio), sample_idx + window_samples // 2)

            if end_idx - start_idx < 256:
                continue

            window = audio[start_idx:end_idx]

            # Low-pass filter to isolate bass frequencies
            # Simple approach: compute energy of low frequencies via FFT
            try:
                fft_result = np.fft.rfft(window)
                freqs = np.fft.rfftfreq(len(window), 1/sr)

                # Get energy in kick drum range (40-120Hz)
                kick_mask = (freqs >= 40) & (freqs <= 120)
                kick_energy = np.sum(np.abs(fft_result[kick_mask]) ** 2)

                low_freq_energies[phase].append(kick_energy)
            except Exception:
                continue

        # Find which phase has the highest average kick energy
        avg_energies = []
        for phase in range(4):
            if low_freq_energies[phase]:
                avg_energies.append(np.mean(low_freq_energies[phase]))
            else:
                avg_energies.append(0)

        kick_phase = int(np.argmax(avg_energies))

        logger.info(
            "downbeat_detection.kick_aligned",
            kick_phase=kick_phase,
            phase_energies=[round(e, 2) for e in avg_energies],
        )

        # Generate downbeats starting from the kick phase
        downbeats = []
        for i in range(kick_phase, len(beats), 4):
            downbeats.append(beats[i])

        return downbeats

    async def _detect_segments(
        self,
        audio: np.ndarray,
        energy_curve: list[tuple[float, float]],
        duration: float,
    ) -> list[MusicSegment]:
        """Detect structural segments based on energy changes."""
        if not energy_curve:
            return []

        # Simple energy-based segmentation
        # Divide into intro/build/climax/outro based on energy profile
        segments = []

        # Calculate average energy in quarters of the track
        quarter_duration = duration / 4
        quarter_energies = []

        for q in range(4):
            start_t = q * quarter_duration
            end_t = (q + 1) * quarter_duration
            quarter_e = [e for t, e in energy_curve if start_t <= t < end_t]
            avg_e = sum(quarter_e) / len(quarter_e) if quarter_e else 0.5
            quarter_energies.append(avg_e)

        # Assign segment names based on energy profile
        segment_names = ["intro", "build", "climax", "outro"]

        # Adjust based on energy pattern
        if quarter_energies[2] > quarter_energies[1] > quarter_energies[0]:
            # Classic build pattern
            segment_names = ["intro", "build", "climax", "resolve"]
        elif quarter_energies[1] >= max(quarter_energies):
            # Early climax
            segment_names = ["intro", "climax", "sustain", "outro"]
        elif quarter_energies[0] >= max(quarter_energies):
            # Front-loaded energy
            segment_names = ["climax", "sustain", "decline", "outro"]

        for i, name in enumerate(segment_names):
            segments.append(
                MusicSegment(
                    name=name,
                    start_time=i * quarter_duration,
                    end_time=(i + 1) * quarter_duration,
                    avg_energy=quarter_energies[i],
                )
            )

        return segments

    def _get_energy_at(
        self, energy_curve: list[tuple[float, float]], timestamp: float
    ) -> float:
        """Get interpolated energy at a timestamp."""
        if not energy_curve:
            return 0.5

        for i, (t, e) in enumerate(energy_curve):
            if t >= timestamp:
                if i == 0:
                    return e
                prev_t, prev_e = energy_curve[i - 1]
                ratio = (timestamp - prev_t) / (t - prev_t) if t != prev_t else 0
                return prev_e + ratio * (e - prev_e)

        return energy_curve[-1][1]

    async def get_phrase_boundaries(
        self, audio_path: str, bars_per_phrase: int = 4, analysis: MusicAnalysis = None
    ) -> dict:
        """Detect musical phrase boundaries using existing analysis data.

        Phrases are typically 4 or 8 bars. This method identifies phrase start/end
        times which are the best places to cut for natural-sounding edits.

        Args:
            audio_path: Path to audio file
            bars_per_phrase: Number of bars per phrase (4 or 8)
            analysis: Optional existing analysis to use (avoids re-analyzing)

        Returns:
            Dict with phrase times and recommended cut points
        """
        # Use existing analysis or get a new one
        if analysis is None:
            analysis = await self.analyze(audio_path)

        bpm = analysis.tempo
        duration = analysis.duration
        beats = [b.timestamp for b in analysis.beats]

        if not beats:
            return {"success": False, "error": "No beats detected"}

        # Calculate bar duration (assuming 4/4 time)
        beats_per_bar = 4
        bar_duration = (60.0 / bpm) * beats_per_bar
        phrase_duration = bar_duration * bars_per_phrase

        # Generate phrase boundaries
        phrases = []
        phrase_start = 0.0
        phrase_idx = 0

        while phrase_start < duration:
            phrase_end = min(phrase_start + phrase_duration, duration)

            # Snap to nearest beat
            nearest_beat_end = min(beats, key=lambda b: abs(b - phrase_end)) if beats else phrase_end

            phrases.append({
                "phrase_index": phrase_idx,
                "start_time": round(phrase_start, 3),
                "end_time": round(nearest_beat_end, 3),
                "duration": round(nearest_beat_end - phrase_start, 3),
                "bar_count": bars_per_phrase,
            })

            phrase_start = nearest_beat_end
            phrase_idx += 1

        return {
            "success": True,
            "tempo_bpm": round(bpm, 1),
            "bar_duration": round(bar_duration, 3),
            "phrase_duration": round(phrase_duration, 3),
            "phrase_count": len(phrases),
            "phrases": phrases,
            "phrase_boundaries": [p["start_time"] for p in phrases] + [phrases[-1]["end_time"]] if phrases else [],
            "tip": "Cut at phrase boundaries for natural-sounding edits. Avoid cutting mid-phrase.",
        }

    async def detect_vocal_activity(self, audio_path: str) -> dict:
        """Detect segments with vocal activity (fast version).

        Uses spectral analysis to identify regions with vocal characteristics.
        Optimized for speed with larger windows.

        Args:
            audio_path: Path to audio file

        Returns:
            Dict with vocal/instrumental segments and safe cut points
        """
        if not self.is_available():
            raise MusicAnalysisError("Essentia is not available")

        es = self._essentia
        path = Path(audio_path)

        if not path.exists():
            raise MusicAnalysisError(f"Audio file not found: {audio_path}")

        # Load audio
        loader = es.MonoLoader(filename=str(path), sampleRate=22050)  # Lower sample rate for speed
        audio = loader()
        duration = len(audio) / 22050.0
        sr = 22050

        # Analyze in larger windows for speed
        # Must be power of 2 for FFT
        frame_size = 32768  # ~1.5 seconds at 22050Hz, power of 2
        hop_size = int(sr * 1.0)  # 1 second hop

        vocal_activity = []
        spectrum = es.Spectrum(size=frame_size)
        freq_bands = es.FrequencyBands(
            frequencyBands=[0, 300, 3000, 8000, sr / 2]
        )

        for i in range(0, len(audio) - frame_size, hop_size):
            frame = audio[i:i + frame_size]
            timestamp = i / sr

            spec = spectrum(frame)
            bands = freq_bands(spec)

            total_energy = sum(bands) + 1e-10
            vocal_energy = bands[1]  # 300-3000Hz band
            vocal_ratio = vocal_energy / total_energy
            has_vocals = vocal_ratio > 0.35

            vocal_activity.append({
                "time": round(timestamp, 3),
                "has_vocals": has_vocals,
            })

        # Merge into segments (with minimum duration filter)
        segments = []
        if vocal_activity:
            current_segment = {
                "start": vocal_activity[0]["time"],
                "has_vocals": vocal_activity[0]["has_vocals"],
            }

            for va in vocal_activity[1:]:
                if va["has_vocals"] != current_segment["has_vocals"]:
                    current_segment["end"] = va["time"]
                    # Only add segments longer than 1 second
                    if current_segment["end"] - current_segment["start"] >= 1.0:
                        segments.append(current_segment)
                    current_segment = {
                        "start": va["time"],
                        "has_vocals": va["has_vocals"],
                    }

            current_segment["end"] = duration
            if current_segment["end"] - current_segment["start"] >= 1.0:
                segments.append(current_segment)

        safe_cuts = [s["start"] for s in segments if not s["has_vocals"]]

        return {
            "success": True,
            "duration": round(duration, 3),
            "segments": [
                {
                    "start_time": round(s["start"], 3),
                    "end_time": round(s["end"], 3),
                    "type": "vocal" if s["has_vocals"] else "instrumental",
                }
                for s in segments
            ],
            "safe_cut_points": safe_cuts,
            "vocal_percentage": round(
                sum(s["end"] - s["start"] for s in segments if s["has_vocals"]) / duration * 100, 1
            ) if segments else 0,
            "tip": "Avoid cutting during vocal segments. Cut at the start of instrumental sections.",
        }

    async def find_similar_sections(self, audio_path: str, min_similarity: float = 0.8) -> dict:
        """Find similar sections in the audio using chroma features (fast version).

        Optimized for speed with larger windows and smarter sampling.

        Args:
            audio_path: Path to audio file
            min_similarity: Minimum similarity threshold (0-1)

        Returns:
            Dict with pairs of similar sections
        """
        if not self.is_available():
            raise MusicAnalysisError("Essentia is not available")

        es = self._essentia
        path = Path(audio_path)

        if not path.exists():
            raise MusicAnalysisError(f"Audio file not found: {audio_path}")

        # Load at lower sample rate for speed
        loader = es.MonoLoader(filename=str(path), sampleRate=22050)
        audio = loader()
        duration = len(audio) / 22050.0
        sr = 22050

        # Use larger windows and bigger hops for speed
        # Must be power of 2 for FFT
        frame_size = 65536  # ~3 seconds at 22050Hz, power of 2
        hop_size = int(sr * 2.0)  # 2 second hop

        windowing = es.Windowing(type='blackmanharris62', size=frame_size)
        spectrum = es.Spectrum(size=frame_size)
        spectral_peaks = es.SpectralPeaks(
            orderBy='magnitude',
            magnitudeThreshold=0.00001,
            minFrequency=20,
            maxFrequency=3500,
            maxPeaks=30  # Fewer peaks for speed
        )
        hpcp = es.HPCP()

        chroma_features = []

        for i in range(0, len(audio) - frame_size, hop_size):
            frame = audio[i:i + frame_size]
            timestamp = i / sr

            windowed = windowing(frame)
            spec = spectrum(windowed)
            freqs, mags = spectral_peaks(spec)
            chroma = hpcp(freqs, mags)

            chroma_features.append({
                "time": timestamp,
                "chroma": chroma,
            })

        # Find similar pairs - only compare non-adjacent sections (skip nearby)
        similar_pairs = []
        n = len(chroma_features)

        for i in range(n):
            for j in range(i + 5, n):  # At least 10 seconds apart
                vec_i = chroma_features[i]["chroma"]
                vec_j = chroma_features[j]["chroma"]

                norm_i = np.linalg.norm(vec_i)
                norm_j = np.linalg.norm(vec_j)

                if norm_i > 0 and norm_j > 0:
                    similarity = float(np.dot(vec_i, vec_j) / (norm_i * norm_j))

                    if similarity >= min_similarity:
                        similar_pairs.append({
                            "time_a": round(chroma_features[i]["time"], 3),
                            "time_b": round(chroma_features[j]["time"], 3),
                            "similarity": round(similarity, 3),
                        })

        # Sort by similarity and take top results
        similar_pairs.sort(key=lambda x: -x["similarity"])

        return {
            "success": True,
            "duration": round(duration, 3),
            "similar_pairs": similar_pairs[:15],  # Top 15 most similar
            "pair_count": len(similar_pairs),
            "tip": "Use similar sections for seamless cuts - audio will sound continuous when cutting from time_a to time_b.",
        }

    async def get_safe_cut_points(self, audio_path: str, analysis: MusicAnalysis = None) -> dict:
        """Get recommended safe cut points combining multiple analyses.

        Combines phrase boundaries, vocal detection, and energy to suggest
        the best places to cut the audio.

        Args:
            audio_path: Path to audio file
            analysis: Optional existing MusicAnalysis to use

        Returns:
            Dict with safe cut points and their quality scores
        """
        if analysis is None:
            analysis = await self.analyze(audio_path)

        # Get phrase boundaries
        phrases = await self.get_phrase_boundaries(audio_path)
        phrase_times = set(phrases.get("phrase_boundaries", []))

        # Get vocal activity
        vocals = await self.detect_vocal_activity(audio_path)
        vocal_safe = set(vocals.get("safe_cut_points", []))

        # Combine with downbeats
        downbeat_times = set(analysis.downbeats)

        # Score each potential cut point
        cut_points = []

        for time in sorted(downbeat_times):
            score = 0.5  # Base score for being on a downbeat

            # Bonus for phrase boundary
            if any(abs(time - pt) < 0.1 for pt in phrase_times):
                score += 0.3

            # Bonus for instrumental section
            if any(abs(time - vs) < 0.5 for vs in vocal_safe):
                score += 0.2

            # Get energy context
            energy = analysis.get_energy_at(time)

            cut_points.append({
                "time": round(time, 3),
                "score": round(min(score, 1.0), 2),
                "on_phrase_boundary": any(abs(time - pt) < 0.1 for pt in phrase_times),
                "in_instrumental": any(abs(time - vs) < 0.5 for vs in vocal_safe),
                "energy": round(energy, 2),
            })

        # Sort by score
        cut_points.sort(key=lambda x: -x["score"])

        return {
            "success": True,
            "cut_points": cut_points,
            "best_cuts": [cp for cp in cut_points if cp["score"] >= 0.7],
            "tip": "Higher score = safer cut. Prefer phrase boundaries (score >= 0.8) for professional edits.",
        }

    async def detect_impacts(self, audio_path: str) -> dict:
        """Detect percussive impacts (hits, booms, stingers).

        Args:
            audio_path: Path to audio file

        Returns:
            Dict with impact times and strengths
        """
        if not self._analyzer:
            raise MusicAnalysisError("Service not connected")

        if hasattr(self._analyzer, 'detect_impacts'):
            return await self._analyzer.detect_impacts(audio_path)

        # Fallback using cached analysis
        analysis = await self.analyze(audio_path)
        # Use downbeats with high energy as proxy for impacts
        impacts = []
        for db in analysis.downbeats:
            energy = analysis.get_energy_at(db)
            if energy > 0.7:  # High energy downbeats are likely impacts
                impacts.append({
                    "time": round(db, 3),
                    "strength": round(energy, 2),
                    "type": "downbeat_hit",
                })

        return {
            "success": True,
            "impacts": impacts,
            "impact_count": len(impacts),
            "tip": "Sync video cuts or reveals to impact times for maximum effect.",
        }

    async def detect_builds_and_drops(self, audio_path: str) -> dict:
        """Detect build-up sections and drops.

        Uses ADAPTIVE thresholds based on the track's own statistics.

        Args:
            audio_path: Path to audio file

        Returns:
            Dict with build and drop locations
        """
        if not self._analyzer:
            raise MusicAnalysisError("Service not connected")

        if hasattr(self._analyzer, 'detect_builds_and_drops'):
            return await self._analyzer.detect_builds_and_drops(audio_path)

        # Fallback using energy curve analysis with adaptive thresholds
        analysis = await self.analyze(audio_path)
        energy_curve = analysis.energy_curve

        if not energy_curve:
            return {"success": False, "error": "No energy data"}

        # Normalize energy to 0-1 range for this track
        energies = [e for _, e in energy_curve]
        min_e, max_e = min(energies), max(energies)
        energy_range = max_e - min_e or 1
        energy_curve_norm = [(t, (e - min_e) / energy_range) for t, e in energy_curve]

        # ADAPTIVE thresholds based on track's variability
        energy_diffs = [abs(energies[i] - energies[i-1]) for i in range(1, len(energies))]
        avg_change = np.mean(energy_diffs) if energy_diffs else 0.01
        std_change = np.std(energy_diffs) if energy_diffs else 0.01

        build_threshold = avg_change * 1.5  # Trend above average
        drop_threshold = avg_change + std_change * 2  # Significant jump

        builds = []
        drops = []
        current_build = None

        window_size = 10
        for i in range(window_size, len(energy_curve_norm) - 1):
            window = energy_curve_norm[i - window_size:i]
            current_time, current_energy = energy_curve_norm[i]
            next_time, next_energy = energy_curve_norm[i + 1]

            window_energies = [e for _, e in window]
            trend = (window_energies[-1] - window_energies[0]) / window_size

            # Detect builds (sustained rising energy above threshold for this track)
            if trend > build_threshold:
                if current_build is None:
                    current_build = {
                        "start_time": energy_curve_norm[i - window_size][0],
                        "energies": [current_energy]
                    }
                else:
                    current_build["energies"].append(current_energy)
            elif current_build is not None:
                # End build
                duration = current_time - current_build["start_time"]
                if duration >= 1.0:  # Min 1 second
                    builds.append({
                        "start_time": round(current_build["start_time"], 3),
                        "end_time": round(current_time, 3),
                        "duration": round(duration, 3),
                        "peak_energy": round(max(current_build["energies"]), 2),
                        "intensity": round(max(current_build["energies"]) - current_build["energies"][0], 2),
                    })
                current_build = None

            # Detect drops (sudden significant energy increase for this track)
            energy_jump = next_energy - current_energy
            if energy_jump > drop_threshold and next_energy > 0.5:
                drops.append({
                    "time": round(next_time, 3),
                    "energy_before": round(current_energy, 2),
                    "energy_after": round(next_energy, 2),
                    "intensity": round(energy_jump, 2),
                })

        # Deduplicate nearby drops
        merged_drops = []
        for drop in drops:
            if not merged_drops or drop["time"] - merged_drops[-1]["time"] > 1.0:
                merged_drops.append(drop)
            elif drop["intensity"] > merged_drops[-1]["intensity"]:
                merged_drops[-1] = drop

        # Dynamic range info
        dynamic_ratio = max_e / min_e if min_e > 0 else 1
        style_hint = ""
        if dynamic_ratio < 3:
            style_hint = "Track has limited dynamics - builds/drops may be subtle."

        return {
            "success": True,
            "builds": builds,
            "drops": merged_drops,
            "build_count": len(builds),
            "drop_count": len(merged_drops),
            "biggest_drop": max(merged_drops, key=lambda x: x["intensity"]) if merged_drops else None,
            "dynamic_range": round(dynamic_ratio, 1),
            "style_hint": style_hint,
            "tip": "Use builds for increasing tension. Drops are perfect for big reveals or title cards.",
        }

    async def get_dynamics(self, audio_path: str) -> dict:
        """Get dynamic sections (quiet vs loud).

        Uses ADAPTIVE thresholds based on the track's own energy distribution,
        using percentiles rather than fixed values. Works for both compressed
        pop (narrow range) and dynamic classical (wide range).

        Args:
            audio_path: Path to audio file

        Returns:
            Dict with quiet and loud sections
        """
        if not self._analyzer:
            raise MusicAnalysisError("Service not connected")

        analysis = await self.analyze(audio_path)
        energy_curve = analysis.energy_curve

        if not energy_curve:
            return {"success": False, "error": "No energy data"}

        # ADAPTIVE thresholds using percentiles of this track's energy
        energies = [e for _, e in energy_curve]
        p25 = np.percentile(energies, 25)  # Bottom quartile = quiet
        p75 = np.percentile(energies, 75)  # Top quartile = loud

        # Classify into quiet/medium/loud based on track's own distribution
        sections = []
        current_section = None

        for time, energy in energy_curve:
            if energy <= p25:
                level = "quiet"
            elif energy >= p75:
                level = "loud"
            else:
                level = "medium"

            if current_section is None:
                current_section = {"start": time, "level": level, "energies": [energy]}
            elif current_section["level"] == level:
                current_section["energies"].append(energy)
            else:
                # Finalize current section
                current_section["end"] = time
                current_section["avg_energy"] = sum(current_section["energies"]) / len(current_section["energies"])
                del current_section["energies"]
                if current_section["end"] - current_section["start"] >= 0.5:  # Min 0.5s
                    sections.append(current_section)
                current_section = {"start": time, "level": level, "energies": [energy]}

        # Finalize last section
        if current_section and current_section.get("energies"):
            current_section["end"] = energy_curve[-1][0]
            current_section["avg_energy"] = sum(current_section["energies"]) / len(current_section["energies"])
            del current_section["energies"]
            if current_section["end"] - current_section["start"] >= 0.5:
                sections.append(current_section)

        # Format output
        formatted = []
        for s in sections:
            formatted.append({
                "start_time": round(s["start"], 3),
                "end_time": round(s["end"], 3),
                "duration": round(s["end"] - s["start"], 3),
                "level": s["level"],
                "avg_energy": round(s["avg_energy"], 2),
            })

        quiet_sections = [s for s in formatted if s["level"] == "quiet"]
        loud_sections = [s for s in formatted if s["level"] == "loud"]

        # Characterize the dynamic profile
        dynamic_ratio = p75 / p25 if p25 > 0 else 1
        if dynamic_ratio < 1.5:
            dynamic_profile = "compressed"
            profile_tip = "Track has limited dynamics - intensity differences are subtle."
        elif dynamic_ratio > 3:
            dynamic_profile = "dynamic"
            profile_tip = "Track has wide dynamics - clear contrast between quiet and loud."
        else:
            dynamic_profile = "moderate"
            profile_tip = "Track has moderate dynamics."

        return {
            "success": True,
            "sections": formatted,
            "quiet_sections": quiet_sections,
            "loud_sections": loud_sections,
            "dynamic_profile": dynamic_profile,
            "dynamic_ratio": round(dynamic_ratio, 2),
            "thresholds": {"quiet_below": round(p25, 3), "loud_above": round(p75, 3)},
            "tip": f"Use quiet sections for dialogue or intimate moments. Loud sections for action and reveals. {profile_tip}",
        }

    async def get_musical_mood(self, audio_path: str) -> dict:
        """Analyze the overall mood/emotion of the track.

        Uses multiple factors beyond just major/minor key:
        - Energy profile (dynamic vs static)
        - Tempo (relative to genre norms)
        - Spectral characteristics
        - Key (as one factor, not the only one)

        Args:
            audio_path: Path to audio file

        Returns:
            Dict with mood analysis
        """
        if not self._analyzer:
            raise MusicAnalysisError("Service not connected")

        if hasattr(self._analyzer, 'get_musical_mood'):
            return await self._analyzer.get_musical_mood(audio_path)

        # Fallback: infer mood from multiple factors
        analysis = await self.analyze(audio_path)
        energy_curve = analysis.energy_curve

        # Key is ONE factor, not the only one
        key = analysis.key or ""
        is_minor = "minor" in key.lower() or "min" in key.lower()

        # Energy statistics
        energies = [e for _, e in energy_curve] if energy_curve else [0.5]
        avg_energy = np.mean(energies)
        energy_variance = np.var(energies)
        max_energy = max(energies)
        min_energy = min(energies)
        energy_range = max_energy - min_energy

        # Tempo (normalize to 60-180 BPM typical range)
        tempo = analysis.tempo
        tempo_normalized = (tempo - 60) / 120  # 0 = slow, 1 = fast
        tempo_normalized = max(0, min(1, tempo_normalized))

        # Energy trend (rising, falling, or flat)
        if len(energies) > 10:
            first_quarter = np.mean(energies[:len(energies)//4])
            last_quarter = np.mean(energies[-len(energies)//4:])
            energy_trend = last_quarter - first_quarter  # Positive = building, negative = declining
        else:
            energy_trend = 0

        # Calculate valence (positive/negative emotion)
        # Key matters, but energy dynamics and tempo matter more
        valence = 0.5  # Start neutral
        valence += -0.15 if is_minor else 0.15  # Key contributes 15%
        valence += tempo_normalized * 0.2 - 0.1  # Fast = slightly more positive
        valence += energy_trend * 0.3  # Building energy = more positive/hopeful
        valence = max(0, min(1, valence))

        # Calculate arousal (energy/intensity)
        arousal = (avg_energy * 0.4 + tempo_normalized * 0.3 + energy_variance * 2 * 0.3)
        arousal = max(0, min(1, arousal))

        # Map to mood categories using a more nuanced grid
        # High arousal + high valence = triumphant, energetic, exciting
        # High arousal + low valence = intense, aggressive, anxious
        # Low arousal + high valence = peaceful, hopeful, tender
        # Low arousal + low valence = melancholic, dark, mysterious

        if arousal > 0.6:
            if valence > 0.6:
                primary_mood = "triumphant"
                secondary_mood = "powerful"
                trailer_use = "Victory moments, hero reveals, climactic action"
            elif valence > 0.4:
                primary_mood = "energetic"
                secondary_mood = "driving"
                trailer_use = "Action sequences, chase scenes, montages"
            else:
                primary_mood = "intense"
                secondary_mood = "aggressive"
                trailer_use = "Conflict, danger, villain moments, battle"
        elif arousal > 0.35:
            if valence > 0.6:
                primary_mood = "uplifting"
                secondary_mood = "inspiring"
                trailer_use = "Character growth, turning points, hope"
            elif valence > 0.4:
                primary_mood = "atmospheric"
                secondary_mood = "cinematic"
                trailer_use = "World-building, transitions, general use"
            else:
                primary_mood = "tense"
                secondary_mood = "suspenseful"
                trailer_use = "Mystery, thriller moments, building dread"
        else:
            if valence > 0.6:
                primary_mood = "peaceful"
                secondary_mood = "serene"
                trailer_use = "Resolution, quiet moments, epilogue"
            elif valence > 0.4:
                primary_mood = "reflective"
                secondary_mood = "contemplative"
                trailer_use = "Character moments, backstory, emotion"
            else:
                primary_mood = "melancholic"
                secondary_mood = "dark"
                trailer_use = "Loss, tragedy, horror, despair"

        # Add energy profile description
        if energy_range > 0.5:
            energy_profile = "highly dynamic"
        elif energy_range > 0.25:
            energy_profile = "moderately dynamic"
        else:
            energy_profile = "consistent"

        if energy_trend > 0.1:
            trend_desc = "builds throughout"
        elif energy_trend < -0.1:
            trend_desc = "declines/resolves"
        else:
            trend_desc = "maintains energy"

        return {
            "success": True,
            "primary_mood": primary_mood,
            "secondary_mood": secondary_mood,
            "valence": round(valence, 2),
            "arousal": round(arousal, 2),
            "key": key,
            "tempo_bpm": round(tempo, 1),
            "avg_energy": round(avg_energy, 2),
            "energy_profile": energy_profile,
            "energy_trend": trend_desc,
            "trailer_use": trailer_use,
            "mood_description": f"{primary_mood.title()} / {secondary_mood} - {energy_profile}, {trend_desc}",
            "tip": f"Best for: {trailer_use}. Match footage emotion to music mood for coherence.",
        }


    async def detect_impacts(self, audio_path: str) -> dict:
        """Detect percussive impacts using onset detection.

        Uses Essentia's onset detection to find sudden percussive hits,
        booms, and stingers - the key sync points for trailer editing.

        Uses ADAPTIVE thresholds based on the track's own statistics,
        so it works across genres (EDM, classical, jazz, etc.).

        Args:
            audio_path: Path to audio file

        Returns:
            Dict with impact times and strengths
        """
        if not self.is_available():
            raise MusicAnalysisError("Essentia is not available")

        es = self._essentia
        path = Path(audio_path)

        if not path.exists():
            raise MusicAnalysisError(f"Audio file not found: {audio_path}")

        # Load audio
        loader = es.MonoLoader(filename=str(path), sampleRate=44100)
        audio = loader()
        sr = 44100

        # Use onset detection for impacts
        od = es.OnsetDetection(method='complex')
        w = es.Windowing(type='hann')
        fft = es.FFT()
        c2p = es.CartesianToPolar()
        pool = []

        frame_size = 1024
        hop_size = 512

        for frame in es.FrameGenerator(audio, frameSize=frame_size, hopSize=hop_size):
            mag, phase = c2p(fft(w(frame)))
            pool.append(od(mag, phase))

        # Find peaks in onset function
        onsets = es.Onsets()
        onset_times = onsets(np.array([pool]), [1])

        # Calculate strength at each onset
        raw_impacts = []
        for t in onset_times:
            sample_idx = int(t * sr)
            window_start = max(0, sample_idx - 512)
            window_end = min(len(audio), sample_idx + 512)
            window = audio[window_start:window_end]
            strength = float(np.sqrt(np.mean(window ** 2)))
            raw_impacts.append({"time": float(t), "strength": strength})

        if not raw_impacts:
            return {"success": True, "impacts": [], "impact_count": 0, "strongest_impacts": []}

        # ADAPTIVE thresholds based on track statistics
        strengths = [imp["strength"] for imp in raw_impacts]
        mean_strength = np.mean(strengths)
        std_strength = np.std(strengths)
        max_strength = max(strengths)

        # Include impacts above mean (relative to this track)
        # Strong impacts are 1 std above mean
        include_threshold = mean_strength
        strong_threshold = mean_strength + std_strength

        impacts = []
        for imp in raw_impacts:
            if imp["strength"] > include_threshold:
                # Normalize strength relative to track's max
                normalized = imp["strength"] / max_strength if max_strength > 0 else 0
                impacts.append({
                    "time": round(imp["time"], 3),
                    "strength": round(normalized, 2),
                    "type": "percussive_hit" if imp["strength"] > strong_threshold else "accent",
                })

        # Sort and deduplicate (merge nearby impacts)
        impacts.sort(key=lambda x: x["time"])
        merged = []
        for imp in impacts:
            if not merged or imp["time"] - merged[-1]["time"] > 0.1:
                merged.append(imp)
            elif imp["strength"] > merged[-1]["strength"]:
                merged[-1] = imp

        return {
            "success": True,
            "impacts": merged,
            "impact_count": len(merged),
            "strongest_impacts": sorted(merged, key=lambda x: -x["strength"])[:10],
            "tip": "Sync video cuts or reveals to impact times. Strongest impacts = best for title cards.",
        }

    async def detect_builds_and_drops(self, audio_path: str) -> dict:
        """Detect build-up sections and drops using spectral analysis.

        Builds are rising tension (often with filter sweeps, increasing density).
        Drops are sudden energy increases (bass comes in, big hit).

        Uses ADAPTIVE thresholds based on the track's dynamic range,
        so it works for both compressed pop and dynamic classical.

        Args:
            audio_path: Path to audio file

        Returns:
            Dict with build and drop locations
        """
        if not self.is_available():
            raise MusicAnalysisError("Essentia is not available")

        es = self._essentia
        path = Path(audio_path)

        if not path.exists():
            raise MusicAnalysisError(f"Audio file not found: {audio_path}")

        # Load audio
        loader = es.MonoLoader(filename=str(path), sampleRate=22050)
        audio = loader()
        sr = 22050
        duration = len(audio) / sr

        # Compute features in windows
        # Use power-of-2 frame size for FFT (required by Essentia)
        frame_size = 8192  # ~370ms at 22050Hz, power of 2
        hop_size = int(sr * 0.1)  # 100ms hop

        energy_curve = []
        spectral_centroid_curve = []  # Brightness indicator

        windowing = es.Windowing(type='hann', size=frame_size)
        spectrum_algo = es.Spectrum(size=frame_size)
        centroid_algo = es.Centroid()

        for i in range(0, len(audio) - frame_size, hop_size):
            frame = audio[i:i + frame_size]
            timestamp = i / sr

            # RMS energy
            rms = float(np.sqrt(np.mean(frame ** 2)))
            energy_curve.append((timestamp, rms))

            # Spectral centroid (brightness - rises during builds)
            windowed = windowing(frame)
            spectrum = spectrum_algo(windowed)
            centroid = centroid_algo(spectrum)
            spectral_centroid_curve.append((timestamp, float(centroid)))

        # Normalize to 0-1 range
        max_energy = max(e for _, e in energy_curve) or 1
        min_energy = min(e for _, e in energy_curve)
        energy_range = max_energy - min_energy or 1
        energy_curve_norm = [(t, (e - min_energy) / energy_range) for t, e in energy_curve]

        max_centroid = max(c for _, c in spectral_centroid_curve) or 1
        min_centroid = min(c for _, c in spectral_centroid_curve)
        centroid_range = max_centroid - min_centroid or 1
        centroid_curve_norm = [(t, (c - min_centroid) / centroid_range) for t, c in spectral_centroid_curve]

        # ADAPTIVE thresholds based on track's variability
        energy_values = [e for _, e in energy_curve_norm]
        centroid_values = [c for _, c in centroid_curve_norm]

        # Calculate typical change rates for this track
        energy_diffs = [abs(energy_values[i] - energy_values[i-1]) for i in range(1, len(energy_values))]
        centroid_diffs = [abs(centroid_values[i] - centroid_values[i-1]) for i in range(1, len(centroid_values))]

        avg_energy_change = np.mean(energy_diffs) if energy_diffs else 0.01
        avg_centroid_change = np.mean(centroid_diffs) if centroid_diffs else 0.01

        # Build threshold: sustained change above average
        build_energy_threshold = avg_energy_change * 1.5
        build_centroid_threshold = avg_centroid_change * 1.5

        # Drop threshold: change significantly above average (relative to track's range)
        drop_threshold = max(0.1, np.std(energy_diffs) * 2) if energy_diffs else 0.15

        # Detect builds (rising energy AND brightness over time)
        builds = []
        current_build = None

        for i in range(5, len(energy_curve_norm)):
            t, e = energy_curve_norm[i]
            _, c = centroid_curve_norm[i]

            # Look at trend over last 5 samples (0.5s)
            prev_energies = [energy_curve_norm[j][1] for j in range(i - 5, i)]
            prev_centroids = [centroid_curve_norm[j][1] for j in range(i - 5, i)]

            energy_trend = (e - prev_energies[0]) / 5
            centroid_trend = (c - prev_centroids[0]) / 5

            is_building = energy_trend > build_energy_threshold and centroid_trend > build_centroid_threshold * 0.5

            if is_building:
                if current_build is None:
                    current_build = {"start_time": t, "energies": [e], "centroids": [c]}
                else:
                    current_build["energies"].append(e)
                    current_build["centroids"].append(c)
            elif current_build is not None:
                # End build - use adaptive minimum duration based on tempo
                build_duration = t - current_build["start_time"]
                min_build_duration = max(1.0, duration * 0.03)  # At least 3% of track or 1s

                if build_duration >= min_build_duration:
                    builds.append({
                        "start_time": round(current_build["start_time"], 3),
                        "end_time": round(t, 3),
                        "duration": round(build_duration, 3),
                        "peak_energy": round(max(current_build["energies"]), 2),
                        "intensity": round(max(current_build["energies"]) - current_build["energies"][0], 2),
                    })
                current_build = None

        # Detect drops (sudden large energy increase - relative to this track)
        drops = []
        for i in range(1, len(energy_curve_norm)):
            prev_t, prev_e = energy_curve_norm[i - 1]
            t, e = energy_curve_norm[i]

            energy_jump = e - prev_e
            # Adaptive: jump must be significant for THIS track AND reach upper energy range
            if energy_jump > drop_threshold and e > 0.5:
                drops.append({
                    "time": round(t, 3),
                    "energy_before": round(prev_e, 2),
                    "energy_after": round(e, 2),
                    "intensity": round(energy_jump, 2),
                })

        # Deduplicate nearby drops (keep strongest within 1s window)
        merged_drops = []
        for drop in drops:
            if not merged_drops or drop["time"] - merged_drops[-1]["time"] > 1.0:
                merged_drops.append(drop)
            elif drop["intensity"] > merged_drops[-1]["intensity"]:
                merged_drops[-1] = drop

        # Characterize the track's style
        dynamic_range = max_energy / min_energy if min_energy > 0 else 10
        style_hint = ""
        if dynamic_range < 3:
            style_hint = "This track has limited dynamic range (compressed). Drops may be subtle."
        elif dynamic_range > 10:
            style_hint = "This track has wide dynamic range. Builds and drops should be very pronounced."

        return {
            "success": True,
            "builds": builds,
            "drops": merged_drops,
            "build_count": len(builds),
            "drop_count": len(merged_drops),
            "biggest_drop": max(merged_drops, key=lambda x: x["intensity"]) if merged_drops else None,
            "dynamic_range": round(dynamic_range, 1),
            "style_hint": style_hint,
            "tip": "Use the biggest drop for your main reveal or title card. Build sections create anticipation.",
        }

    async def get_musical_mood(self, audio_path: str) -> dict:
        """Analyze musical mood using Essentia features.

        Uses multiple factors for nuanced mood detection:
        - Key (major/minor) - one factor, not the only one
        - Energy profile and dynamics
        - Spectral complexity
        - Dissonance (harmonic tension)
        - Tempo

        Args:
            audio_path: Path to audio file

        Returns:
            Dict with mood analysis
        """
        if not self.is_available():
            raise MusicAnalysisError("Essentia is not available")

        es = self._essentia
        path = Path(audio_path)

        if not path.exists():
            raise MusicAnalysisError(f"Audio file not found: {audio_path}")

        # Load audio
        loader = es.MonoLoader(filename=str(path), sampleRate=44100)
        audio = loader()

        # Get basic analysis for mood inference
        analysis = await self.analyze(audio_path)

        # Key detection - one factor among many
        key = analysis.key or ""
        is_minor = "minor" in key.lower()

        # Energy statistics
        energies = [e for _, e in analysis.energy_curve] if analysis.energy_curve else [0.5]
        avg_energy = np.mean(energies)
        energy_variance = np.var(energies)
        max_energy = max(energies)
        min_energy = min(energies)
        energy_range = max_energy - min_energy

        # Energy trend
        if len(energies) > 10:
            first_quarter = np.mean(energies[:len(energies)//4])
            last_quarter = np.mean(energies[-len(energies)//4:])
            energy_trend = last_quarter - first_quarter
        else:
            energy_trend = 0

        # Tempo (normalize to typical range)
        tempo = analysis.tempo
        tempo_normalized = (tempo - 60) / 120
        tempo_normalized = max(0, min(1, tempo_normalized))

        # Compute Essentia-specific features
        try:
            complexity = es.SpectralComplexity()(audio)
            complexity_normalized = min(complexity / 100, 1.0)
        except:
            complexity_normalized = 0.5

        try:
            # Use power-of-2 frame size for FFT
            frame_size = 32768  # Closest power of 2 to 44100
            frame = audio[:frame_size] if len(audio) >= frame_size else audio
            if len(frame) < frame_size:
                frame = np.pad(frame, (0, frame_size - len(frame)))
            spectrum = es.Spectrum(size=frame_size)(es.Windowing(type='hann', size=frame_size)(frame))
            freqs, mags = es.SpectralPeaks()(spectrum)
            dissonance = es.Dissonance()(freqs, mags) if len(freqs) > 0 else 0.5
        except Exception:
            dissonance = 0.5

        # Calculate valence with multiple factors
        valence = 0.5  # Start neutral
        valence += -0.1 if is_minor else 0.1  # Key contributes 10%
        valence -= dissonance * 0.15  # Dissonance reduces positivity
        valence += tempo_normalized * 0.15 - 0.075  # Tempo contributes
        valence += energy_trend * 0.2  # Building = more positive
        valence = max(0, min(1, valence))

        # Calculate arousal with multiple factors
        arousal = (
            avg_energy * 0.3 +
            tempo_normalized * 0.25 +
            complexity_normalized * 0.2 +
            energy_variance * 2 * 0.15 +
            dissonance * 0.1  # Dissonance adds tension/arousal
        )
        arousal = max(0, min(1, arousal))

        # Map to mood categories
        if arousal > 0.6:
            if valence > 0.6:
                primary = "triumphant"
                secondary = "powerful"
                trailer_use = "Victory moments, hero reveals, climactic action"
            elif valence > 0.4:
                primary = "energetic"
                secondary = "driving"
                trailer_use = "Action sequences, chase scenes, montages"
            else:
                primary = "intense"
                secondary = "aggressive"
                trailer_use = "Conflict, danger, villain moments, battle"
        elif arousal > 0.35:
            if valence > 0.6:
                primary = "uplifting"
                secondary = "inspiring"
                trailer_use = "Character growth, turning points, hope"
            elif valence > 0.4:
                primary = "atmospheric"
                secondary = "cinematic"
                trailer_use = "World-building, transitions, general use"
            else:
                primary = "tense"
                secondary = "suspenseful"
                trailer_use = "Mystery, thriller moments, building dread"
        else:
            if valence > 0.6:
                primary = "peaceful"
                secondary = "serene"
                trailer_use = "Resolution, quiet moments, epilogue"
            elif valence > 0.4:
                primary = "reflective"
                secondary = "contemplative"
                trailer_use = "Character moments, backstory, emotion"
            else:
                primary = "melancholic"
                secondary = "dark"
                trailer_use = "Loss, tragedy, horror, despair"

        # Energy profile description
        if energy_range > 0.5:
            energy_profile = "highly dynamic"
        elif energy_range > 0.25:
            energy_profile = "moderately dynamic"
        else:
            energy_profile = "consistent"

        if energy_trend > 0.1:
            trend_desc = "builds throughout"
        elif energy_trend < -0.1:
            trend_desc = "declines/resolves"
        else:
            trend_desc = "maintains energy"

        return {
            "success": True,
            "primary_mood": primary,
            "secondary_mood": secondary,
            "valence": round(valence, 2),
            "arousal": round(arousal, 2),
            "key": key,
            "tempo_bpm": round(tempo, 1),
            "dissonance": round(dissonance, 2),
            "complexity": round(complexity_normalized, 2),
            "avg_energy": round(avg_energy, 2),
            "energy_profile": energy_profile,
            "energy_trend": trend_desc,
            "trailer_use": trailer_use,
            "mood_description": f"{primary.title()} / {secondary} - {energy_profile}, {trend_desc}",
            "tip": f"Best for: {trailer_use}. Match footage emotion to music mood.",
        }


class LibrosaMusicAnalyzer(BaseMusicAnalyzer):
    """Fallback music analyzer using Librosa.

    Librosa is easier to install (pure Python) but may be less accurate
    for complex rhythm detection compared to Essentia.
    """

    def __init__(self):
        self._librosa = None
        self._available: Optional[bool] = None

    def is_available(self) -> bool:
        """Check if Librosa is installed."""
        if self._available is not None:
            return self._available

        try:
            import librosa

            self._librosa = librosa
            self._available = True
            logger.info("librosa.available", version=librosa.__version__)
        except ImportError:
            self._available = False
            logger.warning("librosa.not_available", hint="pip install librosa")

        return self._available

    async def analyze(self, audio_path: str) -> MusicAnalysis:
        """Analyze audio file using Librosa algorithms."""
        if not self.is_available():
            raise MusicAnalysisError("Librosa is not available")

        librosa = self._librosa
        path = Path(audio_path)

        if not path.exists():
            raise MusicAnalysisError(f"Audio file not found: {audio_path}")

        logger.info("librosa.analyzing", path=audio_path)

        try:
            # Load audio
            y, sr = librosa.load(str(path), sr=22050, mono=True)
            duration = librosa.get_duration(y=y, sr=sr)

            # Tempo and beat tracking
            # librosa 0.10+ returns tempo as an ndarray; extract scalar
            tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
            tempo = float(tempo) if hasattr(tempo, '__len__') else float(tempo)
            beat_times = librosa.frames_to_time(beat_frames, sr=sr).tolist()

            # Estimate downbeats (every 4th beat, starting from first)
            # Librosa doesn't have true downbeat detection
            downbeats = [beat_times[i] for i in range(0, len(beat_times), 4)]

            # RMS energy curve
            rms = librosa.feature.rms(y=y)[0]
            times = librosa.frames_to_time(range(len(rms)), sr=sr)

            # Normalize RMS to 0-1
            max_rms = rms.max() if rms.max() > 0 else 1.0
            rms_normalized = rms / max_rms

            energy_curve = list(zip(times.tolist(), rms_normalized.tolist()))

            # Simple segmentation based on energy
            segments = self._simple_segmentation(energy_curve, duration)

            # Build beat list
            beat_list = []
            downbeat_set = set(round(d, 2) for d in downbeats)
            for i, b in enumerate(beat_times):
                is_downbeat = round(b, 2) in downbeat_set
                strength = 1.0 if is_downbeat else 0.6
                beat_list.append(Beat(timestamp=b, strength=strength, is_downbeat=is_downbeat))

            # Cut points
            cut_points = sorted(set(downbeats + [s.start_time for s in segments]))

            logger.info(
                "librosa.analysis_complete",
                duration=duration,
                bpm=float(tempo),
                beat_count=len(beat_times),
            )

            return MusicAnalysis(
                duration=duration,
                tempo=float(tempo),
                beats=beat_list,
                downbeats=downbeats,
                segments=segments,
                energy_curve=energy_curve,
                cut_points=cut_points,
            )

        except Exception as e:
            logger.error("librosa.analysis_failed", error=str(e))
            raise MusicAnalysisError(f"Librosa analysis failed: {e}") from e

    def _simple_segmentation(
        self, energy_curve: list[tuple[float, float]], duration: float
    ) -> list[MusicSegment]:
        """Simple energy-based segmentation."""
        if not energy_curve:
            return []

        # Divide into 4 segments
        quarter = duration / 4
        segments = []

        for i, name in enumerate(["intro", "build", "climax", "outro"]):
            start = i * quarter
            end = (i + 1) * quarter
            quarter_energy = [e for t, e in energy_curve if start <= t < end]
            avg_energy = sum(quarter_energy) / len(quarter_energy) if quarter_energy else 0.5

            segments.append(
                MusicSegment(
                    name=name,
                    start_time=start,
                    end_time=end,
                    avg_energy=avg_energy,
                )
            )

        return segments


class MusicAnalysisService:
    """High-level music analysis service with automatic backend selection.

    Tries Essentia first, falls back to Librosa if unavailable.
    Caches analysis results to avoid re-analyzing the same file.
    """

    def __init__(self):
        self._analyzer: Optional[BaseMusicAnalyzer] = None
        self._backend: Optional[str] = None
        self._cache: dict[str, MusicAnalysis] = {}  # Cache by file path

    async def connect(self) -> None:
        """Initialize the analyzer, selecting the best available backend."""
        # Try Essentia first
        essentia_analyzer = EssentiaMusicAnalyzer()
        if essentia_analyzer.is_available():
            self._analyzer = essentia_analyzer
            self._backend = "essentia"
            logger.info("music_analysis_service.using_essentia")
            return

        # Fall back to Librosa
        librosa_analyzer = LibrosaMusicAnalyzer()
        if librosa_analyzer.is_available():
            self._analyzer = librosa_analyzer
            self._backend = "librosa"
            logger.info("music_analysis_service.using_librosa")
            return

        raise MusicAnalysisError(
            "No music analysis backend available. "
            "Install essentia (pip install essentia) or librosa (pip install librosa)."
        )

    async def close(self) -> None:
        """Clean up resources."""
        self._analyzer = None
        self._backend = None
        logger.info("music_analysis_service.closed")

    @property
    def backend(self) -> Optional[str]:
        """Return the name of the active backend."""
        return self._backend

    async def analyze(self, audio_path: str, use_cache: bool = True) -> MusicAnalysis:
        """Analyze an audio file.

        Args:
            audio_path: Path to the audio file (mp3, wav, etc.)
            use_cache: Whether to use cached results (default True)

        Returns:
            MusicAnalysis with tempo, beats, segments, and energy curve.

        Raises:
            MusicAnalysisError: If analysis fails or no backend is available.
        """
        if not self._analyzer:
            raise MusicAnalysisError("Service not connected. Call connect() first.")

        # Check cache
        cache_key = str(Path(audio_path).resolve())
        if use_cache and cache_key in self._cache:
            logger.info("music_analysis.cache_hit", path=audio_path, cache_key=cache_key)
            return self._cache[cache_key]

        # Analyze and cache
        logger.info("music_analysis.analyzing", path=audio_path, cache_key=cache_key, cache_size=len(self._cache))
        analysis = await self._analyzer.analyze(audio_path)
        self._cache[cache_key] = analysis
        logger.info("music_analysis.cached", cache_key=cache_key, cache_size=len(self._cache))
        return analysis

    async def analyze_track(self, track: MusicTrack) -> MusicTrack:
        """Analyze a MusicTrack and populate its analysis field.

        Args:
            track: MusicTrack with file_path set.

        Returns:
            The same track with analysis populated.
        """
        analysis = await self.analyze(track.file_path)
        track.analysis = analysis
        track.duration = analysis.duration
        return track

    async def get_phrase_boundaries(self, audio_path: str, bars_per_phrase: int = 4) -> dict:
        """Get musical phrase boundaries for natural cut points.

        This is a fast calculation using cached analysis data - no re-analysis needed.

        Args:
            audio_path: Path to audio file
            bars_per_phrase: Bars per phrase (4 or 8)

        Returns:
            Dict with phrase times and boundaries
        """
        import time
        start_time = time.time()

        if not self._analyzer:
            raise MusicAnalysisError("Service not connected")

        # Coerce bars_per_phrase to int (LLM may send unexpected types)
        bars_per_phrase = int(bars_per_phrase)

        # Normalize path for consistent cache key
        normalized_path = str(Path(audio_path).resolve())

        # Get cached analysis (fast if already analyzed)
        logger.info("get_phrase_boundaries.starting", audio_path=normalized_path)
        analysis = await self.analyze(normalized_path)
        logger.info("get_phrase_boundaries.got_analysis", elapsed_ms=round((time.time() - start_time) * 1000))

        # Simple math on existing data - no analyzer call needed
        bpm = float(analysis.tempo)
        duration = analysis.duration
        beats = sorted([b.timestamp for b in analysis.beats])  # Ensure sorted

        if not beats:
            return {"success": False, "error": "No beats detected"}

        # Calculate phrase duration (assuming 4/4 time)
        beats_per_bar = 4
        bar_duration = (60.0 / bpm) * beats_per_bar
        phrase_duration = bar_duration * bars_per_phrase

        # Generate phrase boundaries snapped to beats
        # Use binary search for efficiency (O(log n) instead of O(n) per phrase)
        import bisect

        phrases = []
        phrase_start = 0.0
        idx = 0
        max_phrases = 100  # Safety limit

        while phrase_start < duration and idx < max_phrases:
            phrase_end = min(phrase_start + phrase_duration, duration)

            # Find nearest beat using binary search
            if beats:
                insert_pos = bisect.bisect_left(beats, phrase_end)
                candidates = []
                if insert_pos > 0:
                    candidates.append(beats[insert_pos - 1])
                if insert_pos < len(beats):
                    candidates.append(beats[insert_pos])
                if candidates:
                    nearest_beat_end = min(candidates, key=lambda b: abs(b - phrase_end))
                else:
                    nearest_beat_end = phrase_end
            else:
                nearest_beat_end = phrase_end

            # Ensure we always make forward progress
            if nearest_beat_end <= phrase_start:
                nearest_beat_end = phrase_end

            phrases.append({
                "phrase_index": idx,
                "start_time": round(phrase_start, 3),
                "end_time": round(nearest_beat_end, 3),
                "duration": round(nearest_beat_end - phrase_start, 3),
                "bar_count": bars_per_phrase,
            })

            phrase_start = nearest_beat_end
            idx += 1

        logger.info("get_phrase_boundaries.complete",
                    phrase_count=len(phrases),
                    total_elapsed_ms=round((time.time() - start_time) * 1000))

        return {
            "success": True,
            "tempo_bpm": round(bpm, 1),
            "bar_duration": round(bar_duration, 3),
            "phrase_duration": round(phrase_duration, 3),
            "phrase_count": len(phrases),
            "phrases": phrases,
            "phrase_boundaries": [p["start_time"] for p in phrases] + [phrases[-1]["end_time"]] if phrases else [],
            "tip": "Cut at phrase boundaries for natural-sounding edits.",
        }

    async def detect_vocal_activity(self, audio_path: str) -> dict:
        """Detect vocal/instrumental segments.

        Args:
            audio_path: Path to audio file

        Returns:
            Dict with vocal segments and safe cut points
        """
        if not self._analyzer:
            raise MusicAnalysisError("Service not connected")

        if hasattr(self._analyzer, 'detect_vocal_activity'):
            return await self._analyzer.detect_vocal_activity(audio_path)

        # Fallback - assume no vocal detection
        return {
            "success": True,
            "segments": [],
            "safe_cut_points": [],
            "vocal_percentage": 0,
            "tip": "Vocal detection requires Essentia backend",
        }

    async def find_similar_sections(self, audio_path: str, min_similarity: float = 0.8) -> dict:
        """Find harmonically similar sections.

        Args:
            audio_path: Path to audio file
            min_similarity: Minimum similarity threshold

        Returns:
            Dict with similar section pairs
        """
        if not self._analyzer:
            raise MusicAnalysisError("Service not connected")

        if hasattr(self._analyzer, 'find_similar_sections'):
            return await self._analyzer.find_similar_sections(audio_path, min_similarity)

        # Fallback
        return {
            "success": True,
            "similar_pairs": [],
            "pair_count": 0,
            "tip": "Similar section detection requires Essentia backend",
        }

    async def get_safe_cut_points(self, audio_path: str) -> dict:
        """Get recommended safe cut points (fast version using cached data).

        Uses phrase boundaries from cached analysis.

        Args:
            audio_path: Path to audio file

        Returns:
            Dict with scored cut points
        """
        if not self._analyzer:
            raise MusicAnalysisError("Service not connected")

        # Get cached analysis
        analysis = await self.analyze(audio_path)

        # Get phrase boundaries (uses cached analysis)
        phrases = await self.get_phrase_boundaries(audio_path)
        phrase_times = set(phrases.get("phrase_boundaries", []))

        # Score each downbeat
        cut_points = []
        for time in analysis.downbeats:
            score = 0.6  # Base score for downbeat

            # Bonus for phrase boundary
            if any(abs(time - pt) < 0.2 for pt in phrase_times):
                score += 0.3

            # Energy context
            energy = analysis.get_energy_at(time)

            cut_points.append({
                "time": round(time, 3),
                "score": round(min(score, 1.0), 2),
                "on_phrase_boundary": any(abs(time - pt) < 0.2 for pt in phrase_times),
                "energy": round(energy, 2),
            })

        cut_points.sort(key=lambda x: -x["score"])

        return {
            "success": True,
            "cut_points": cut_points,
            "best_cuts": [cp for cp in cut_points if cp["score"] >= 0.8],
            "tip": "Higher score = safer cut. Prefer phrase boundaries (score >= 0.8).",
        }

    async def detect_impacts(self, audio_path: str) -> dict:
        """Detect percussive impacts (hits, booms, stingers).

        Args:
            audio_path: Path to audio file

        Returns:
            Dict with impact times and strengths
        """
        if not self._analyzer:
            raise MusicAnalysisError("Service not connected")

        if hasattr(self._analyzer, 'detect_impacts'):
            return await self._analyzer.detect_impacts(audio_path)

        # Fallback using cached analysis - use high-energy downbeats as proxy
        analysis = await self.analyze(audio_path)
        impacts = []
        for db in analysis.downbeats:
            energy = analysis.get_energy_at(db)
            if energy > 0.6:
                impacts.append({
                    "time": round(db, 3),
                    "strength": round(energy, 2),
                    "type": "downbeat_hit" if energy > 0.8 else "accent",
                })

        return {
            "success": True,
            "impacts": impacts,
            "impact_count": len(impacts),
            "strongest_impacts": sorted(impacts, key=lambda x: -x["strength"])[:10],
            "tip": "Sync video cuts or reveals to impact times.",
        }

    async def detect_builds_and_drops(self, audio_path: str) -> dict:
        """Detect build-up sections and drops.

        Args:
            audio_path: Path to audio file

        Returns:
            Dict with build and drop locations
        """
        if not self._analyzer:
            raise MusicAnalysisError("Service not connected")

        if hasattr(self._analyzer, 'detect_builds_and_drops'):
            return await self._analyzer.detect_builds_and_drops(audio_path)

        # Fallback using energy curve
        analysis = await self.analyze(audio_path)
        energy_curve = analysis.energy_curve

        if not energy_curve:
            return {"success": False, "error": "No energy data"}

        # Simple build/drop detection from energy
        builds = []
        drops = []

        energies = [e for _, e in energy_curve]
        avg_change = np.mean([abs(energies[i] - energies[i-1]) for i in range(1, len(energies))]) if len(energies) > 1 else 0.01

        for i in range(5, len(energy_curve) - 1):
            t, e = energy_curve[i]
            prev_e = energy_curve[i-5][1]
            next_t, next_e = energy_curve[i + 1]

            # Build detection
            if (e - prev_e) / 5 > avg_change * 1.5:
                if not builds or t - builds[-1].get("end_time", 0) > 2:
                    builds.append({"start_time": round(energy_curve[i-5][0], 3), "end_time": round(t, 3)})

            # Drop detection
            if next_e - e > avg_change * 3 and next_e > 0.6:
                drops.append({
                    "time": round(next_t, 3),
                    "energy_before": round(e, 2),
                    "energy_after": round(next_e, 2),
                    "intensity": round(next_e - e, 2),
                })

        return {
            "success": True,
            "builds": builds,
            "drops": drops,
            "build_count": len(builds),
            "drop_count": len(drops),
            "biggest_drop": max(drops, key=lambda x: x["intensity"]) if drops else None,
            "tip": "Use biggest_drop for title card. Builds for montage sequences.",
        }

    async def get_dynamics(self, audio_path: str) -> dict:
        """Get dynamic sections (quiet vs loud).

        Args:
            audio_path: Path to audio file

        Returns:
            Dict with quiet and loud sections
        """
        if not self._analyzer:
            raise MusicAnalysisError("Service not connected")

        # Use cached analysis
        analysis = await self.analyze(audio_path)
        energy_curve = analysis.energy_curve

        if not energy_curve:
            return {"success": False, "error": "No energy data"}

        # Use percentiles for adaptive thresholds
        energies = [e for _, e in energy_curve]
        p25 = np.percentile(energies, 25)
        p75 = np.percentile(energies, 75)

        sections = []
        current = None

        for time, energy in energy_curve:
            level = "quiet" if energy <= p25 else ("loud" if energy >= p75 else "medium")

            if current is None:
                current = {"start": time, "level": level, "energies": [energy]}
            elif current["level"] == level:
                current["energies"].append(energy)
            else:
                current["end"] = time
                if current["end"] - current["start"] >= 0.5:
                    sections.append({
                        "start_time": round(current["start"], 3),
                        "end_time": round(current["end"], 3),
                        "level": current["level"],
                    })
                current = {"start": time, "level": level, "energies": [energy]}

        if current:
            current["end"] = energy_curve[-1][0]
            if current["end"] - current["start"] >= 0.5:
                sections.append({
                    "start_time": round(current["start"], 3),
                    "end_time": round(current["end"], 3),
                    "level": current["level"],
                })

        return {
            "success": True,
            "sections": sections,
            "quiet_sections": [s for s in sections if s["level"] == "quiet"],
            "loud_sections": [s for s in sections if s["level"] == "loud"],
            "tip": "Match footage intensity to music dynamics.",
        }

    async def get_musical_mood(self, audio_path: str) -> dict:
        """Analyze the mood/emotion of the music.

        Args:
            audio_path: Path to audio file

        Returns:
            Dict with mood analysis
        """
        if not self._analyzer:
            raise MusicAnalysisError("Service not connected")

        if hasattr(self._analyzer, 'get_musical_mood'):
            return await self._analyzer.get_musical_mood(audio_path)

        # Fallback using basic analysis
        analysis = await self.analyze(audio_path)

        key = analysis.key or ""
        is_minor = "minor" in key.lower()
        tempo = analysis.tempo
        energies = [e for _, e in analysis.energy_curve] if analysis.energy_curve else [0.5]
        avg_energy = np.mean(energies)

        # Simple mood inference
        if avg_energy > 0.6 and tempo > 120:
            mood = "energetic"
        elif avg_energy > 0.6:
            mood = "intense"
        elif is_minor and avg_energy < 0.4:
            mood = "melancholic"
        elif not is_minor and avg_energy < 0.4:
            mood = "peaceful"
        else:
            mood = "atmospheric"

        return {
            "success": True,
            "primary_mood": mood,
            "key": key,
            "tempo_bpm": round(tempo, 1),
            "avg_energy": round(avg_energy, 2),
            "tip": "Match footage mood to music mood.",
        }


    async def get_cut_pattern(
        self,
        audio_path: str,
        target_duration: float,
        base_rhythm: int = 4,
        variation_at_climax: bool = True,
    ) -> dict:
        """Generate a consistent cut pattern based on the music's beat grid.

        For rhythmic music, cuts should follow a consistent pattern - not random
        beat groupings. This returns a grid of cut points where EVERY cut is
        exactly N beats apart (e.g., every 4 beats = ~2s at 120 BPM).

        Args:
            audio_path: Path to the audio file
            target_duration: Target trailer duration in seconds
            base_rhythm: Beats per cut (4 = every 4 beats, 2 = every 2 beats)
            variation_at_climax: If True, doubles cut rate during high-energy sections

        Returns:
            Dict with cut pattern, shot durations, and rhythm info
        """
        analysis = await self.analyze(audio_path)

        # Get beat times
        beat_times = [b.timestamp for b in analysis.beats]
        if not beat_times:
            return {"success": False, "error": "No beats detected"}

        # Calculate beat duration
        tempo = analysis.tempo
        beat_duration = 60.0 / tempo

        # Determine cut rhythm based on tempo
        # Fast tempos (>130 BPM): use 4 beats per cut
        # Medium (100-130 BPM): use 4 beats per cut
        # Slow (<100 BPM): use 2 beats per cut
        if base_rhythm == 0:  # Auto-detect
            if tempo > 130:
                base_rhythm = 4
            elif tempo > 100:
                base_rhythm = 4
            else:
                base_rhythm = 2

        # Calculate duration per cut
        cut_duration = beat_duration * base_rhythm

        # Identify energy peaks for variation
        high_energy_times = []
        if variation_at_climax and analysis.energy_curve:
            energies = [e for _, e in analysis.energy_curve]
            threshold = np.percentile(energies, 75)
            for t, e in analysis.energy_curve:
                if e >= threshold and t < target_duration:
                    high_energy_times.append(t)

        # Generate cut pattern
        cuts = []
        current_time = 0.0
        beat_idx = 0
        shot_number = 1

        while current_time < target_duration and beat_idx < len(beat_times):
            # Find the beat at current position
            while beat_idx < len(beat_times) and beat_times[beat_idx] < current_time:
                beat_idx += 1

            if beat_idx >= len(beat_times):
                break

            # Determine rhythm for this section
            is_high_energy = any(abs(current_time - t) < cut_duration for t in high_energy_times)
            rhythm = base_rhythm // 2 if (is_high_energy and variation_at_climax) else base_rhythm

            # Calculate next cut point
            next_beat_idx = beat_idx + rhythm
            if next_beat_idx >= len(beat_times):
                next_cut_time = min(target_duration, beat_times[-1])
            else:
                next_cut_time = beat_times[next_beat_idx]

            # Don't exceed target duration
            if next_cut_time > target_duration:
                next_cut_time = target_duration

            shot_duration = next_cut_time - current_time

            # Only add if duration is meaningful
            if shot_duration >= 0.3:
                cuts.append({
                    "shot": shot_number,
                    "start": round(current_time, 3),
                    "end": round(next_cut_time, 3),
                    "duration": round(shot_duration, 3),
                    "beats": rhythm,
                    "high_energy": is_high_energy,
                })
                shot_number += 1

            current_time = next_cut_time
            beat_idx = next_beat_idx

        # Calculate consistency metrics
        durations = [c["duration"] for c in cuts]
        avg_duration = sum(durations) / len(durations) if durations else 0
        duration_variance = sum((d - avg_duration) ** 2 for d in durations) / len(durations) if durations else 0

        # Check rhythm consistency
        rhythm_consistent = duration_variance < (cut_duration * 0.1) ** 2

        return {
            "success": True,
            "tempo_bpm": round(tempo, 1),
            "beat_duration": round(beat_duration, 3),
            "base_rhythm": base_rhythm,
            "cut_duration": round(cut_duration, 3),
            "total_shots": len(cuts),
            "cuts": cuts,
            "durations_only": durations,
            "rhythm_consistent": rhythm_consistent,
            "avg_shot_duration": round(avg_duration, 3),
            "tip": (
                f"For consistent rhythm, use durations of ~{cut_duration:.2f}s (every {base_rhythm} beats). "
                f"This creates {round(60/cut_duration, 1)} cuts per minute for energetic pacing."
            ),
            "guidance": (
                "IMPORTANT: Use these EXACT durations for a rhythmic trailer. "
                "Do NOT use arbitrary durations. Every cut should land exactly on a beat."
            ),
        }

    async def detect_rhythm_changes(
        self,
        audio_path: str,
    ) -> dict:
        """Detect rhythm changes (double-time, half-time, triplets) in the track.

        Many songs have sections where the rhythm changes:
        - Double-time: Beat feels twice as fast (build-ups, climaxes)
        - Half-time: Beat feels half as fast (breakdowns, emotional moments)
        - Triplets: 3 notes per beat instead of 2 (adds urgency/swing)

        Professional trailers match cut pace to rhythmic feel:
        - Normal section: Cut every 4 beats
        - Double-time: Cut every 2 beats (FASTER cuts!)
        - Half-time: Cut every 8 beats (SLOWER, lingering shots)

        Args:
            audio_path: Path to the audio file

        Returns:
            Dict with rhythm sections and recommended cut patterns
        """
        analysis = await self.analyze(audio_path)

        # Get beats and onsets for analysis
        beat_times = [b.timestamp for b in analysis.beats]
        tempo = analysis.tempo
        beat_duration = 60.0 / tempo

        if len(beat_times) < 8:
            return {
                "success": True,
                "rhythm_changes_detected": False,
                "sections": [
                    {
                        "start": 0,
                        "end": analysis.duration,
                        "rhythm_type": "normal",
                        "beats_per_cut": 4,
                        "description": "Constant rhythm throughout",
                    }
                ],
                "message": "Track too short for rhythm analysis",
            }

        # Analyze onset density in windows to detect rhythm changes
        # We'll use the energy curve and beat density as proxies
        window_size = beat_duration * 8  # 2 bars
        sections = []

        # Analyze each segment from the music analysis
        for segment in analysis.segments:
            # Count beats in this segment
            beats_in_segment = [b for b in beat_times if segment.start_time <= b < segment.end_time]
            segment_duration = segment.end_time - segment.start_time

            if segment_duration < beat_duration * 2:
                continue

            # Calculate actual beat density vs expected
            expected_beats = segment_duration / beat_duration
            actual_beats = len(beats_in_segment)

            # Determine rhythm feel based on energy and segment type
            rhythm_type = "normal"
            beats_per_cut = 4
            description = "Standard rhythm"

            # High energy sections often feel faster
            if segment.avg_energy > 0.7:
                # Check if this is likely a double-time section
                # (climax, drop, intense action)
                if "climax" in segment.name.lower() or "drop" in segment.name.lower():
                    rhythm_type = "double-time"
                    beats_per_cut = 2
                    description = "High energy - use faster cuts!"
                elif "build" in segment.name.lower():
                    rhythm_type = "building"
                    beats_per_cut = 2
                    description = "Building energy - accelerate cuts"
                else:
                    rhythm_type = "intense"
                    beats_per_cut = 2
                    description = "Intense section - match with rapid cuts"

            # Low energy sections feel slower
            elif segment.avg_energy < 0.3:
                if "intro" in segment.name.lower() or "outro" in segment.name.lower():
                    rhythm_type = "half-time"
                    beats_per_cut = 8
                    description = "Slow/atmospheric - use lingering shots"
                elif "break" in segment.name.lower():
                    rhythm_type = "breakdown"
                    beats_per_cut = 8
                    description = "Breakdown - slow, dramatic shots"
                else:
                    rhythm_type = "calm"
                    beats_per_cut = 8
                    description = "Calm section - longer shots"

            # Medium energy
            else:
                if "verse" in segment.name.lower():
                    rhythm_type = "normal"
                    beats_per_cut = 4
                    description = "Verse - standard cut rhythm"
                elif "chorus" in segment.name.lower():
                    rhythm_type = "driving"
                    beats_per_cut = 4
                    description = "Chorus - energetic but steady"

            sections.append({
                "start": round(segment.start_time, 3),
                "end": round(segment.end_time, 3),
                "duration": round(segment_duration, 3),
                "segment_name": segment.name,
                "energy": round(segment.avg_energy, 2),
                "rhythm_type": rhythm_type,
                "beats_per_cut": beats_per_cut,
                "cut_duration": round(beat_duration * beats_per_cut, 3),
                "description": description,
            })

        # Check if we detected any actual changes
        rhythm_types = set(s["rhythm_type"] for s in sections)
        has_changes = len(rhythm_types) > 1

        # Generate summary recommendations
        recommendations = []
        for section in sections:
            if section["rhythm_type"] in ("double-time", "building", "intense"):
                recommendations.append(
                    f"At {section['start']:.1f}s ({section['segment_name']}): FASTER CUTS - every {section['beats_per_cut']} beats (~{section['cut_duration']:.1f}s)"
                )
            elif section["rhythm_type"] in ("half-time", "breakdown", "calm"):
                recommendations.append(
                    f"At {section['start']:.1f}s ({section['segment_name']}): SLOWER SHOTS - every {section['beats_per_cut']} beats (~{section['cut_duration']:.1f}s)"
                )

        return {
            "success": True,
            "tempo_bpm": round(tempo, 1),
            "beat_duration": round(beat_duration, 3),
            "rhythm_changes_detected": has_changes,
            "sections": sections,
            "recommendations": recommendations if recommendations else ["Consistent rhythm throughout - use steady cut pace"],
            "message": (
                f"Found {len(sections)} rhythm sections. "
                f"{'Rhythm varies - match cut pace to section feel!' if has_changes else 'Steady rhythm throughout.'}"
            ),
            "guidance": """
HOW TO USE THIS:
- Double-time/intense sections: Cut every 2 beats (rapid montage)
- Normal sections: Cut every 4 beats (standard trailer pacing)
- Half-time/calm sections: Cut every 8 beats (lingering, emotional)

The rhythm CHANGE itself is often a KEY MOMENT:
- When beat doubles → start rapid-fire cuts
- When beat halves → hold on dramatic shot
""",
        }

    async def detect_onsets(
        self,
        audio_path: str,
        sensitivity: str = "medium",
    ) -> dict:
        """Detect ALL rhythmic events (onsets), not just the beat grid.

        This detects every percussive hit including:
        - Kick and snare (on the beat grid)
        - Hi-hats, cymbals (off-beat eighth notes, sixteenths)
        - Fills and rolls (rapid bursts of percussion)
        - Stabs and accents (any rhythmic event)

        Professional trailers cut on ONSETS, not just beats. When there's a
        drum fill with 8 rapid hits, the cuts should match - not stay on the
        rigid beat grid.

        Args:
            audio_path: Path to the audio file
            sensitivity: Detection sensitivity - "low" (beats only), "medium"
                        (beats + major percussion), "high" (all transients)

        Returns:
            Dict with onsets, their strengths, and density analysis
        """
        analysis = await self.analyze(audio_path)
        path = Path(audio_path)

        beat_times = [b.timestamp for b in analysis.beats]
        tempo = analysis.tempo
        beat_duration = 60.0 / tempo

        onsets = []
        onset_density = []

        # Try to use Essentia for proper onset detection
        essentia_analyzer = EssentiaMusicAnalyzer()
        if essentia_analyzer.is_available():
            try:
                es = essentia_analyzer._essentia
                loader = es.MonoLoader(filename=str(path), sampleRate=44100)
                audio = loader()

                # Onset detection with configurable sensitivity
                sensitivity_params = {
                    "low": {"silenceThreshold": -40, "frameSize": 2048, "hopSize": 512},
                    "medium": {"silenceThreshold": -50, "frameSize": 1024, "hopSize": 256},
                    "high": {"silenceThreshold": -60, "frameSize": 512, "hopSize": 128},
                }
                params = sensitivity_params.get(sensitivity, sensitivity_params["medium"])

                # Use OnsetDetection for transient detection
                od = es.OnsetDetection(method="complex")
                w = es.Windowing(type="hann")
                fft = es.FFT()
                c2p = es.CartesianToPolar()

                pool = []
                frame_size = params["frameSize"]
                hop_size = params["hopSize"]

                for i, frame in enumerate(es.FrameGenerator(audio, frameSize=frame_size, hopSize=hop_size)):
                    mag, phase = c2p(fft(w(frame)))
                    onset_value = od(mag, phase)
                    timestamp = i * hop_size / 44100.0
                    pool.append((timestamp, onset_value))

                # Peak picking to get onset times
                onsets_algo = es.Onsets()
                onset_times = onsets_algo(np.array([[p[1] for p in pool]]).T, [1.0])
                onset_times = onset_times.tolist() if hasattr(onset_times, 'tolist') else list(onset_times)

                # Calculate onset strength by checking energy at each onset
                for t in onset_times:
                    if t < analysis.duration:
                        # Get energy around this onset
                        energy = self._get_energy_at(analysis.energy_curve, t) if analysis.energy_curve else 0.5

                        # Check if this onset aligns with a beat (stronger if so)
                        on_beat = any(abs(t - bt) < 0.05 for bt in beat_times)
                        on_downbeat = any(abs(t - db) < 0.05 for db in analysis.downbeats)

                        # Calculate strength
                        if on_downbeat:
                            strength = 1.0
                        elif on_beat:
                            strength = 0.8 + (energy * 0.2)
                        else:
                            strength = 0.4 + (energy * 0.4)

                        onsets.append({
                            "time": round(t, 3),
                            "strength": round(strength, 2),
                            "on_beat": on_beat,
                            "on_downbeat": on_downbeat,
                        })

                # Calculate onset density in windows (to detect fills)
                window_size = beat_duration * 2  # Half-bar windows
                for window_start in np.arange(0, analysis.duration, window_size / 2):
                    window_end = window_start + window_size
                    window_onsets = [o for o in onsets if window_start <= o["time"] < window_end]
                    density = len(window_onsets) / window_size  # Onsets per second
                    expected_density = 2 / beat_duration  # Expected: 2 onsets per beat (kick + snare)

                    density_ratio = density / expected_density if expected_density > 0 else 1.0

                    onset_density.append({
                        "start": round(window_start, 3),
                        "end": round(window_end, 3),
                        "onset_count": len(window_onsets),
                        "density": round(density, 2),
                        "density_ratio": round(density_ratio, 2),
                        "is_fill": density_ratio > 2.0,  # More than 2x expected = likely a fill
                        "is_sparse": density_ratio < 0.5,  # Less than half expected = sparse
                    })

            except Exception as e:
                logger.warning("onset_detection.essentia_failed", error=str(e))
                # Fall back to beat-based estimation
                onsets = []
                for b in analysis.beats:
                    onsets.append({
                        "time": round(b.timestamp, 3),
                        "strength": round(b.strength, 2),
                        "on_beat": True,
                        "on_downbeat": b.is_downbeat,
                    })
        else:
            # Fallback: use beats as onsets
            for b in analysis.beats:
                onsets.append({
                    "time": round(b.timestamp, 3),
                    "strength": round(b.strength, 2),
                    "on_beat": True,
                    "on_downbeat": b.is_downbeat,
                })

        # Identify fills (high-density sections)
        fills = [d for d in onset_density if d.get("is_fill")]

        return {
            "success": True,
            "tempo_bpm": round(tempo, 1),
            "beat_duration": round(beat_duration, 3),
            "total_onsets": len(onsets),
            "total_beats": len(beat_times),
            "onset_to_beat_ratio": round(len(onsets) / max(len(beat_times), 1), 2),
            "onsets": onsets,
            "density_analysis": onset_density,
            "fills_detected": len(fills),
            "fill_times": [(f["start"], f["end"]) for f in fills],
            "message": (
                f"Detected {len(onsets)} onsets ({len(fills)} fill sections). "
                f"Ratio to beats: {len(onsets) / max(len(beat_times), 1):.1f}x"
            ),
            "guidance": """
ONSET-BASED CUTTING:
- Use strong onsets (strength > 0.7) for key cuts
- During fills, cut on EVERY strong onset for rapid-fire effect
- In sparse sections, stick to downbeats only
- Off-beat onsets create energy/surprise - use for quick flashes
""",
        }

    async def detect_accents(
        self,
        audio_path: str,
        top_n: int = 20,
    ) -> dict:
        """Detect the strongest rhythmic accents - moments that DEMAND a cut.

        These are the "big hits" in the music - the moments where cutting
        creates maximum impact. Professional trailers always cut on these.

        Args:
            audio_path: Path to the audio file
            top_n: Number of top accents to return

        Returns:
            Dict with accent times ranked by strength
        """
        analysis = await self.analyze(audio_path)
        path = Path(audio_path)

        accents = []

        # Try Essentia for spectral flux (detects transient strength)
        essentia_analyzer = EssentiaMusicAnalyzer()
        if essentia_analyzer.is_available():
            try:
                es = essentia_analyzer._essentia
                loader = es.MonoLoader(filename=str(path), sampleRate=44100)
                audio = loader()

                # Compute spectral flux
                w = es.Windowing(type="hann")
                spectrum = es.Spectrum()
                flux = es.Flux()

                frame_size = 1024
                hop_size = 256
                flux_values = []

                prev_spectrum = None
                for i, frame in enumerate(es.FrameGenerator(audio, frameSize=frame_size, hopSize=hop_size)):
                    spec = spectrum(w(frame))
                    if prev_spectrum is not None:
                        flux_val = flux(spec, prev_spectrum)
                        timestamp = i * hop_size / 44100.0
                        flux_values.append((timestamp, flux_val))
                    prev_spectrum = spec

                # Normalize flux
                if flux_values:
                    max_flux = max(f[1] for f in flux_values)
                    if max_flux > 0:
                        flux_values = [(t, f / max_flux) for t, f in flux_values]

                # Find peaks in spectral flux (these are the accents)
                flux_array = np.array([f[1] for f in flux_values])
                time_array = np.array([f[0] for f in flux_values])

                # Simple peak detection
                threshold = np.percentile(flux_array, 85)  # Top 15% are potential accents
                peaks = []

                for i in range(1, len(flux_array) - 1):
                    if flux_array[i] > threshold:
                        if flux_array[i] > flux_array[i - 1] and flux_array[i] > flux_array[i + 1]:
                            peaks.append((time_array[i], flux_array[i]))

                # Sort by strength and take top N
                peaks.sort(key=lambda x: x[1], reverse=True)
                top_peaks = peaks[:top_n * 2]  # Get extra, will filter

                # Merge nearby peaks (within 100ms)
                merged = []
                for t, s in top_peaks:
                    if not merged or abs(t - merged[-1][0]) > 0.1:
                        merged.append((t, s))

                # Take final top N
                merged = merged[:top_n]

                # Classify each accent
                beat_times = [b.timestamp for b in analysis.beats]
                downbeats = analysis.downbeats

                for t, strength in merged:
                    on_downbeat = any(abs(t - db) < 0.05 for db in downbeats)
                    on_beat = any(abs(t - bt) < 0.05 for bt in beat_times)

                    accent_type = "downbeat_accent" if on_downbeat else (
                        "beat_accent" if on_beat else "syncopated_accent"
                    )

                    accents.append({
                        "time": round(t, 3),
                        "strength": round(strength, 2),
                        "type": accent_type,
                        "priority": "high" if strength > 0.8 else ("medium" if strength > 0.6 else "low"),
                    })

                # Sort by time
                accents.sort(key=lambda x: x["time"])

            except Exception as e:
                logger.warning("accent_detection.essentia_failed", error=str(e))

        # Fallback: use downbeats and high-energy beats
        if not accents:
            for b in analysis.beats:
                if b.is_downbeat or b.strength > 0.7:
                    accents.append({
                        "time": round(b.timestamp, 3),
                        "strength": round(b.strength, 2),
                        "type": "downbeat_accent" if b.is_downbeat else "beat_accent",
                        "priority": "high" if b.is_downbeat else "medium",
                    })
            accents = accents[:top_n]

        return {
            "success": True,
            "accent_count": len(accents),
            "accents": accents,
            "high_priority": [a for a in accents if a["priority"] == "high"],
            "message": f"Found {len(accents)} strong accents. High priority: {len([a for a in accents if a['priority'] == 'high'])}",
            "guidance": """
ACCENT-BASED CUTTING:
- HIGH priority accents: ALWAYS cut here - these are the big moments
- MEDIUM priority: Cut here for emphasis or faster sections
- Syncopated accents: Use for surprise cuts or flash frames
- Space your major cuts between accents - don't cut between them!
""",
        }

    async def get_dynamic_cut_points(
        self,
        audio_path: str,
        target_duration: float,
        min_shot_duration: float = 0.3,
        max_shot_duration: float = 8.0,
        style: str = "adaptive",
    ) -> dict:
        """Generate cut points that adapt to the music's rhythmic density.

        Unlike rigid "every N beats" cutting, this analyzes the music's
        rhythmic activity and generates cuts that:
        - Speed up during fills and high-density sections
        - Slow down during sparse/atmospheric sections
        - Always land on strong rhythmic events (not arbitrary positions)
        - Follow the music's natural phrasing

        Args:
            audio_path: Path to the audio file
            target_duration: Target duration in seconds
            min_shot_duration: Minimum shot length (for rapid cuts)
            max_shot_duration: Maximum shot length (for slow sections)
            style: "adaptive" (varies with music), "aggressive" (more cuts),
                   "cinematic" (fewer, longer cuts)

        Returns:
            Dict with dynamic cut points and shot durations
        """
        analysis = await self.analyze(audio_path)

        # Get onset data for density analysis
        onset_data = await self.detect_onsets(audio_path, sensitivity="medium")
        onsets = onset_data.get("onsets", [])
        density_analysis = onset_data.get("density_analysis", [])

        # Get accent data for strong cut points
        accent_data = await self.detect_accents(audio_path, top_n=50)
        accents = accent_data.get("accents", [])

        beat_times = [b.timestamp for b in analysis.beats]
        downbeats = analysis.downbeats
        tempo = analysis.tempo
        beat_duration = 60.0 / tempo

        # Style presets
        style_params = {
            "adaptive": {"base_beats": 4, "fill_beats": 1, "sparse_beats": 8},
            "aggressive": {"base_beats": 2, "fill_beats": 1, "sparse_beats": 4},
            "cinematic": {"base_beats": 8, "fill_beats": 2, "sparse_beats": 16},
        }
        params = style_params.get(style, style_params["adaptive"])

        # Build a map of rhythmic density at each point
        def get_density_at(t: float) -> float:
            for d in density_analysis:
                if d["start"] <= t < d["end"]:
                    return d.get("density_ratio", 1.0)
            return 1.0

        def is_fill_at(t: float) -> bool:
            for d in density_analysis:
                if d["start"] <= t < d["end"]:
                    return d.get("is_fill", False)
            return False

        def is_sparse_at(t: float) -> bool:
            for d in density_analysis:
                if d["start"] <= t < d["end"]:
                    return d.get("is_sparse", False)
            return False

        # Build cut point candidates (all strong rhythmic events)
        candidates = set()

        # Add all downbeats (always good cut points)
        for db in downbeats:
            if db < target_duration:
                candidates.add(round(db, 3))

        # Add beats
        for bt in beat_times:
            if bt < target_duration:
                candidates.add(round(bt, 3))

        # Add strong onsets (for fill sections)
        for o in onsets:
            if o["time"] < target_duration and o["strength"] > 0.6:
                candidates.add(round(o["time"], 3))

        # Add accents
        for a in accents:
            if a["time"] < target_duration:
                candidates.add(round(a["time"], 3))

        candidates = sorted(candidates)

        # Now select cuts based on density
        cuts = []
        current_time = 0.0
        shot_number = 1

        while current_time < target_duration:
            # Determine cut spacing based on rhythmic density
            density = get_density_at(current_time)
            is_fill = is_fill_at(current_time)
            is_sparse = is_sparse_at(current_time)

            if is_fill:
                target_beats = params["fill_beats"]
                section_type = "fill"
            elif is_sparse:
                target_beats = params["sparse_beats"]
                section_type = "sparse"
            else:
                target_beats = params["base_beats"]
                section_type = "normal"

            target_cut_duration = beat_duration * target_beats

            # Find the best cut point near our target
            target_time = current_time + target_cut_duration
            if target_time > target_duration:
                target_time = target_duration

            # Find nearest candidate to target
            best_candidate = None
            best_distance = float("inf")

            for c in candidates:
                if c > current_time + min_shot_duration:  # Must be after min duration
                    distance = abs(c - target_time)
                    if distance < best_distance:
                        # Check if this candidate is a strong point
                        is_accent = any(abs(a["time"] - c) < 0.02 for a in accents)
                        is_downbeat = c in [round(d, 3) for d in downbeats]

                        # Prefer accents and downbeats
                        effective_distance = distance
                        if is_accent:
                            effective_distance *= 0.5  # Prefer accents
                        if is_downbeat:
                            effective_distance *= 0.7  # Prefer downbeats

                        if effective_distance < best_distance:
                            best_distance = effective_distance
                            best_candidate = c

            if best_candidate is None or best_candidate <= current_time:
                # No good candidate, use target time
                next_cut = min(target_time, target_duration)
            else:
                next_cut = best_candidate

            # Enforce min/max shot duration
            shot_duration = next_cut - current_time
            if shot_duration < min_shot_duration:
                next_cut = current_time + min_shot_duration
            elif shot_duration > max_shot_duration:
                # Find an earlier cut point
                for c in reversed([x for x in candidates if current_time < x < next_cut]):
                    if current_time + min_shot_duration <= c <= current_time + max_shot_duration:
                        next_cut = c
                        break
                else:
                    next_cut = current_time + max_shot_duration

            shot_duration = next_cut - current_time

            # Check what's at the cut point
            cut_on_accent = any(abs(a["time"] - next_cut) < 0.03 for a in accents)
            cut_on_downbeat = any(abs(d - next_cut) < 0.03 for d in downbeats)
            cut_on_beat = any(abs(b - next_cut) < 0.03 for b in beat_times)

            cuts.append({
                "shot": shot_number,
                "start": round(current_time, 3),
                "end": round(next_cut, 3),
                "duration": round(shot_duration, 3),
                "section_type": section_type,
                "cut_on_accent": cut_on_accent,
                "cut_on_downbeat": cut_on_downbeat,
                "cut_on_beat": cut_on_beat,
            })

            shot_number += 1
            current_time = next_cut

            if current_time >= target_duration - 0.1:
                break

        # Analyze the result
        fill_cuts = [c for c in cuts if c["section_type"] == "fill"]
        sparse_cuts = [c for c in cuts if c["section_type"] == "sparse"]
        accent_cuts = [c for c in cuts if c["cut_on_accent"]]

        durations = [c["duration"] for c in cuts]
        avg_duration = sum(durations) / len(durations) if durations else 0

        return {
            "success": True,
            "style": style,
            "tempo_bpm": round(tempo, 1),
            "total_shots": len(cuts),
            "cuts": cuts,
            "durations_only": durations,
            "avg_shot_duration": round(avg_duration, 3),
            "fill_section_cuts": len(fill_cuts),
            "sparse_section_cuts": len(sparse_cuts),
            "cuts_on_accents": len(accent_cuts),
            "accent_hit_rate": round(len(accent_cuts) / max(len(cuts), 1) * 100, 1),
            "message": (
                f"Generated {len(cuts)} dynamic cuts. "
                f"{len(accent_cuts)} land on accents ({len(accent_cuts) / max(len(cuts), 1) * 100:.0f}%). "
                f"Avg duration: {avg_duration:.2f}s"
            ),
            "guidance": """
DYNAMIC CUT USAGE:
- fill sections have rapid cuts - use quick flashes/action
- sparse sections have long cuts - use establishing/emotional shots
- cuts on accents are KEY MOMENTS - use your best/most impactful footage
- Don't override these durations! They're musically timed.

Copy these EXACT durations to your shot list for perfect sync.
""",
        }

    async def get_narrative_cut_points(
        self,
        audio_path: str,
        target_duration: float,
        min_shot_duration: float = 0.3,
        max_shot_duration: float = 8.0,
    ) -> dict:
        """Generate cut points using narrative trailer structure.

        Based on analysis of professional trailers, this implements the
        counterintuitive insight that BUILD sections have the MOST cuts
        (to create tension), while CLIMAX sections SLOW DOWN (to let
        impactful moments land).

        Reference pattern (from Stone Hand trailer analysis):
        - INTRO (0-25%):  ~1.3s avg shots - establishing, selective
        - BUILD (25-50%): ~0.7s avg shots - FASTEST, tension building
        - CLIMAX (50-75%): ~1.5s avg shots - deliberate, impactful
        - OUTRO (75-100%): ~5.5s avg shots - slow, titles/cards

        Only ~40% of beats get cuts - editor selects STRONG beats only.

        Args:
            audio_path: Path to the audio file
            target_duration: Target duration in seconds
            min_shot_duration: Minimum shot length
            max_shot_duration: Maximum shot length

        Returns:
            Dict with narrative-structured cut points
        """
        analysis = await self.analyze(audio_path)

        beat_times = [b.timestamp for b in analysis.beats]
        downbeats = analysis.downbeats
        tempo = analysis.tempo

        # Get beat strengths via RMS analysis
        es = self._analyzer._essentia
        loader = es.MonoLoader(filename=audio_path, sampleRate=44100)
        audio = loader()
        sample_rate = 44100

        def get_rms_at_time(t: float, window: float = 0.05) -> float:
            start = max(0, int((t - window / 2) * sample_rate))
            end = min(len(audio), int((t + window / 2) * sample_rate))
            if end <= start:
                return 0.0
            return float(np.sqrt(np.mean(audio[start:end] ** 2)))

        # Score each beat by its RMS (loudness)
        beat_scores = []
        for bt in beat_times:
            if bt < target_duration:
                rms = get_rms_at_time(bt)
                beat_scores.append({"time": bt, "rms": rms})

        if not beat_scores:
            return {
                "success": False,
                "error": "No beats detected in audio",
            }

        # Find strong beats (top 40% by RMS - matches reference trailer)
        rms_values = [bs["rms"] for bs in beat_scores]
        threshold = np.percentile(rms_values, 60)  # Top 40%
        strong_beats = [bs for bs in beat_scores if bs["rms"] >= threshold]

        # Also include all downbeats as strong candidates
        strong_times = set(sb["time"] for sb in strong_beats)
        for db in downbeats:
            if db < target_duration:
                strong_times.add(db)

        strong_times = sorted(strong_times)

        # Define narrative sections with target shot lengths
        # Based on reference: BUILD is fastest, CLIMAX slows down
        sections = [
            {
                "name": "INTRO",
                "start": 0.0,
                "end": target_duration * 0.25,
                "avg_shot": 1.3,  # Establishing shots
                "min_shot": 0.8,
                "max_shot": 3.0,
            },
            {
                "name": "BUILD",
                "start": target_duration * 0.25,
                "end": target_duration * 0.50,
                "avg_shot": 0.7,  # FASTEST - tension building
                "min_shot": 0.3,
                "max_shot": 1.5,
            },
            {
                "name": "CLIMAX",
                "start": target_duration * 0.50,
                "end": target_duration * 0.75,
                "avg_shot": 1.5,  # Slower - let moments land
                "min_shot": 0.5,
                "max_shot": 3.0,
            },
            {
                "name": "OUTRO",
                "start": target_duration * 0.75,
                "end": target_duration,
                "avg_shot": 5.5,  # Very slow - titles
                "min_shot": 2.0,
                "max_shot": max_shot_duration,
            },
        ]

        def get_section(t: float) -> dict:
            for s in sections:
                if s["start"] <= t < s["end"]:
                    return s
            return sections[-1]

        # Generate cuts section by section
        cuts = []
        current_time = 0.0
        shot_number = 1

        while current_time < target_duration - 0.1:
            section = get_section(current_time)
            target_shot_duration = section["avg_shot"]
            section_min = max(min_shot_duration, section["min_shot"])
            section_max = min(max_shot_duration, section["max_shot"])

            # Find the best strong beat near our target cut point
            target_cut = current_time + target_shot_duration

            # Get candidates within acceptable range
            candidates = [
                st
                for st in strong_times
                if current_time + section_min <= st <= current_time + section_max
            ]

            if candidates:
                # Pick the one closest to our target duration
                best_cut = min(candidates, key=lambda c: abs(c - target_cut))
            else:
                # No strong beat available, use nearest beat
                all_beats_in_range = [
                    bt
                    for bt in beat_times
                    if current_time + section_min <= bt <= current_time + section_max
                ]
                if all_beats_in_range:
                    best_cut = min(all_beats_in_range, key=lambda b: abs(b - target_cut))
                else:
                    # No beat available, use target directly
                    best_cut = min(target_cut, target_duration)

            # Enforce absolute bounds
            best_cut = max(current_time + min_shot_duration, best_cut)
            best_cut = min(current_time + max_shot_duration, best_cut)
            best_cut = min(best_cut, target_duration)

            shot_duration = best_cut - current_time

            # Check what we're cutting on
            is_strong = best_cut in strong_times
            is_downbeat = any(abs(db - best_cut) < 0.03 for db in downbeats)
            is_beat = any(abs(bt - best_cut) < 0.03 for bt in beat_times)

            cuts.append(
                {
                    "shot": shot_number,
                    "start": round(current_time, 3),
                    "end": round(best_cut, 3),
                    "duration": round(shot_duration, 3),
                    "section": section["name"],
                    "on_strong_beat": is_strong,
                    "on_downbeat": is_downbeat,
                    "on_beat": is_beat,
                }
            )

            shot_number += 1
            current_time = best_cut

        # Analyze results by section
        section_stats = {}
        for s in sections:
            section_cuts = [c for c in cuts if c["section"] == s["name"]]
            if section_cuts:
                durations = [c["duration"] for c in section_cuts]
                section_stats[s["name"]] = {
                    "count": len(section_cuts),
                    "avg_duration": round(sum(durations) / len(durations), 3),
                    "min_duration": round(min(durations), 3),
                    "max_duration": round(max(durations), 3),
                }

        strong_beat_cuts = len([c for c in cuts if c["on_strong_beat"]])
        downbeat_cuts = len([c for c in cuts if c["on_downbeat"]])

        all_durations = [c["duration"] for c in cuts]

        return {
            "success": True,
            "method": "narrative",
            "tempo_bpm": round(tempo, 1),
            "total_shots": len(cuts),
            "cuts": cuts,
            "durations_only": all_durations,
            "section_stats": section_stats,
            "strong_beat_ratio": round(strong_beat_cuts / max(len(cuts), 1), 2),
            "downbeat_ratio": round(downbeat_cuts / max(len(cuts), 1), 2),
            "avg_shot_duration": (
                round(sum(all_durations) / len(all_durations), 3) if all_durations else 0
            ),
            "message": (
                f"Generated {len(cuts)} narrative cuts. "
                f"INTRO: {section_stats.get('INTRO', {}).get('count', 0)} shots, "
                f"BUILD: {section_stats.get('BUILD', {}).get('count', 0)} shots (fastest), "
                f"CLIMAX: {section_stats.get('CLIMAX', {}).get('count', 0)} shots, "
                f"OUTRO: {section_stats.get('OUTRO', {}).get('count', 0)} shots"
            ),
            "guidance": """
NARRATIVE CUTTING GUIDE (based on professional trailer analysis):

INTRO: Establish your world. Longer, atmospheric shots (1-3s).
       Use your most visually striking establishing footage.

BUILD: CREATE TENSION through rapid cutting (~0.7s shots).
       This is your FASTEST section - quick flashes, action beats.
       The audience should feel momentum building.

CLIMAX: SLOW DOWN to let big moments land (~1.5s shots).
        Counterintuitive but critical - the payoff needs to breathe.
        Use your hero shots and money moments here.

OUTRO: Very slow for title cards and release info (3-8s).
       Let the audience absorb the title and date.

KEY INSIGHT: Build tension with speed, deliver impact with space.
""",
        }


class MockMusicAnalysisService:
    """Mock service for testing without actual audio analysis."""

    def __init__(self):
        self._backend = "mock"

    async def connect(self) -> None:
        logger.info("mock_music_analysis_service.connected")

    async def close(self) -> None:
        logger.info("mock_music_analysis_service.closed")

    @property
    def backend(self) -> str:
        return "mock"

    async def analyze(self, audio_path: str) -> MusicAnalysis:
        """Return a mock analysis."""
        # Generate mock 30-second analysis
        duration = 30.0
        tempo = 120.0

        # Generate beats at 120 BPM
        beat_interval = 60.0 / tempo
        beats = []
        for i in range(int(duration / beat_interval)):
            t = i * beat_interval
            is_downbeat = i % 4 == 0
            beats.append(Beat(timestamp=t, strength=1.0 if is_downbeat else 0.6, is_downbeat=is_downbeat))

        downbeats = [b.timestamp for b in beats if b.is_downbeat]

        # Mock segments
        segments = [
            MusicSegment("intro", 0.0, 7.5, 0.3),
            MusicSegment("build", 7.5, 15.0, 0.5),
            MusicSegment("climax", 15.0, 22.5, 0.9),
            MusicSegment("outro", 22.5, 30.0, 0.4),
        ]

        # Mock energy curve
        energy_curve = [
            (t, 0.3 + 0.6 * (t / duration))  # Linear increase
            for t in np.linspace(0, duration, 100)
        ]

        return MusicAnalysis(
            duration=duration,
            tempo=tempo,
            beats=beats,
            downbeats=downbeats,
            segments=segments,
            energy_curve=energy_curve,
            cut_points=downbeats + [0.0, 7.5, 15.0, 22.5],
        )

    async def analyze_track(self, track: MusicTrack) -> MusicTrack:
        analysis = await self.analyze(track.file_path)
        track.analysis = analysis
        track.duration = analysis.duration
        return track
