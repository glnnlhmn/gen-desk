"""Path: src/gen_desk/repository/other/__init__.py

SQLite repository and in-memory collection for Other Miscellaneous archival sources.
"""

from __future__ import annotations

from gen_desk.repository.other.collection import OtherMiscellaneousCollection
from gen_desk.repository.other.repository import OtherMiscellaneousRepository

__version__ = "1.0.1+build.1"

__all__ = [
    "OtherMiscellaneousCollection",
    "OtherMiscellaneousRepository",
]
