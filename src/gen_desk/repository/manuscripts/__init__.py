"""Path: src/gen_desk/repository/manuscripts/__init__.py

SQLite repositories and in-memory collections for Manuscripts archival sources.
"""

from __future__ import annotations

from gen_desk.repository.manuscripts.collection import (
    FamilyBibleCollection,
    NarrativeManuscriptCollection,
)
from gen_desk.repository.manuscripts.repository import (
    FamilyBibleRepository,
    NarrativeManuscriptRepository,
)

__version__ = "1.0.1+build.1"

__all__ = [
    "FamilyBibleCollection",
    "FamilyBibleRepository",
    "NarrativeManuscriptCollection",
    "NarrativeManuscriptRepository",
]
