from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_data_dir() -> Path:
    if os.name == "nt":
        local_app = os.environ.get("LOCALAPPDATA")
        if local_app:
            return Path(local_app) / "NEXUS" / "data"
    return Path.home() / ".local" / "share" / "nexus" / "data"


def _default_artifacts_dir() -> Path:
    if os.name == "nt":
        local_app = os.environ.get("LOCALAPPDATA")
        if local_app:
            return Path(local_app) / "NEXUS" / "artifacts"
    return Path.home() / ".local" / "share" / "nexus" / "artifacts"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="NEXUS_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: str = "development"
    api_host: str = "127.0.0.1"
    api_port: int = 8765
    log_level: str = "INFO"

    # Optional bearer token for loopback API protection (enabled in production / Tauri launch)
    auth_token: str | None = None

    data_dir: Path = Field(default_factory=_default_data_dir)
    artifacts_dir: Path = Field(default_factory=_default_artifacts_dir)

    # Comma-separated absolute directory paths permitted for file automation
    approved_roots_raw: str = Field(default="", alias="NEXUS_APPROVED_ROOTS")

    # Local-first AI configuration
    default_provider: str = "ollama"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.2:latest"
    allow_cloud_ai: bool = False

    # Allowed local origins for CORS
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:1420",
            "http://127.0.0.1:1420",
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "tauri://localhost",
            "http://tauri.localhost",
        ]
    )

    @property
    def db_path(self) -> Path:
        return self.data_dir / "nexus.db"

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.db_path.as_posix()}"

    @property
    def approved_roots(self) -> list[Path]:
        roots: list[Path] = []
        if self.approved_roots_raw.strip():
            for part in self.approved_roots_raw.split(","):
                cleaned = part.strip()
                if cleaned:
                    roots.append(Path(cleaned).resolve())
        return roots


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.artifacts_dir.mkdir(parents=True, exist_ok=True)
    return settings
