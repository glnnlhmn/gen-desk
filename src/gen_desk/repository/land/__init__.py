"""Path: src/gen_desk/repository/land/__init__.py

SQLite repositories and in-memory collections for Land archival source records.
"""

from __future__ import annotations

from gen_desk.repository.land.collection import (
    LandDeedCollection,
    LandGrantCollection,
)
from gen_desk.repository.land.repository import (
    LandDeedRepository,
    LandGrantRepository,
)

__version__ = "1.0.1+build.1"

__all__ = [
    "LandDeedCollection",
    "LandDeedRepository",
    "LandGrantCollection",
    "LandGrantRepository",
]
