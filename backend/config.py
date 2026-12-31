"""Central configuration for the Voxa backend.

Every setting can be overridden with an environment variable or a value in
`backend/.env` (copy `.env.example` to `.env` and fill it in). `.env` is
git-ignored, so the API key never gets committed.
"""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    # --- Third-party dubbing / LLM API (paste your values in backend/.env) ---
    dubbing_api_base_url: str = ""
    dubbing_api_key: str = ""
    # Path appended to the base URL for the dubbing call.
    dubbing_api_path: str = "/dub"
    # Seconds to wait for the API. Dubbing can be slow, so this is generous.
    dubbing_api_timeout_seconds: float = 900.0
    # When true, skip the real API and return the original audio. Lets you
    # test the whole flow (download, merge, playback) before the API is set up.
    dubbing_mock: bool = False

    # --- Pipeline limits ---
    max_video_minutes: int = 30
    max_video_height: int = 720

    # --- Storage and web ---
    storage_dir: Path = BACKEND_DIR / "storage"
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    @property
    def dubbing_configured(self) -> bool:
        return bool(self.dubbing_api_base_url and self.dubbing_api_key)


settings = Settings()
