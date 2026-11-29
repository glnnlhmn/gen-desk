"""Path: src/gda/model/base/source/__init__.py

Foundational documentary source citations, metadata headers, and base record models.

Operational Role:
    Unified package facade exporting SourceReference, RecordMetadata, and
    SourceRecord.
"""

from __future__ import annotations

from gda.model.base.source.metadata import RecordMetadata
from gda.model.base.source.record import SourceRecord
from gda.model.base.source.reference import SourceReference

__version__ = "1.0.0+build.2"

__all__ = [
    "RecordMetadata",
    "SourceRecord",
    "SourceReference",
]
