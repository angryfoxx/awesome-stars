from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_BATCH_SIZE = 20
DEFAULT_AI_PROVIDER = "openrouter"
DEFAULT_OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_OPENROUTER_MODEL = "openai/gpt-4o-mini"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"


class AwesomeStarsError(Exception):
    """Base exception for the application."""


class ProviderConfigError(AwesomeStarsError):
    """Raised when AI provider settings are invalid."""


class ConfigError(AwesomeStarsError):
    """Raised when required configuration is missing."""


@dataclass(slots=True)
class Settings:
    github_token: str | None
    ai_provider: str
    openrouter_api_key: str | None
    openrouter_base_url: str
    openrouter_model: str
    openai_api_key: str | None
    openai_model: str
    ai_model: str | None
    batch_size: int
    max_repos_per_run: int | None
    output_path: Path
    stars_path: Path
    classified_path: Path
    project_root: Path

    @classmethod
    def from_env(cls, project_root: Path | None = None) -> Settings:
        root = project_root or Path.cwd()
        max_repos = os.getenv("MAX_REPOS_PER_RUN")
        return cls(
            github_token=os.getenv("GITHUB_TOKEN"),
            ai_provider=os.getenv("AI_PROVIDER", DEFAULT_AI_PROVIDER).strip().lower(),
            openrouter_api_key=os.getenv("OPENROUTER_API_KEY"),
            openrouter_base_url=os.getenv(
                "OPENROUTER_BASE_URL", DEFAULT_OPENROUTER_BASE_URL
            ).strip(),
            openrouter_model=os.getenv("OPENROUTER_MODEL", DEFAULT_OPENROUTER_MODEL).strip(),
            openai_api_key=os.getenv("OPENAI_API_KEY"),
            openai_model=os.getenv("OPENAI_MODEL", DEFAULT_OPENAI_MODEL).strip(),
            ai_model=os.getenv("AI_MODEL") or None,
            batch_size=DEFAULT_BATCH_SIZE,
            max_repos_per_run=int(max_repos) if max_repos else None,
            output_path=root / "readme.md",
            stars_path=root / "data" / "stars.json",
            classified_path=root / "data" / "classified.json",
            project_root=root,
        )

    def resolved_model(self) -> str:
        return self.ai_model or (
            self.openrouter_model if self.ai_provider == "openrouter" else self.openai_model
        )

    def ensure_github_token(self) -> str:
        if not self.github_token:
            raise ConfigError("GITHUB_TOKEN is required for fetch command.")
        return self.github_token

    def validate_provider(self) -> None:
        if self.ai_provider == "openrouter":
            if not self.openrouter_api_key:
                raise ProviderConfigError(
                    "OPENROUTER_API_KEY is required when AI_PROVIDER=openrouter."
                )
            return
        if self.ai_provider == "openai":
            if not self.openai_api_key:
                raise ProviderConfigError("OPENAI_API_KEY is required when AI_PROVIDER=openai.")
            return
        raise ProviderConfigError(f"Unsupported AI_PROVIDER: {self.ai_provider}")
