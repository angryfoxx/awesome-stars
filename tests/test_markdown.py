from __future__ import annotations

from datetime import UTC, datetime

from awesome_stars.markdown import render_readme
from awesome_stars.models import ClassifiedStore, Repo, RepoClassification, StarsFile


def test_markdown_generation_order_and_archived() -> None:
    stars = StarsFile(
        fetched_at=datetime.now(UTC),
        repositories=[
            Repo(
                full_name="z/popular",
                html_url="https://github.com/z/popular",
                owner="z",
                stargazers_count=100_000,
                archived=False,
                description=None,
                topics=[],
            ),
            Repo(
                full_name="a/high",
                html_url="https://github.com/a/high",
                owner="a",
                stargazers_count=100,
                archived=True,
                description=None,
                topics=[],
            ),
            Repo(
                full_name="b/low",
                html_url="https://github.com/b/low",
                owner="b",
                stargazers_count=10,
                description="Low repo",
                topics=[],
            ),
        ],
    )
    store = ClassifiedStore(
        updated_at=datetime.now(UTC),
        repositories={
            "a/high": RepoClassification(
                full_name="a/high",
                category="Python",
                short_reason="High impact",
                tags=["python"],
            ),
            "b/low": RepoClassification(
                full_name="b/low",
                category="Python",
                short_reason="Utility",
                tags=["tools"],
            ),
            "z/popular": RepoClassification(
                full_name="z/popular",
                category="Python",
                short_reason="Very popular",
                tags=["python"],
            ),
        },
    )

    content = render_readme(stars, store)
    assert "## Python" in content
    assert "(100)" not in content
    assert "(100000)" not in content
    assert content.index("[a/high](https://github.com/a/high)") < content.index(
        "[b/low](https://github.com/b/low)"
    )
    assert content.index("[b/low](https://github.com/b/low)") < content.index(
        "[z/popular](https://github.com/z/popular)"
    )
    assert "High impact" in content
    assert "archived" in content
