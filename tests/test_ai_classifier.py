from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from awesome_stars.ai_classifier import ClassificationValidationError, classify_repositories
from awesome_stars.config import ProviderConfigError
from awesome_stars.models import (
    ClassificationBatch,
    ClassifiedStore,
    Repo,
    RepoClassification,
    StarsFile,
)
from awesome_stars.storage import save_classified, save_stars


def _repo(name: str) -> Repo:
    return Repo(
        full_name=name,
        html_url=f"https://github.com/{name}",
        owner=name.split("/")[0],
        topics=[],
    )


class DummyAgent:
    def __init__(self, outputs):
        self._outputs = outputs
        self._idx = 0

    async def run(self, _: str):
        output = self._outputs[self._idx]
        self._idx += 1
        return SimpleNamespace(output=output)


def _write_stars(path: Path, repos: list[Repo]) -> None:
    save_stars(path, StarsFile(fetched_at=datetime.now(UTC), repositories=repos))


def test_provider_config_error_when_openrouter_key_missing(settings) -> None:
    settings.ai_provider = "openrouter"
    settings.openrouter_api_key = None
    _write_stars(settings.stars_path, [_repo("a/one")])
    with pytest.raises(ProviderConfigError):
        classify_repositories(settings, force=False, limit=None)


def test_classify_skips_cached(settings) -> None:
    repos = [_repo("a/one"), _repo("a/two")]
    _write_stars(settings.stars_path, repos)

    store = ClassifiedStore(
        updated_at=datetime.now(UTC),
        repositories={
            "a/one": RepoClassification(
                full_name="a/one",
                category="Python",
                short_reason="Useful",
                tags=["python"],
            )
        },
    )
    save_classified(settings.classified_path, store)

    settings.ai_provider = "openrouter"
    settings.openrouter_api_key = "key"

    agent = DummyAgent(
        [
            ClassificationBatch(
                repositories=[
                    RepoClassification(
                        full_name="a/two",
                        category="Testing",
                        short_reason="Test util",
                        tags=["testing"],
                    )
                ]
            )
        ]
    )

    with patch("awesome_stars.ai_classifier.build_agent", return_value=agent):
        summary = classify_repositories(settings, force=False, limit=None, batch_size=10)

    assert summary.cached == 1
    assert summary.classified_now == 1


def test_classification_validation_failure(settings) -> None:
    settings.ai_provider = "openrouter"
    settings.openrouter_api_key = "key"
    _write_stars(settings.stars_path, [_repo("a/one")])

    agent = DummyAgent([ClassificationBatch(repositories=[])])
    with (
        patch("awesome_stars.ai_classifier.build_agent", return_value=agent),
        pytest.raises(ClassificationValidationError),
    ):
        classify_repositories(settings, force=True, limit=None, batch_size=10)


def test_classify_no_pending_repos_exits_without_writing(settings, capsys) -> None:
    repos = [_repo("a/one")]
    _write_stars(settings.stars_path, repos)

    store = ClassifiedStore(
        updated_at=datetime.now(UTC),
        repositories={
            "a/one": RepoClassification(
                full_name="a/one",
                category="Python",
                short_reason="Useful",
                tags=["python"],
            )
        },
    )
    save_classified(settings.classified_path, store)
    before_mtime_ns = settings.classified_path.stat().st_mtime_ns

    summary = classify_repositories(settings, force=False, limit=None, batch_size=10)
    after_mtime_ns = settings.classified_path.stat().st_mtime_ns

    assert summary.cached == 1
    assert summary.classified_now == 0
    assert summary.final_count == 1
    assert before_mtime_ns == after_mtime_ns
    assert "Nothing to do." in capsys.readouterr().out


def test_classify_only_new_repo_preserves_existing_entries(settings) -> None:
    repos = [_repo("a/one"), _repo("a/two")]
    _write_stars(settings.stars_path, repos)

    existing = RepoClassification(
        full_name="a/one",
        category="Python",
        short_reason="Existing classification",
        tags=["python"],
    )
    store = ClassifiedStore(
        updated_at=datetime.now(UTC),
        repositories={"a/one": existing},
    )
    save_classified(settings.classified_path, store)

    settings.ai_provider = "openrouter"
    settings.openrouter_api_key = "key"
    agent = DummyAgent(
        [
            ClassificationBatch(
                repositories=[
                    RepoClassification(
                        full_name="a/two",
                        category="Testing",
                        short_reason="New classification",
                        tags=["testing"],
                    )
                ]
            )
        ]
    )

    with patch("awesome_stars.ai_classifier.build_agent", return_value=agent):
        summary = classify_repositories(settings, force=False, limit=None, batch_size=10)

    merged = ClassifiedStore.model_validate_json(settings.classified_path.read_bytes())
    assert summary.cached == 1
    assert summary.classified_now == 1
    assert summary.final_count == 2
    assert merged.repositories["a/one"] == existing
    assert merged.repositories["a/two"].category == "Testing"
