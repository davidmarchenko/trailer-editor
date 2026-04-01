"""Music generation services (ElevenLabs, FAL, ACE-Step backends)."""

import base64
import hashlib
import os
from pathlib import Path
from typing import Optional

import httpx
import structlog

from video_editor.models.music import (
    CompositionSection,
    MusicGenerationRequest,
    MusicMood,
    MusicGenre,
    MusicTrack,
)

logger = structlog.get_logger(__name__)


class MusicGenerationError(Exception):
    """Error during music generation."""

    pass


class MusicGenerationService:
    """Service for generating music using ElevenLabs API."""

    BASE_URL = "https://api.elevenlabs.io/v1/music"

    def __init__(
        self,
        api_key: str,
        output_dir: str = "./output/music",
        timeout: float = 120.0,  # Music generation can take a while
    ):
        self.api_key = api_key
        self.output_dir = Path(output_dir)
        # Don't create dir here - let _setup_project_dir handle it
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None

    async def connect(self) -> None:
        """Initialize the HTTP client."""
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(self.timeout),
            headers={
                "xi-api-key": self.api_key,
                "Content-Type": "application/json",
            },
        )
        logger.info("music_generation_service.connected")

    async def health_check(self) -> dict:
        """Check service availability."""
        return {"available": self._client is not None, "backend": "elevenlabs"}

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None
        logger.info("music_generation_service.closed")

    async def generate(
        self,
        request: MusicGenerationRequest,
    ) -> MusicTrack:
        """Generate music from a request.

        Args:
            request: The generation request with prompt or composition plan.

        Returns:
            MusicTrack with file_path pointing to the downloaded audio.

        Raises:
            MusicGenerationError: If generation fails.
        """
        if not self._client:
            raise MusicGenerationError("Service not connected. Call connect() first.")

        payload = request.to_elevenlabs_request()

        logger.info(
            "music_generation.starting",
            duration_ms=request.duration_ms,
            mood=request.mood.value if request.mood else None,
            genre=request.genre.value if request.genre else None,
            has_sections=request.sections is not None,
        )

        try:
            response = await self._client.post(
                self.BASE_URL,
                json=payload,
                params={"output_format": request.output_format},
            )

            if response.status_code == 422:
                error_detail = response.json() if response.content else {}
                raise MusicGenerationError(
                    f"Validation error: {error_detail}"
                )

            response.raise_for_status()

            # Generate unique track ID from request
            track_id = self._generate_track_id(request)

            # Determine file extension from format
            ext = "mp3"  # Default
            if "pcm" in request.output_format:
                ext = "pcm"
            elif "opus" in request.output_format:
                ext = "opus"
            elif "wav" in request.output_format:
                ext = "wav"

            # Save audio to file (ensure dir exists)
            self.output_dir.mkdir(parents=True, exist_ok=True)
            file_path = self.output_dir / f"{track_id}.{ext}"
            file_path.write_bytes(response.content)

            logger.info(
                "music_generation.complete",
                track_id=track_id,
                file_path=str(file_path),
                size_bytes=len(response.content),
            )

            return MusicTrack(
                track_id=track_id,
                file_path=str(file_path),
                duration=request.duration_ms / 1000.0,
                prompt=request.prompt,
                mood=request.mood,
                genre=request.genre,
            )

        except httpx.HTTPStatusError as e:
            logger.error(
                "music_generation.failed",
                status_code=e.response.status_code,
                detail=e.response.text[:500] if e.response.content else None,
            )
            raise MusicGenerationError(
                f"HTTP {e.response.status_code}: {e.response.text[:200]}"
            ) from e
        except httpx.RequestError as e:
            logger.error("music_generation.request_error", error=str(e))
            raise MusicGenerationError(f"Request failed: {e}") from e

    async def generate_trailer_music(
        self,
        mood: MusicMood = MusicMood.EPIC,
        genre: MusicGenre = MusicGenre.CINEMATIC,
        duration_seconds: int = 30,
        structure: str = "build_to_climax",
    ) -> MusicTrack:
        """Convenience method for generating trailer-appropriate music.

        Args:
            mood: The emotional tone of the music.
            genre: The musical genre.
            duration_seconds: Total duration in seconds.
            structure: Preset structure - "build_to_climax", "constant_energy", or "bookend".

        Returns:
            Generated MusicTrack.
        """
        duration_ms = duration_seconds * 1000

        # Build descriptive prompt based on structure
        structure_descriptions = {
            "build_to_climax": "starting soft and atmospheric, building tension gradually, reaching an epic powerful climax, then resolving",
            "constant_energy": "high energy throughout, powerful and intense",
            "bookend": "quiet atmospheric opening, building to powerful middle section, then fading to peaceful ending",
        }

        structure_desc = structure_descriptions.get(structure, structure_descriptions["build_to_climax"])

        # Create a detailed prompt for better results
        prompt = f"{genre.value} {mood.value} trailer music, {structure_desc}, instrumental, cinematic, professional production"

        logger.info(
            "music_generation.using_prompt_mode",
            prompt=prompt[:100],
            duration_ms=duration_ms,
        )

        return await self.generate(
            MusicGenerationRequest(
                prompt=prompt,
                duration_ms=duration_ms,
                mood=mood,
                genre=genre,
            )
        )

    def _generate_track_id(self, request: MusicGenerationRequest) -> str:
        """Generate a unique track ID from the request."""
        # Create a hash from request parameters
        content = f"{request.prompt or ''}{request.duration_ms}{request.mood}{request.genre}"
        if request.sections:
            content += str([(s.name, s.duration_ms) for s in request.sections])

        hash_suffix = hashlib.sha256(content.encode()).hexdigest()[:8]
        mood_str = request.mood.value if request.mood else "mixed"
        genre_str = request.genre.value if request.genre else "cinematic"

        return f"track_{genre_str}_{mood_str}_{hash_suffix}"


class FalMusicGenerationService:
    """Service for generating music using ElevenLabs via Fal.ai."""

    BASE_URL = "https://fal.run/fal-ai/elevenlabs/music"

    def __init__(
        self,
        api_key: str,
        output_dir: str = "./output/music",
        timeout: float = 180.0,  # Fal may take longer due to cold starts
    ):
        self.api_key = api_key
        self.output_dir = Path(output_dir)
        # Don't create dir here - let _setup_project_dir handle it
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None

    async def connect(self) -> None:
        """Initialize the HTTP client."""
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(self.timeout),
            headers={
                "Authorization": f"Key {self.api_key}",
                "Content-Type": "application/json",
            },
        )
        logger.info("fal_music_generation_service.connected")

    async def health_check(self) -> dict:
        """Check service availability."""
        return {"available": self._client is not None, "backend": "fal"}

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None
        logger.info("fal_music_generation_service.closed")

    async def generate(
        self,
        request: MusicGenerationRequest,
    ) -> MusicTrack:
        """Generate music from a request via Fal.ai.

        Args:
            request: The generation request with prompt or composition plan.

        Returns:
            MusicTrack with file_path pointing to the downloaded audio.

        Raises:
            MusicGenerationError: If generation fails.
        """
        if not self._client:
            raise MusicGenerationError("Service not connected. Call connect() first.")

        # Build Fal-compatible payload
        payload = {
            "prompt": request.prompt or self._build_prompt(request),
            "music_length_ms": request.duration_ms,
            "force_instrumental": request.force_instrumental,
            "output_format": request.output_format,
        }

        logger.info(
            "fal_music_generation.starting",
            duration_ms=request.duration_ms,
            mood=request.mood.value if request.mood else None,
            genre=request.genre.value if request.genre else None,
            prompt=payload["prompt"][:100],
        )

        try:
            response = await self._client.post(
                self.BASE_URL,
                json=payload,
            )

            if response.status_code == 422:
                error_detail = response.json() if response.content else {}
                raise MusicGenerationError(f"Validation error: {error_detail}")

            response.raise_for_status()

            # Fal returns JSON with audio URL
            result = response.json()
            audio_url = result.get("audio", {}).get("url")

            if not audio_url:
                raise MusicGenerationError(f"No audio URL in response: {result}")

            # Download the audio file
            logger.info("fal_music_generation.downloading", url=audio_url[:80])
            audio_response = await self._client.get(audio_url)
            audio_response.raise_for_status()

            # Generate unique track ID from request
            track_id = self._generate_track_id(request)

            # Determine file extension from format
            ext = "mp3"  # Default
            if "pcm" in request.output_format:
                ext = "pcm"
            elif "opus" in request.output_format:
                ext = "opus"
            elif "wav" in request.output_format:
                ext = "wav"

            # Save audio to file (ensure dir exists)
            self.output_dir.mkdir(parents=True, exist_ok=True)
            file_path = self.output_dir / f"{track_id}.{ext}"
            file_path.write_bytes(audio_response.content)

            logger.info(
                "fal_music_generation.complete",
                track_id=track_id,
                file_path=str(file_path),
                size_bytes=len(audio_response.content),
            )

            return MusicTrack(
                track_id=track_id,
                file_path=str(file_path),
                url=audio_url,
                duration=request.duration_ms / 1000.0,
                prompt=request.prompt,
                mood=request.mood,
                genre=request.genre,
            )

        except httpx.HTTPStatusError as e:
            logger.error(
                "fal_music_generation.failed",
                status_code=e.response.status_code,
                detail=e.response.text[:500] if e.response.content else None,
            )
            raise MusicGenerationError(
                f"HTTP {e.response.status_code}: {e.response.text[:200]}"
            ) from e
        except httpx.RequestError as e:
            logger.error("fal_music_generation.request_error", error=str(e))
            raise MusicGenerationError(f"Request failed: {e}") from e

    async def generate_trailer_music(
        self,
        mood: MusicMood = MusicMood.EPIC,
        genre: MusicGenre = MusicGenre.CINEMATIC,
        duration_seconds: int = 30,
        structure: str = "build_to_climax",
    ) -> MusicTrack:
        """Convenience method for generating trailer-appropriate music."""
        duration_ms = duration_seconds * 1000

        structure_descriptions = {
            "build_to_climax": "starting soft and atmospheric, building tension gradually, reaching an epic powerful climax, then resolving",
            "constant_energy": "high energy throughout, powerful and intense",
            "bookend": "quiet atmospheric opening, building to powerful middle section, then fading to peaceful ending",
        }

        structure_desc = structure_descriptions.get(structure, structure_descriptions["build_to_climax"])
        prompt = f"{genre.value} {mood.value} trailer music, {structure_desc}, instrumental, cinematic, professional production"

        logger.info(
            "fal_music_generation.using_prompt_mode",
            prompt=prompt[:100],
            duration_ms=duration_ms,
        )

        return await self.generate(
            MusicGenerationRequest(
                prompt=prompt,
                duration_ms=duration_ms,
                mood=mood,
                genre=genre,
            )
        )

    def _build_prompt(self, request: MusicGenerationRequest) -> str:
        """Build a prompt from mood and genre."""
        parts = []
        if request.genre:
            parts.append(request.genre.value.replace("_", " "))
        if request.mood:
            parts.append(request.mood.value)
        if not parts:
            parts.append("cinematic trailer music")
        return ", ".join(parts)

    def _generate_track_id(self, request: MusicGenerationRequest) -> str:
        """Generate a unique track ID from the request."""
        content = f"{request.prompt or ''}{request.duration_ms}{request.mood}{request.genre}"
        if request.sections:
            content += str([(s.name, s.duration_ms) for s in request.sections])

        hash_suffix = hashlib.sha256(content.encode()).hexdigest()[:8]
        mood_str = request.mood.value if request.mood else "mixed"
        genre_str = request.genre.value if request.genre else "cinematic"

        return f"fal_{genre_str}_{mood_str}_{hash_suffix}"


class AceStepMusicGenerationService:
    """Service for generating music using self-hosted ACE-Step 1.5 on Cloud Run."""

    def __init__(
        self,
        service_url: str,
        api_key: str = "",
        output_dir: str = "./output/music",
        timeout: float = 180.0,  # ACE-Step can take a while for long tracks
    ):
        self.service_url = service_url.rstrip("/")
        self.api_key = api_key
        self.output_dir = Path(output_dir)
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None

    async def connect(self) -> None:
        """Initialize the HTTP client and send a warmup ping."""
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["X-API-Key"] = self.api_key

        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(self.timeout),
            headers=headers,
        )
        logger.info("ace_step_music_generation_service.connected", service_url=self.service_url)

        # Non-blocking warmup ping to wake up cold-start instances
        try:
            await self._client.get(
                f"{self.service_url}/health",
                timeout=httpx.Timeout(30.0),
            )
            logger.info("ace_step_music_generation_service.warmup_ok")
        except Exception as e:
            # Debug-level: warmup failure is expected on cold starts and non-critical
            # (actual generation has its own timeout and fallback handles retries)
            logger.debug("ace_step_music_generation_service.warmup_pending", error=str(e))

    async def health_check(self) -> dict:
        """Check ACE-Step service availability."""
        if not self._client:
            return {"available": False, "backend": "ace_step", "detail": "Not connected"}
        try:
            response = await self._client.get(
                f"{self.service_url}/health",
                timeout=httpx.Timeout(10.0),
            )
            response.raise_for_status()
            data = response.json() if response.content else {}
            return {"available": True, "backend": "ace_step", "detail": data}
        except Exception as e:
            return {"available": False, "backend": "ace_step", "detail": str(e)}

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None
        logger.info("ace_step_music_generation_service.closed")

    async def generate(
        self,
        request: MusicGenerationRequest,
    ) -> MusicTrack:
        """Generate music from a request via ACE-Step.

        Args:
            request: The generation request with prompt or composition plan.

        Returns:
            MusicTrack with file_path pointing to the downloaded audio.

        Raises:
            MusicGenerationError: If generation fails.
        """
        if not self._client:
            raise MusicGenerationError("Service not connected. Call connect() first.")

        # ACE-Step requires minimum 10 seconds
        duration_seconds = request.duration_ms / 1000.0
        if duration_seconds < 10:
            raise MusicGenerationError(
                f"ACE-Step requires minimum 10 seconds, got {duration_seconds:.1f}s. "
                "Increase duration_seconds to at least 10."
            )

        # Build prompt from request
        prompt = request.prompt or self._build_prompt(request)

        # When lyrics are present and not instrumental, add language hint to prompt
        if request.lyrics and not request.force_instrumental:
            lang = request.language or "en"
            lang_names = {"en": "English", "es": "Spanish", "fr": "French", "de": "German",
                          "it": "Italian", "pt": "Portuguese", "ja": "Japanese", "ko": "Korean",
                          "zh": "Chinese"}
            lang_name = lang_names.get(lang, lang)
            if lang_name.lower() not in prompt.lower():
                prompt = f"{lang_name} language, {prompt}"

        # Map output format (ElevenLabs format like "mp3_44100_128" -> "mp3")
        output_format = request.output_format.split("_")[0] if "_" in request.output_format else request.output_format
        if output_format not in ("mp3", "wav", "flac"):
            output_format = "mp3"

        payload = {
            "prompt": prompt,
            "duration_seconds": duration_seconds,
            "instrumental": request.force_instrumental,
            "output_format": output_format,
            "inference_steps": request.inference_steps if request.inference_steps is not None else 8,
            "guidance_scale": 7.0,
            "seed": request.seed if request.seed is not None else -1,
        }

        # Pass lyrics when not instrumental
        if request.lyrics and not request.force_instrumental:
            payload["lyrics"] = request.lyrics

        # Conditionally add ACE-Step specific params
        if request.bpm is not None:
            payload["bpm"] = request.bpm
        if request.key_scale is not None:
            payload["key_scale"] = request.key_scale

        logger.info(
            "ace_step_music_generation.starting",
            duration_seconds=payload["duration_seconds"],
            mood=request.mood.value if request.mood else None,
            genre=request.genre.value if request.genre else None,
            prompt=prompt[:100],
        )

        try:
            response = await self._client.post(
                f"{self.service_url}/generate-music",
                json=payload,
            )

            if response.status_code == 422:
                error_detail = response.json() if response.content else {}
                raise MusicGenerationError(f"Validation error: {error_detail}")

            response.raise_for_status()

            result = response.json()

            # Check for structured error response
            if result.get("error"):
                raise MusicGenerationError(
                    f"{result.get('code', 'UNKNOWN')}: {result.get('message', 'Unknown error')}"
                )

            # Decode base64 audio
            audio_b64 = result.get("audio_data")
            audio_url = result.get("audio_url")

            if not audio_b64 and not audio_url:
                raise MusicGenerationError(f"No audio data in response: {result}")

            if audio_b64:
                audio_bytes = base64.b64decode(audio_b64)
            else:
                # Download from URL
                logger.info("ace_step_music_generation.downloading", url=audio_url[:80])
                audio_response = await self._client.get(audio_url)
                audio_response.raise_for_status()
                audio_bytes = audio_response.content

            # Generate unique track ID
            track_id = self._generate_track_id(request)

            # Save audio to file
            ext = result.get("format", output_format)
            self.output_dir.mkdir(parents=True, exist_ok=True)
            file_path = self.output_dir / f"{track_id}.{ext}"
            file_path.write_bytes(audio_bytes)

            actual_duration = result.get("duration_seconds", request.duration_ms / 1000.0)

            logger.info(
                "ace_step_music_generation.complete",
                track_id=track_id,
                file_path=str(file_path),
                size_bytes=len(audio_bytes),
                seed_used=result.get("seed_used"),
                generation_time_ms=result.get("generation_time_ms"),
            )

            return MusicTrack(
                track_id=track_id,
                file_path=str(file_path),
                duration=actual_duration,
                prompt=prompt,
                mood=request.mood,
                genre=request.genre,
            )

        except MusicGenerationError:
            raise
        except httpx.HTTPStatusError as e:
            logger.error(
                "ace_step_music_generation.failed",
                status_code=e.response.status_code,
                detail=e.response.text[:500] if e.response.content else None,
            )
            raise MusicGenerationError(
                f"HTTP {e.response.status_code}: {e.response.text[:200]}"
            ) from e
        except httpx.RequestError as e:
            logger.error("ace_step_music_generation.request_error", error=str(e))
            raise MusicGenerationError(f"Request failed: {e}") from e
        except Exception as e:
            logger.error("ace_step_music_generation.unexpected_error", error=str(e))
            raise MusicGenerationError(f"Unexpected error: {e}") from e

    async def generate_trailer_music(
        self,
        mood: MusicMood = MusicMood.EPIC,
        genre: MusicGenre = MusicGenre.CINEMATIC,
        duration_seconds: int = 30,
        structure: str = "build_to_climax",
    ) -> MusicTrack:
        """Convenience method for generating trailer-appropriate music."""
        duration_ms = duration_seconds * 1000

        structure_descriptions = {
            "build_to_climax": "starting soft and atmospheric, building tension gradually, reaching an epic powerful climax, then resolving",
            "constant_energy": "high energy throughout, powerful and intense",
            "bookend": "quiet atmospheric opening, building to powerful middle section, then fading to peaceful ending",
        }

        structure_desc = structure_descriptions.get(structure, structure_descriptions["build_to_climax"])
        prompt = f"{genre.value} {mood.value} trailer music, {structure_desc}, instrumental, cinematic, professional production"

        logger.info(
            "ace_step_music_generation.using_prompt_mode",
            prompt=prompt[:100],
            duration_ms=duration_ms,
        )

        return await self.generate(
            MusicGenerationRequest(
                prompt=prompt,
                duration_ms=duration_ms,
                mood=mood,
                genre=genre,
            )
        )

    def _build_prompt(self, request: MusicGenerationRequest) -> str:
        """Build a minimal fallback prompt from mood and genre.

        This is only used when the LLM doesn't provide a prompt directly.
        The LLM should be writing rich, descriptive prompts via the tool
        description guidance — this is just a safety net.
        """
        parts = ["cinematic trailer music"]

        if request.genre:
            parts.append(request.genre.value.replace("_", " "))
        if request.mood:
            parts.append(request.mood.value)

        # If sections are provided, describe the structure
        if request.sections:
            section_descs = []
            for s in request.sections:
                desc = s.name
                if s.style:
                    desc += f" ({s.style})"
                elif s.intensity:
                    desc += f" ({s.intensity} intensity)"
                section_descs.append(desc)
            parts.append(f"structure: {' -> '.join(section_descs)}")

        parts.append("building intensity")
        return ", ".join(parts)

    def _generate_track_id(self, request: MusicGenerationRequest) -> str:
        """Generate a unique track ID from the request."""
        content = f"{request.prompt or ''}{request.duration_ms}{request.mood}{request.genre}"
        if request.sections:
            content += str([(s.name, s.duration_ms) for s in request.sections])

        hash_suffix = hashlib.sha256(content.encode()).hexdigest()[:8]
        mood_str = request.mood.value if request.mood else "mixed"
        genre_str = request.genre.value if request.genre else "cinematic"

        return f"ace_{genre_str}_{mood_str}_{hash_suffix}"


class FallbackMusicGenerationService:
    """Wraps multiple music backends with automatic fallback.

    Tries each backend in priority order (ACE-Step > FAL > ElevenLabs).
    If one fails, logs the error and tries the next.
    """

    def __init__(self, backends: list[tuple[str, object]]):
        # backends is [(name, service), ...] in priority order
        self._backends = backends
        self._active_backend_name = backends[0][0] if backends else "none"
        self.last_fallback_log: list[str] = []

    @property
    def output_dir(self):
        return self._backends[0][1].output_dir if self._backends else Path("./output/music")

    @output_dir.setter
    def output_dir(self, value):
        for _, svc in self._backends:
            svc.output_dir = value

    async def connect(self):
        for name, svc in self._backends:
            try:
                await svc.connect()
            except Exception as e:
                logger.warning("fallback_music.connect_failed", backend=name, error=str(e))

    async def close(self):
        for _, svc in self._backends:
            await svc.close()

    async def health_check(self) -> dict:
        for name, svc in self._backends:
            try:
                result = await svc.health_check()
                if result.get("available"):
                    return result
            except Exception:
                continue
        return {"available": False, "backend": "none", "message": "No backends available"}

    async def generate(self, request: MusicGenerationRequest) -> MusicTrack:
        self.last_fallback_log = []
        last_error = None
        for name, svc in self._backends:
            try:
                logger.info("fallback_music.trying", backend=name)
                track = await svc.generate(request)
                track.backend_used = name
                self._active_backend_name = name
                return track
            except Exception as e:
                logger.warning("fallback_music.backend_failed", backend=name, error=str(e))
                self.last_fallback_log.append(f"{name} failed: {e}")
                last_error = e
        raise MusicGenerationError(
            f"All music backends failed. Last error: {last_error}"
        )

    async def generate_trailer_music(self, **kwargs) -> MusicTrack:
        self.last_fallback_log = []
        last_error = None
        for name, svc in self._backends:
            try:
                logger.info("fallback_music.trying_trailer", backend=name)
                track = await svc.generate_trailer_music(**kwargs)
                track.backend_used = name
                self._active_backend_name = name
                return track
            except Exception as e:
                logger.warning("fallback_music.trailer_backend_failed", backend=name, error=str(e))
                self.last_fallback_log.append(f"{name} failed: {e}")
                last_error = e
        raise MusicGenerationError(
            f"All music backends failed. Last error: {last_error}"
        )


class MockMusicGenerationService:
    """Mock service for testing without API calls."""

    def __init__(self, output_dir: str = "./output/music"):
        self.output_dir = Path(output_dir)
        self.generated_tracks: list[MusicTrack] = []

    async def connect(self) -> None:
        logger.info("mock_music_generation_service.connected")

    async def close(self) -> None:
        logger.info("mock_music_generation_service.closed")

    async def generate(self, request: MusicGenerationRequest) -> MusicTrack:
        """Return a mock track without actually generating."""
        track = MusicTrack(
            track_id=f"mock_track_{len(self.generated_tracks)}",
            file_path=str(self.output_dir / "mock_track.mp3"),
            duration=request.duration_ms / 1000.0,
            prompt=request.prompt,
            mood=request.mood,
            genre=request.genre,
        )
        self.generated_tracks.append(track)
        return track

    async def health_check(self) -> dict:
        """Check service availability."""
        return {"available": True, "backend": "mock"}

    async def generate_trailer_music(
        self,
        mood: MusicMood = MusicMood.EPIC,
        genre: MusicGenre = MusicGenre.CINEMATIC,
        duration_seconds: int = 30,
        structure: str = "build_to_climax",
    ) -> MusicTrack:
        return await self.generate(
            MusicGenerationRequest(
                prompt=f"{genre.value} {mood.value} trailer",
                duration_ms=duration_seconds * 1000,
                mood=mood,
                genre=genre,
            )
        )
