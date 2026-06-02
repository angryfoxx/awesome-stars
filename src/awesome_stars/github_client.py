from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any

import httpx2 as httpx
from tqdm import tqdm

from awesome_stars.config import AwesomeStarsError, Settings
from awesome_stars.models import Repo, StarsFile

GITHUB_STARRED_URL = "https://api.github.com/user/starred"


class GitHubClientError(AwesomeStarsError):
    """Base GitHub client error."""


class GitHubRateLimitError(GitHubClientError):
    """Raised when hitting GitHub API rate limits."""


def parse_link_header(link_header: str) -> dict[str, str]:
    links: dict[str, str] = {}
    if not link_header:
        return links
    parts = [part.strip() for part in link_header.split(",") if part.strip()]
    for part in parts:
        section = [piece.strip() for piece in part.split(";")]
        if not section or not section[0].startswith("<") or not section[0].endswith(">"):
            continue
        url = section[0][1:-1]
        rel_name = None
        for meta in section[1:]:
            if meta.startswith("rel="):
                rel_name = meta.split("=", 1)[1].strip('"')
                break
        if rel_name:
            links[rel_name] = url
    return links


def get_next_url(links: dict[str, str]) -> str | None:
    return links.get("next")


def _extract_error_message(response: httpx.Response) -> str:
    try:
        payload = response.json()
        message = payload.get("message")
        if isinstance(message, str) and message.strip():
            return message
    except Exception:
        pass
    body = response.text.strip()
    return body[:240] if body else "No response body"


def _reset_timestamp(response: httpx.Response) -> str | None:
    reset_epoch = response.headers.get("X-RateLimit-Reset")
    if reset_epoch and reset_epoch.isdigit():
        dt = datetime.fromtimestamp(int(reset_epoch), tz=UTC)
        return dt.isoformat()
    retry_after = response.headers.get("Retry-After")
    if retry_after and retry_after.isdigit():
        return f"in {retry_after} seconds"
    date_header = response.headers.get("Date")
    if date_header:
        try:
            return parsedate_to_datetime(date_header).isoformat()
        except Exception:
            return None
    return None


def _check_response(response: httpx.Response) -> None:
    if response.status_code in {403, 429}:
        remaining = response.headers.get("X-RateLimit-Remaining")
        if remaining == "0" or response.status_code == 429:
            reset_at = _reset_timestamp(response)
            msg = "GitHub API rate limit reached"
            if reset_at:
                msg += f"; try again around {reset_at}"
            raise GitHubRateLimitError(msg)
    if response.is_error:
        message = _extract_error_message(response)
        raise GitHubClientError(f"GitHub API request failed ({response.status_code}): {message}")


async def fetch_starred_async(settings: Settings, *, limit: int | None = None) -> StarsFile:
    token = settings.ensure_github_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }

    all_repos: list[Repo] = []
    next_url: str | None = f"{GITHUB_STARRED_URL}?per_page=100"

    with tqdm(desc="Fetching stars", unit="page", dynamic_ncols=True) as progress:
        async with httpx.AsyncClient(headers=headers, timeout=30.0) as client:
            while next_url:
                response = await client.get(next_url)
                progress.update(1)
                _check_response(response)
                payload: Any = response.json()
                if not isinstance(payload, list):
                    raise GitHubClientError("Unexpected GitHub response format; expected a list.")
                all_repos.extend(Repo.from_github_api(item) for item in payload)
                progress.set_postfix(repos=len(all_repos))
                links = parse_link_header(response.headers.get("Link", ""))
                next_url = get_next_url(links)

    hard_limit = limit if limit is not None else settings.max_repos_per_run
    if hard_limit is not None:
        all_repos = all_repos[:hard_limit]

    return StarsFile(fetched_at=datetime.now(UTC), repositories=all_repos)


def fetch_starred(settings: Settings, *, limit: int | None = None) -> StarsFile:
    return asyncio.run(fetch_starred_async(settings, limit=limit))
