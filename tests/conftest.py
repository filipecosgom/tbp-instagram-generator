from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def isolate_user_data(tmp_path, monkeypatch):
    monkeypatch.setenv("TBP_USER_DATA_DIR", str(tmp_path / "appdata"))
