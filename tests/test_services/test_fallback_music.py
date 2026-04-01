"""Tests for FallbackMusicGenerationService."""

import pytest

from video_editor.models.music import MusicGenerationRequest, MusicMood, MusicGenre, MusicTrack
from video_editor.services.music_generation_service import (
    FallbackMusicGenerationService,
    MusicGenerationError,
)


class _FailingBackend:
    """A backend that always raises MusicGenerationError."""

    def __init__(self):
        self.output_dir = "./output/music"

    async def connect(self):
        pass

    async def close(self):
        pass

    async def health_check(self) -> dict:
        raise MusicGenerationError("Backend unavailable")

    async def generate(self, request: MusicGenerationRequest) -> MusicTrack:
        raise MusicGenerationError("Generation failed")

    async def generate_trailer_music(self, **kwargs) -> MusicTrack:
        raise MusicGenerationError("Trailer generation failed")


class _SucceedingBackend:
    """A backend that always succeeds with a mock track."""

    def __init__(self, name: str = "ok"):
        self.output_dir = "./output/music"
        self._name = name

    async def connect(self):
        pass

    async def close(self):
        pass

    async def health_check(self) -> dict:
        return {"available": True, "backend": self._name}

    async def generate(self, request: MusicGenerationRequest) -> MusicTrack:
        return MusicTrack(
            track_id=f"track_{self._name}",
            file_path=f"./output/music/{self._name}.mp3",
            duration=request.duration_ms / 1000.0,
            prompt=request.prompt,
            mood=request.mood,
            genre=request.genre,
        )

    async def generate_trailer_music(self, **kwargs) -> MusicTrack:
        return MusicTrack(
            track_id=f"trailer_{self._name}",
            file_path=f"./output/music/{self._name}_trailer.mp3",
            duration=kwargs.get("duration_seconds", 30),
            mood=kwargs.get("mood"),
            genre=kwargs.get("genre"),
        )


class TestFallbackMusicGenerationService:
    """Tests for FallbackMusicGenerationService."""

    @pytest.mark.asyncio
    async def test_fallback_to_second_backend(self):
        """First backend fails, second succeeds."""
        svc = FallbackMusicGenerationService([
            ("bad", _FailingBackend()),
            ("good", _SucceedingBackend("good")),
        ])
        request = MusicGenerationRequest(prompt="test", duration_ms=30000)
        track = await svc.generate(request)
        assert track.track_id == "track_good"
        assert track.backend_used == "good"
        assert svc._active_backend_name == "good"

    @pytest.mark.asyncio
    async def test_all_backends_fail_raises(self):
        """All backends failing raises MusicGenerationError."""
        svc = FallbackMusicGenerationService([
            ("bad1", _FailingBackend()),
            ("bad2", _FailingBackend()),
        ])
        request = MusicGenerationRequest(prompt="test", duration_ms=30000)
        with pytest.raises(MusicGenerationError, match="All music backends failed"):
            await svc.generate(request)

    @pytest.mark.asyncio
    async def test_health_check_returns_first_available(self):
        """Health check skips unavailable backends and returns first available."""
        svc = FallbackMusicGenerationService([
            ("bad", _FailingBackend()),
            ("good", _SucceedingBackend("good")),
        ])
        result = await svc.health_check()
        assert result["available"] is True
        assert result["backend"] == "good"

    @pytest.mark.asyncio
    async def test_health_check_all_unavailable(self):
        """Health check returns unavailable when all backends fail."""
        svc = FallbackMusicGenerationService([
            ("bad1", _FailingBackend()),
            ("bad2", _FailingBackend()),
        ])
        result = await svc.health_check()
        assert result["available"] is False

    @pytest.mark.asyncio
    async def test_first_backend_used_when_healthy(self):
        """First backend is used when it works (no unnecessary fallback)."""
        svc = FallbackMusicGenerationService([
            ("primary", _SucceedingBackend("primary")),
            ("secondary", _SucceedingBackend("secondary")),
        ])
        request = MusicGenerationRequest(prompt="test", duration_ms=30000)
        track = await svc.generate(request)
        assert track.track_id == "track_primary"
        assert track.backend_used == "primary"
        assert svc._active_backend_name == "primary"

    @pytest.mark.asyncio
    async def test_generate_trailer_music_fallback(self):
        """generate_trailer_music also falls back on failure."""
        svc = FallbackMusicGenerationService([
            ("bad", _FailingBackend()),
            ("good", _SucceedingBackend("good")),
        ])
        track = await svc.generate_trailer_music(
            mood=MusicMood.EPIC,
            genre=MusicGenre.CINEMATIC,
            duration_seconds=30,
        )
        assert track.track_id == "trailer_good"
        assert track.backend_used == "good"
        assert svc._active_backend_name == "good"

    @pytest.mark.asyncio
    async def test_generate_trailer_music_all_fail(self):
        """generate_trailer_music raises when all backends fail."""
        svc = FallbackMusicGenerationService([
            ("bad1", _FailingBackend()),
            ("bad2", _FailingBackend()),
        ])
        with pytest.raises(MusicGenerationError, match="All music backends failed"):
            await svc.generate_trailer_music(duration_seconds=30)

    def test_output_dir_propagates_to_all_backends(self):
        """Setting output_dir updates all backends."""
        b1 = _SucceedingBackend("a")
        b2 = _SucceedingBackend("b")
        svc = FallbackMusicGenerationService([("a", b1), ("b", b2)])
        svc.output_dir = "/new/path"
        assert b1.output_dir == "/new/path"
        assert b2.output_dir == "/new/path"

    @pytest.mark.asyncio
    async def test_connect_calls_all_backends(self):
        """connect() is called on every backend."""
        connected = []

        class _TrackingBackend(_SucceedingBackend):
            async def connect(self):
                connected.append(self._name)

        svc = FallbackMusicGenerationService([
            ("a", _TrackingBackend("a")),
            ("b", _TrackingBackend("b")),
        ])
        await svc.connect()
        assert connected == ["a", "b"]

    @pytest.mark.asyncio
    async def test_connect_continues_after_backend_failure(self):
        """connect() continues to remaining backends if one fails."""
        connected = []

        class _FailingConnectBackend(_SucceedingBackend):
            async def connect(self):
                raise ConnectionError("cannot reach service")

        class _TrackingBackend(_SucceedingBackend):
            async def connect(self):
                connected.append(self._name)

        svc = FallbackMusicGenerationService([
            ("broken", _FailingConnectBackend("broken")),
            ("ok", _TrackingBackend("ok")),
        ])
        await svc.connect()  # should not raise
        assert connected == ["ok"]

    @pytest.mark.asyncio
    async def test_close_calls_all_backends(self):
        """close() is called on every backend."""
        closed = []

        class _TrackingBackend(_SucceedingBackend):
            async def close(self):
                closed.append(self._name)

        svc = FallbackMusicGenerationService([
            ("a", _TrackingBackend("a")),
            ("b", _TrackingBackend("b")),
        ])
        await svc.close()
        assert closed == ["a", "b"]
