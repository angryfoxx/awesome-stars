from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from awesome_stars.models import ClassifiedStore, Repo, RepoClassification, StarsFile


def _slugify(value: str) -> str:
    return value.strip().lower().replace("/", "-").replace(" ", "-")


def _resolve_classification(repo: Repo, store: ClassifiedStore) -> RepoClassification:
    existing = store.repositories.get(repo.full_name)
    if existing:
        return existing
    return RepoClassification(
        full_name=repo.full_name,
        category="Miscellaneous",
        short_reason="Not classified yet.",
        tags=[],
    )


def _compact_repo_line(repo: Repo, classification: RepoClassification) -> str:
    reason = classification.short_reason
    archived_suffix = ", archived" if repo.archived else ""
    return f"- [{repo.full_name}]({repo.html_url}) - {reason}{archived_suffix}"


def render_readme(stars: StarsFile, store: ClassifiedStore) -> str:
    category_map: dict[str, list[tuple[Repo, RepoClassification]]] = {}

    for repo in stars.repositories:
        classification = _resolve_classification(repo, store)
        category_map.setdefault(classification.category, []).append((repo, classification))

    categories = sorted(category_map.keys(), key=str.casefold)
    generated_at = datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    lines: list[str] = [
        "# Awesome Stars",
        "",
        "A curated and categorized list of my GitHub starred repositories.",
        "",
        "Generated automatically from my GitHub stars.",
        "",
        f"Generated at: {generated_at}",
        "",
        f"Total repositories: {len(stars.repositories)}",
        f"Total categories: {len(categories)}",
        "",
        "## Table of Contents",
        "",
    ]

    for category in categories:
        lines.append(f"- [{category}](#{_slugify(category)})")

    for category in categories:
        lines.extend(["", f"## {category}", ""])
        entries = sorted(category_map[category], key=lambda item: item[0].full_name.casefold())
        for repo, classification in entries:
            lines.append(_compact_repo_line(repo, classification))

    return "\n".join(lines).rstrip() + "\n"


def generate_readme(stars: StarsFile, store: ClassifiedStore, output_path: Path) -> None:
    output_path.write_text(render_readme(stars, store), encoding="utf-8")
