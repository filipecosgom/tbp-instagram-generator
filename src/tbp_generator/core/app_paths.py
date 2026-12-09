from __future__ import annotations

import os
from pathlib import Path


def user_data_dir(app_name: str = "TheBlackPlanetGenerator") -> Path:
    """Return a writable per-user data directory.

    Windows uses %APPDATA%; other platforms use a conventional user-data path.
    The directory is created on demand.
    """
    override = os.environ.get("TBP_USER_DATA_DIR")
    if override:
        path = Path(override)
    elif os.name == "nt":
        base = Path(os.environ.get("APPDATA") or os.environ.get("LOCALAPPDATA") or Path.home())
        path = base / app_name
    elif sys_platform() == "darwin":
        path = Path.home() / "Library" / "Application Support" / app_name
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
        path = base / app_name
    path.mkdir(parents=True, exist_ok=True)
    return path


def sys_platform() -> str:
    import sys

    return sys.platform
