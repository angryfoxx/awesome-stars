from __future__ import annotations

from datetime import UTC, datetime

from awesome_stars.models import ClassificationBatch, ClassifiedStore, Repo, RepoClassification
from awesome_stars.storage import (
    load_classified,
    merge_classifications,
    repos_needing_classification,
    save_classified,
    split_batches,
)


def _repo(name: str) -> Repo:
    return Repo(
        full_name=name,
        html_url=f"https://github.com/{name}",
        owner=name.split("/")[0],
        topics=[],
    )


def test_storage_roundtrip(settings) -> None:
    store = ClassifiedStore(
        updated_at=datetime.now(UTC),
        repositories={
            "a/b": RepoClassification(
                full_name="a/b",
                category="Python",
                short_reason="Useful",
                tags=["python"],
            )
        },
    )
    save_classified(settings.classified_path, store)
    loaded = load_classified(settings.classified_path)
    assert "a/b" in loaded.repositories


def test_skip_cached_and_force() -> None:
    repos = [_repo("a/one"), _repo("a/two")]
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
    assert [r.full_name for r in repos_needing_classification(repos, store, force=False)] == [
        "a/two"
    ]
    assert len(repos_needing_classification(repos, store, force=True)) == 2


def test_merge_and_batches() -> None:
    store = ClassifiedStore(updated_at=datetime.now(UTC), repositories={})
    batch = ClassificationBatch(
        repositories=[
            RepoClassification(
                full_name="a/one",
                category="Python",
                short_reason="Useful",
                tags=["python"],
            )
        ]
    )
    merged = merge_classifications(store, batch)
    assert "a/one" in merged.repositories

    chunks = split_batches([1, 2, 3, 4, 5], 2)
    assert chunks == [[1, 2], [3, 4], [5]]
