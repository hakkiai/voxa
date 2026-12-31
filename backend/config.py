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

    # --- LLM API used to rewrite the transcript as Hinglish (OpenAI-compatible chat API) ---
    llm_api_base_url: str = ""
    llm_api_key: str = ""
    llm_api_path: str = "/v1/chat/completions"
    llm_model: str = "claude-sonnet-5-5"
    # Seconds to wait for one LLM request. Translation can be slow.
    llm_timeout_seconds: float = 180.0

    # --- Text-to-speech ---
    # Edge neural voice used to speak the Hinglish. Hindi voices read Hinglish best:
    # hi-IN-MadhurNeural (male) or hi-IN-SwaraNeural (female).
    tts_voice: str = "hi-IN-MadhurNeural"

    # When true, skip the LLM and speech steps and keep the original audio. Lets you
    # test the download, merge and playback flow without calling any API.
    dubbing_mock: bool = False

    # --- Pipeline limits ---
    max_video_minutes: int = 30
    max_video_height: int = 720

    # --- Storage and web ---
    storage_dir: Path = BACKEND_DIR / "storage"
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    @property
    def llm_configured(self) -> bool:
        return bool(self.llm_api_base_url and self.llm_api_key)


settings = Settings()
