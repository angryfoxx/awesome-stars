from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path

import orjson
from pydantic import ValidationError
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

from awesome_stars.config import AwesomeStarsError, ProviderConfigError, Settings
from awesome_stars.models import ClassificationBatch, ClassifiedStore, Repo
from awesome_stars.storage import (
    load_classified,
    load_stars,
    merge_classifications,
    repos_needing_classification,
    save_classified,
    split_batches,
)

PREFERRED_CATEGORIES = [
    "AI Agents",
    "LLM Tooling",
    "Python",
    "Django",
    "FastAPI",
    "PostgreSQL",
    "Databases",
    "DevOps",
    "CI/CD",
    "Security",
    "Testing",
    "Frontend",
    "TypeScript",
    "React",
    "CLI Tools",
    "Observability",
    "Package Management",
    "GitHub Actions",
    "Documentation",
    "Learning Resources",
    "Miscellaneous",
]

SYSTEM_PROMPT = """You are classifying GitHub starred repositories into an awesome-list taxonomy.

Rules:
1. Use only the repository metadata provided.
2. Do not invent facts about the repository.
3. Choose a concise developer-friendly category.
4. Reuse existing category names when possible.
5. Avoid near-duplicate category names.
6. Use "Miscellaneous" when the repository purpose is unclear.
7. Keep short_reason under 120 characters.
8. Tags must be lowercase.
9. Tags should be useful for filtering.
10. Return a classification for every repository in the input batch.

Preferred categories:
AI Agents, LLM Tooling, Python, Django, FastAPI, PostgreSQL, Databases, DevOps, CI/CD,
Security, Testing, Frontend, TypeScript, React, CLI Tools, Observability,
Package Management, GitHub Actions, Documentation, Learning Resources, Miscellaneous.
"""


class ClassificationError(AwesomeStarsError):
    """Raised when classification process fails."""


class ClassificationValidationError(ClassificationError):
    """Raised when model output doesn't match expectations."""


@dataclass(slots=True)
class ClassificationSummary:
    total: int
    cached: int
    classified_now: int
    final_count: int


def build_agent(settings: Settings) -> Agent:
    settings.validate_provider()
    model_name = settings.resolved_model()

    if settings.ai_provider == "openrouter":
        model = OpenAIChatModel(
            model_name,
            provider=OpenAIProvider(
                base_url=settings.openrouter_base_url,
                api_key=settings.openrouter_api_key,
            ),
        )
    elif settings.ai_provider == "openai":
        model = OpenAIChatModel(
            model_name,
            provider=OpenAIProvider(api_key=settings.openai_api_key),
        )
    else:
        raise ProviderConfigError(f"Unsupported AI_PROVIDER: {settings.ai_provider}")

    return Agent(model=model, output_type=ClassificationBatch, system_prompt=SYSTEM_PROMPT)


def _build_user_prompt(batch: list[Repo], existing_categories: list[str]) -> str:
    payload = [
        {
            "full_name": repo.full_name,
            "description": repo.description,
            "language": repo.language,
            "topics": repo.topics,
            "homepage": repo.homepage,
            "stargazers_count": repo.stargazers_count,
        }
        for repo in batch
    ]
    payload_json = orjson.dumps(payload, option=orjson.OPT_INDENT_2).decode("utf-8")
    return (
        "Classify the following repositories. Existing categories to prefer when possible: "
        f"{', '.join(existing_categories) if existing_categories else 'none'}.\n"
        "Return only the structured output.\n"
        f"Repositories JSON:\n{payload_json}"
    )


def _validate_batch_output(batch: list[Repo], output: ClassificationBatch) -> None:
    expected = {repo.full_name for repo in batch}
    actual = {item.full_name for item in output.repositories}
    if len(output.repositories) != len(batch):
        raise ClassificationValidationError(
            f"Expected {len(batch)} classifications, got {len(output.repositories)}"
        )
    if actual != expected:
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        raise ClassificationValidationError(
            f"Classification mismatch. Missing={missing} Extra={extra}"
        )


def _coerce_output(raw_output: object) -> ClassificationBatch:
    try:
        if isinstance(raw_output, ClassificationBatch):
            return raw_output
        return ClassificationBatch.model_validate(raw_output)
    except ValidationError as exc:
        raise ClassificationValidationError(f"Invalid structured output: {exc}") from exc


async def classify_repositories_async(
    settings: Settings,
    *,
    force: bool,
    limit: int | None,
    batch_size: int | None = None,
    stars_path: Path | None = None,
    classified_input_path: Path | None = None,
    classified_output_path: Path | None = None,
) -> ClassificationSummary:
    selected_stars_path = stars_path or settings.stars_path
    selected_classified_input_path = classified_input_path or settings.classified_path
    selected_classified_output_path = (
        classified_output_path or classified_input_path or settings.classified_path
    )

    stars = load_stars(selected_stars_path)
    store: ClassifiedStore = load_classified(selected_classified_input_path)

    repos = stars.repositories[:limit] if limit is not None else stars.repositories
    pending = repos_needing_classification(repos, store, force=force)
    size = batch_size or settings.batch_size

    print(f"Total repos: {len(repos)}")
    print(f"Already cached repos: {len(repos) - len(pending)}")
    print(f"Repos requiring classification: {len(pending)}")
    if not pending:
        print("All repositories are already classified. Nothing to do.")
        return ClassificationSummary(
            total=len(repos),
            cached=len(repos),
            classified_now=0,
            final_count=len(store.repositories),
        )

    agent = build_agent(settings)
    batches = split_batches(pending, size)
    for index, batch in enumerate(batches, start=1):
        print(f"Classifying batch {index}/{len(batches)} (size={len(batch)})...")
        existing_categories = sorted(
            {item.category for item in store.repositories.values()} | set(PREFERRED_CATEGORIES)
        )
        prompt = _build_user_prompt(batch, existing_categories)
        try:
            result = await agent.run(prompt)
            output = _coerce_output(result.output)
            _validate_batch_output(batch, output)
        except ClassificationValidationError:
            raise
        except Exception as exc:
            raise ClassificationError(f"Batch {index} classification failed: {exc}") from exc

        merge_classifications(store, output)
        save_classified(selected_classified_output_path, store)

    print(f"Final classified count: {len(store.repositories)}")
    return ClassificationSummary(
        total=len(repos),
        cached=len(repos) - len(pending),
        classified_now=len(pending),
        final_count=len(store.repositories),
    )


def classify_repositories(
    settings: Settings,
    *,
    force: bool,
    limit: int | None,
    batch_size: int | None = None,
    stars_path: Path | None = None,
    classified_input_path: Path | None = None,
    classified_output_path: Path | None = None,
) -> ClassificationSummary:
    return asyncio.run(
        classify_repositories_async(
            settings,
            force=force,
            limit=limit,
            batch_size=batch_size,
            stars_path=stars_path,
            classified_input_path=classified_input_path,
            classified_output_path=classified_output_path,
        )
    )
