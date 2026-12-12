"""Path: src/gen_desk/model/source/enumerated/directories/__init__.py

City, business, farmers', and civic/voter directory enumeration records.
"""

from __future__ import annotations

from gen_desk.core.enums.fiscal import ResidentialStatus
from gen_desk.model.source.enumerated.directories.base import (
    DirectoryEntry,
    DirectoryRollRecord,
)

__version__ = "1.0.1+build.1"

__all__ = [
    "DirectoryEntry",  # gda.model.source.enumerated.directories.base
    "DirectoryRollRecord",  # gda.model.source.enumerated.directories.base
    "ResidentialStatus",  # gda.core.enums.fiscal
]
