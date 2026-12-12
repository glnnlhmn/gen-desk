"""Path: src/gen_desk/repository/cemetery/__init__.py

SQLite repositories and in-memory collections for Cemetery archival source records.
"""

from __future__ import annotations

from gen_desk.repository.cemetery.collection import (
    CemeteryMarkerCollection,
    CemeteryRegistryCollection,
)
from gen_desk.repository.cemetery.repository import (
    CemeteryMarkerRepository,
    CemeteryRegistryRepository,
)

__version__ = "1.0.1+build.1"

__all__ = [
    "CemeteryMarkerCollection",
    "CemeteryMarkerRepository",
    "CemeteryRegistryCollection",
    "CemeteryRegistryRepository",
]
