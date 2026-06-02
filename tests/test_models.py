from __future__ import annotations

import pytest
from pydantic import ValidationError

from awesome_stars.models import ClassificationBatch, Repo, RepoClassification


def test_repo_mapping_from_github_api() -> None:
    payload = {
        "full_name": "astral-sh/uv",
        "html_url": "https://github.com/astral-sh/uv",
        "description": "desc",
        "owner": {"login": "astral-sh"},
        "license": {"name": "MIT"},
        "topics": ["python", "packaging"],
        "archived": False,
    }
    repo = Repo.from_github_api(payload)
    assert repo.owner == "astral-sh"
    assert repo.license == "MIT"


def test_classification_validation_and_tag_normalization() -> None:
    item = RepoClassification(
        full_name="astral-sh/uv",
        category="Python",
        short_reason="Fast Python package manager.",
        tags=["Python", " Packaging "],
    )
    assert item.tags == ["python", "packaging"]

    with pytest.raises(ValidationError):
        RepoClassification(
            full_name="x/y",
            category="Python",
            short_reason="x" * 121,
            tags=[],
        )


def test_batch_validation() -> None:
    batch = ClassificationBatch(
        repositories=[
            RepoClassification(
                full_name="a/b",
                category="Testing",
                short_reason="Great tests.",
                tags=["testing"],
            )
        ]
    )
    assert batch.repositories[0].full_name == "a/b"
