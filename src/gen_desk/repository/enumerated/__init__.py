"""Path: src/gen_desk/repository/enumerated/__init__.py

SQLite repositories and in-memory collections for Enumerated archival source records.
"""

from __future__ import annotations

from gen_desk.repository.enumerated.collection import (
    DirectoryRollCollection,
    PopulationScheduleCollection,
    SupplementalScheduleCollection,
    TaxAssessmentCollection,
)
from gen_desk.repository.enumerated.repository import (
    DirectoryRollRepository,
    PopulationScheduleRepository,
    SupplementalScheduleRepository,
    TaxAssessmentRepository,
)

__version__ = "1.0.1+build.1"

__all__ = [
    "DirectoryRollCollection",
    "DirectoryRollRepository",
    "PopulationScheduleCollection",
    "PopulationScheduleRepository",
    "SupplementalScheduleCollection",
    "SupplementalScheduleRepository",
    "TaxAssessmentCollection",
    "TaxAssessmentRepository",
]
