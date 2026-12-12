"""Path: src/gen_desk/model/source/other/__init__.py

Flexible catch-all models for miscellaneous historical records, ephemera, and untyped items.

Operational Role:
    Exports OtherMiscellaneousRecord domain model.
"""

from __future__ import annotations

from gen_desk.model.source.other.miscellaneous import OtherMiscellaneousRecord

__version__ = "1.0.1+build.1"

__all__ = [
    "OtherMiscellaneousRecord",  # gda.model.source.other.miscellaneous
]
