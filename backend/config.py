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
    # Seconds to wait for one LLM request.
    llm_timeout_seconds: float = 90.0
    # Requests in flight at once, shared by every running dub.
    llm_concurrency: int = 4

    # --- Text-to-speech (Microsoft Edge neural voices) ---
    # Default voice when the request doesn't pick one; see voice.VOICES for the catalog.
    tts_voice: str = "en-US-BrianMultilingualNeural"
    # Most requests in flight at once, shared by every running dub. The limiter narrows this
    # automatically whenever the free service starts refusing connections.
    tts_concurrency: int = 6

    # When true, skip the LLM and speech steps and keep the original audio. Lets you
    # test the download, streaming and playback flow without calling any API.
    dubbing_mock: bool = False

    # --- Streaming pipeline ---
    # Length of one dubbed chunk. Each chunk is translated, voiced and published on its own,
    # so playback starts after the first one and the rest streams in behind it.
    chunk_seconds: float = 60.0
    # The opening chunk is shorter so the first frame plays sooner.
    first_chunk_seconds: float = 30.0
    # How many chunks are translated and voiced ahead of the one being published.
    lookahead_chunks: int = 4
    # Volume of the original soundtrack under the dub (0 = dub only). Values like 0.15 keep
    # music and ambience; the original is ducked further whenever the dub voice speaks.
    original_audio_volume: float = 0.0

    # --- Pipeline limits ---
    max_video_minutes: int = 240
    max_video_height: int = 720

    # --- Storage and web ---
    storage_dir: Path = BACKEND_DIR / "storage"
    # Cached translations and speech older than this are deleted at startup.
    cache_days: int = 14
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    @property
    def llm_configured(self) -> bool:
        return bool(self.llm_api_base_url and self.llm_api_key)


settings = Settings()
