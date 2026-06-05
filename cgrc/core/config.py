"""Application configuration: YAML file + environment variables.

Priority (high → low):
  1. Environment variables (CGRC_*)
  2. config.yaml (or path from CGRC_CONFIG_FILE)
  3. Built-in defaults

Future: Admin UI will persist connection settings to `system_settings` table
and hot-reload via POST /v1/admin/settings/database (Phase 2).
"""

from __future__ import annotations

import os
from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class StorageBackend(StrEnum):
    MEMORY = "memory"
    DATABASE = "database"


class DatabaseDriver(StrEnum):
    SQLITE = "sqlite"
    POSTGRESQL = "postgresql"


class StorageSettings(BaseSettings):
    backend: StorageBackend = StorageBackend.DATABASE


class DatabaseSettings(BaseSettings):
    driver: DatabaseDriver = DatabaseDriver.SQLITE
    path: str = "data/cgrc.db"
    url: str | None = None
    echo: bool = False
    pool_size: int = 5

    def resolved_url(self, project_root: Path = PROJECT_ROOT) -> str:
        if self.url:
            return self.url
        if self.driver == DatabaseDriver.SQLITE:
            db_path = Path(self.path)
            if not db_path.is_absolute():
                db_path = project_root / db_path
            db_path.parent.mkdir(parents=True, exist_ok=True)
            return f"sqlite+aiosqlite:///{db_path}"
        if self.driver == DatabaseDriver.POSTGRESQL:
            raise ValueError("postgresql requires database.url in config or CGRC_DATABASE__URL")
        raise ValueError(f"unsupported database driver: {self.driver}")


class RedisSettings(BaseSettings):
    enabled: bool = False
    url: str = "redis://localhost:6379/0"


class ServerSettings(BaseSettings):
    host: str = "0.0.0.0"
    port: int = 8000


class AssistantSettings(BaseSettings):
    """Governance assistant LLM — CAP-29. Empty base_url = offline summary mode."""

    enabled: bool = True
    base_url: str = ""
    api_key: str = ""
    model: str = "default"
    timeout_seconds: int = 60
    retention_days: int = 90


class ModelSlotSettings(BaseSettings):
    """Single model endpoint — CAP-30 platform default."""

    enabled: bool = False
    base_url: str = ""
    api_key: str = ""
    model: str = "default"
    timeout_seconds: int = 30


class ModelsSettings(BaseSettings):
    content_pre_review: ModelSlotSettings = Field(default_factory=ModelSlotSettings)
    content_qc: ModelSlotSettings = Field(default_factory=ModelSlotSettings)
    appeal_pre_review: ModelSlotSettings = Field(default_factory=ModelSlotSettings)
    appeal_qc: ModelSlotSettings = Field(default_factory=ModelSlotSettings)


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CGRC_",
        env_nested_delimiter="__",
        extra="ignore",
    )

    environment: str = "local"
    storage: StorageSettings = Field(default_factory=StorageSettings)
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    redis: RedisSettings = Field(default_factory=RedisSettings)
    server: ServerSettings = Field(default_factory=ServerSettings)
    assistant: AssistantSettings = Field(default_factory=AssistantSettings)
    models: ModelsSettings = Field(default_factory=ModelsSettings)

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # Environment variables override config.yaml values passed via init_settings.
        return env_settings, init_settings, dotenv_settings, file_secret_settings

    @classmethod
    def from_yaml(cls, path: Path) -> AppSettings:
        if not path.exists():
            return cls()
        with path.open(encoding="utf-8") as f:
            raw: dict[str, Any] = yaml.safe_load(f) or {}
        return cls(**raw)


def _load_yaml_defaults() -> dict[str, Any]:
    config_file = os.getenv("CGRC_CONFIG_FILE", "config.yaml")
    path = Path(config_file)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    if not path.exists():
        example = PROJECT_ROOT / "config.example.yaml"
        if example.exists() and path.name == "config.yaml":
            path = example
        else:
            return {}
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


@lru_cache
def get_settings() -> AppSettings:
    """Load settings once; env vars override YAML values."""
    yaml_data = _load_yaml_defaults()
    return AppSettings(**yaml_data)


def reset_settings_cache() -> None:
    get_settings.cache_clear()
