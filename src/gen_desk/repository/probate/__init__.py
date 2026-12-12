"""Path: src/gen_desk/repository/probate/__init__.py

SQLite repositories and in-memory collections for Probate archival source records.
"""

from __future__ import annotations

from gen_desk.repository.probate.collection import (
    EstateInventoryCollection,
    ProbateCollection,
)
from gen_desk.repository.probate.repository import (
    EstateInventoryRepository,
    ProbateRepository,
)

__version__ = "1.0.1+build.1"

__all__ = [
    "EstateInventoryCollection",
    "EstateInventoryRepository",
    "ProbateCollection",
    "ProbateRepository",
]
