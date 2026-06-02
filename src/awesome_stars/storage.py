from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import orjson

from awesome_stars.config import AwesomeStarsError
from awesome_stars.models import ClassificationBatch, ClassifiedStore, Repo, StarsFile


class StorageError(AwesomeStarsError):
    """Raised for JSON storage read/write failures."""


def ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def read_json(path: Path) -> dict[str, Any]:
    try:
        if not path.exists():
            return {}
        return cast(dict[str, Any], orjson.loads(path.read_bytes()))
    except Exception as exc:  # pragma: no cover - defensive path
        raise StorageError(f"Failed to read JSON from {path}: {exc}") from exc


def write_json(path: Path, payload: dict[str, Any]) -> None:
    try:
        ensure_parent(path)
        serialized = orjson.dumps(payload, option=orjson.OPT_INDENT_2)
        path.write_bytes(serialized)
    except Exception as exc:  # pragma: no cover - defensive path
        raise StorageError(f"Failed to write JSON to {path}: {exc}") from exc


def load_stars(path: Path) -> StarsFile:
    data = read_json(path)
    if not data:
        raise StorageError(f"Stars file not found or empty: {path}")
    try:
        return StarsFile.model_validate(data)
    except Exception as exc:
        raise StorageError(f"Invalid stars data in {path}: {exc}") from exc


def save_stars(path: Path, stars_file: StarsFile) -> None:
    write_json(path, stars_file.model_dump(mode="json"))


def load_classified(path: Path) -> ClassifiedStore:
    data = read_json(path)
    if not data:
        return ClassifiedStore(updated_at=datetime.now(UTC), repositories={})
    try:
        return ClassifiedStore.model_validate(data)
    except Exception as exc:
        raise StorageError(f"Invalid classified data in {path}: {exc}") from exc


def save_classified(path: Path, store: ClassifiedStore) -> None:
    write_json(path, store.model_dump(mode="json"))


def merge_classifications(store: ClassifiedStore, batch: ClassificationBatch) -> ClassifiedStore:
    for item in batch.repositories:
        store.repositories[item.full_name] = item
    store.updated_at = datetime.now(UTC)
    return store


def repos_needing_classification(
    stars: Iterable[Repo],
    store: ClassifiedStore,
    *,
    force: bool,
) -> list[Repo]:
    if force:
        return list(stars)
    return [repo for repo in stars if repo.full_name not in store.repositories]


def split_batches[T](items: list[T], size: int) -> list[list[T]]:
    if size <= 0:
        raise ValueError("Batch size must be greater than zero.")
    return [items[i : i + size] for i in range(0, len(items), size)]
