"""Path: src/gen_desk/repository/education/__init__.py

SQLite repository and in-memory collection for Education archival source records.
"""

from __future__ import annotations

from gen_desk.repository.education.collection import AcademicCredentialCollection
from gen_desk.repository.education.repository import AcademicCredentialRepository

__version__ = "1.0.1+build.1"

__all__ = [
    "AcademicCredentialCollection",
    "AcademicCredentialRepository",
]
