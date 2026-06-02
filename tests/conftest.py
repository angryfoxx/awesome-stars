from __future__ import annotations

from pathlib import Path

import pytest

from awesome_stars.config import Settings


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    s = Settings.from_env(project_root=tmp_path)
    s.batch_size = 2
    return s
