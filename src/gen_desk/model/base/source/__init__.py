"""Path: src/gen_desk/model/base/source/__init__.py

Foundational documentary source citations, metadata headers, and base record models.

Operational Role:
    Unified package facade exporting SourceReference, RecordMetadata, and
    SourceRecord.
"""

from __future__ import annotations

from gen_desk.model.base.source.metadata import RecordMetadata
from gen_desk.model.base.source.record import SourceRecord
from gen_desk.model.base.source.reference import SourceReference

__version__ = "1.0.1+build.1"

__all__ = [
    "RecordMetadata",
    "SourceRecord",
    "SourceReference",
]
