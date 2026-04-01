"""Environment configuration for the Video Editor Agent."""

import os
from dataclasses import dataclass


@dataclass
class Config:
    """Application configuration loaded from environment variables."""

    # LLM Provider selection: "anthropic" or "gemini"
    llm_provider: str = "anthropic"

    # Anthropic API (for LLM reasoning)
    anthropic_api_key: str = ""
    anthropic_api_key_backup: str = ""

    # Google Gemini API (alternative LLM)
    gemini_api_key: str = ""
    gemini_api_key_backup: str = ""
    gemini_model: str = "gemini-3-pro-preview"  # or gemini-3-flash-preview

    # ElevenLabs API (for music generation)
    elevenlabs_api_key: str = ""

    # Separate music generation API key (optional, falls back to main key)
    elevenlabs_music_api_key: str = ""

    # Fal.ai API key (alternative backend for ElevenLabs music)
    fal_api_key: str = ""

    # ACE-Step self-hosted music generation (Cloud Run)
    ace_step_service_url: str = ""
    ace_step_api_key: str = ""

    # Music settings
    music_output_dir: str = "./output/music"
    music_generation_timeout: float = 120.0

    # Content Agent path (for importing as dependency)
    content_agent_path: str = ""

    @classmethod
    def from_env(cls) -> "Config":
        """Load configuration from environment variables."""
        return cls(
            llm_provider=os.environ.get("LLM_PROVIDER", "anthropic"),
            anthropic_api_key=os.environ.get("ANTHROPIC_API_KEY", ""),
            anthropic_api_key_backup=os.environ.get("ANTHROPIC_API_KEY_BACKUP", ""),
            gemini_api_key=os.environ.get("GEMINI_API_KEY", os.environ.get("GOOGLE_API_KEY", "")),
            gemini_api_key_backup=os.environ.get("GEMINI_API_KEY_BACKUP", ""),
            gemini_model=os.environ.get("GEMINI_MODEL", "gemini-3-pro-preview"),
            elevenlabs_api_key=os.environ.get("ELEVENLABS_API_KEY", ""),
            elevenlabs_music_api_key=os.environ.get("ELEVENLABS_MUSIC_API_KEY", ""),
            fal_api_key=os.environ.get("FAL_API_KEY", ""),
            ace_step_service_url=os.environ.get("ACE_STEP_SERVICE_URL", ""),
            ace_step_api_key=os.environ.get("ACE_STEP_API_KEY", ""),
            music_output_dir=os.environ.get("MUSIC_OUTPUT_DIR", "./output/music"),
            music_generation_timeout=float(
                os.environ.get("MUSIC_GENERATION_TIMEOUT", "120.0")
            ),
            content_agent_path=os.environ.get("CONTENT_AGENT_PATH", ""),
        )

    def get_anthropic_api_keys(self) -> list[str]:
        """Get list of Anthropic API keys (primary first, then backup)."""
        keys = []
        if self.anthropic_api_key:
            keys.append(self.anthropic_api_key)
        if self.anthropic_api_key_backup:
            keys.append(self.anthropic_api_key_backup)
        return keys

    def get_gemini_api_keys(self) -> list[str]:
        """Get list of Gemini API keys (primary first, then backup)."""
        keys = []
        if self.gemini_api_key:
            keys.append(self.gemini_api_key)
        if self.gemini_api_key_backup:
            keys.append(self.gemini_api_key_backup)
        return keys

    def get_llm_api_keys(self) -> list[str]:
        """Get API keys for the configured LLM provider."""
        if self.llm_provider == "gemini":
            return self.get_gemini_api_keys()
        return self.get_anthropic_api_keys()

    def get_music_api_key(self) -> str:
        """Get the API key for music generation (prefers dedicated music key)."""
        return self.elevenlabs_music_api_key or self.elevenlabs_api_key

    def use_ace_step_backend(self) -> bool:
        """Check if ACE-Step self-hosted backend should be used for music generation."""
        return bool(self.ace_step_service_url)

    def use_fal_backend(self) -> bool:
        """Check if Fal backend should be used for music generation."""
        return bool(self.fal_api_key)

    def validate(self) -> list[str]:
        """Validate required configuration. Returns list of missing fields."""
        missing: list[str] = []

        # Check LLM provider API key
        if self.llm_provider == "gemini":
            if not self.gemini_api_key:
                missing.append("GEMINI_API_KEY (or GOOGLE_API_KEY)")
        else:  # anthropic (default)
            if not self.anthropic_api_key:
                missing.append("ANTHROPIC_API_KEY")

        # Need at least one music generation option
        if not self.elevenlabs_api_key and not self.elevenlabs_music_api_key and not self.fal_api_key and not self.ace_step_service_url:
            missing.append("ELEVENLABS_API_KEY, ELEVENLABS_MUSIC_API_KEY, FAL_API_KEY, or ACE_STEP_SERVICE_URL")

        return missing
