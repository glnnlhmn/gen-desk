"""Path: src/gen_desk/repository/immigration/__init__.py

SQLite repositories and in-memory collections for Immigration archival source records.
"""

from __future__ import annotations

from gen_desk.repository.immigration.collection import (
    ImmigrationManifestCollection,
    NaturalizationCollection,
)
from gen_desk.repository.immigration.repository import (
    ImmigrationManifestRepository,
    NaturalizationRepository,
)

__version__ = "1.0.1+build.1"

__all__ = [
    "ImmigrationManifestCollection",
    "ImmigrationManifestRepository",
    "NaturalizationCollection",
    "NaturalizationRepository",
]
