from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator


class Repo(BaseModel):
    full_name: str
    html_url: str
    description: str | None = None
    homepage: str | None = None
    language: str | None = None
    topics: list[str] = Field(default_factory=list)
    stargazers_count: int = 0
    forks_count: int = 0
    pushed_at: datetime | None = None
    archived: bool = False
    owner: str
    license: str | None = None

    @classmethod
    def from_github_api(cls, payload: dict[str, Any]) -> Repo:
        return cls.model_validate(
            {
                "full_name": payload.get("full_name"),
                "html_url": payload.get("html_url"),
                "description": payload.get("description"),
                "homepage": payload.get("homepage"),
                "language": payload.get("language"),
                "topics": payload.get("topics") or [],
                "stargazers_count": payload.get("stargazers_count") or 0,
                "forks_count": payload.get("forks_count") or 0,
                "pushed_at": payload.get("pushed_at"),
                "archived": bool(payload.get("archived")),
                "owner": (payload.get("owner") or {}).get("login"),
                "license": (payload.get("license") or {}).get("name"),
            }
        )


class RepoClassification(BaseModel):
    full_name: str
    category: str
    short_reason: str = Field(max_length=120)
    tags: list[str] = Field(default_factory=list)

    @field_validator("category")
    @classmethod
    def category_not_empty(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("category cannot be empty")
        return normalized

    @model_validator(mode="after")
    def normalize_tags(self) -> RepoClassification:
        self.tags = [tag.strip().lower() for tag in self.tags if tag.strip()]
        return self


class ClassificationBatch(BaseModel):
    repositories: list[RepoClassification]


class StarsFile(BaseModel):
    fetched_at: datetime
    repositories: list[Repo]


class ClassifiedStore(BaseModel):
    updated_at: datetime
    repositories: dict[str, RepoClassification] = Field(default_factory=dict)
