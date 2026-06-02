from __future__ import annotations

from collections import deque
from unittest.mock import patch

import httpx2 as httpx

from awesome_stars.github_client import fetch_starred, get_next_url, parse_link_header


def test_parse_link_header_and_next_url() -> None:
    header = (
        '<https://api.github.com/user/starred?page=2>; rel="next", '
        '<https://api.github.com/user/starred?page=3>; rel="last"'
    )
    links = parse_link_header(header)
    assert links["next"].endswith("page=2")
    assert links["last"].endswith("page=3")
    next_url = get_next_url(links)
    assert next_url is not None
    assert next_url.endswith("page=2")


def test_fetch_starred_handles_pagination(settings) -> None:
    settings.github_token = "token"
    page1 = [
        {
            "full_name": "org/repo1",
            "html_url": "https://github.com/org/repo1",
            "owner": {"login": "org"},
            "topics": ["python"],
            "archived": False,
        }
    ]
    page2 = [
        {
            "full_name": "org/repo2",
            "html_url": "https://github.com/org/repo2",
            "owner": {"login": "org"},
            "topics": ["ai"],
            "archived": False,
        }
    ]

    responses = deque(
        [
            httpx.Response(
                200,
                json=page1,
                headers={"Link": '<https://api.github.com/user/starred?page=2>; rel="next"'},
                request=httpx.Request("GET", "https://api.github.com/user/starred?per_page=100"),
            ),
            httpx.Response(
                200,
                json=page2,
                request=httpx.Request("GET", "https://api.github.com/user/starred?page=2"),
            ),
        ]
    )

    async def fake_get(_: str) -> httpx.Response:
        return responses.popleft()

    with patch("httpx2.AsyncClient.get", side_effect=fake_get):
        result = fetch_starred(settings)

    assert [repo.full_name for repo in result.repositories] == ["org/repo1", "org/repo2"]
