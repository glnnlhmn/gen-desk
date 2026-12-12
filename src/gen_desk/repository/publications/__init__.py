"""Path: src/gen_desk/repository/publications/__init__.py

SQLite repositories and in-memory collections for Publications archival source records.
"""

from __future__ import annotations

from gen_desk.repository.publications.collection import (
    NewspaperClipCollection,
    PeriodicalArticleCollection,
    PublicationCollection,
)
from gen_desk.repository.publications.repository import (
    NewspaperClipRepository,
    PeriodicalArticleRepository,
    PublicationRepository,
)

__version__ = "1.0.1+build.1"

__all__ = [
    "NewspaperClipCollection",
    "NewspaperClipRepository",
    "PeriodicalArticleCollection",
    "PeriodicalArticleRepository",
    "PublicationCollection",
    "PublicationRepository",
]
