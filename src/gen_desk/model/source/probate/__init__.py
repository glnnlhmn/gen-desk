"""Path: src/gen_desk/model/source/probate/__init__.py

Last wills and testaments, codicils, estate inventories, and probate accounting models.

Operational Role:
    Exports ProbateRecord, WillBequest, EstateInventoryRecord, InventoryLineItem,
    and ProbateLedgerEntry domain models.
"""

from __future__ import annotations

from gen_desk.model.source.probate.inventory import (
    EstateInventoryRecord,
    InventoryLineItem,
    ProbateLedgerEntry,
)
from gen_desk.model.source.probate.will import ProbateRecord, WillBequest

__version__ = "1.0.1+build.1"

__all__ = [
    "EstateInventoryRecord",  # gda.model.source.probate.inventory
    "InventoryLineItem",  # gda.model.source.probate.inventory
    "ProbateLedgerEntry",  # gda.model.source.probate.inventory
    "ProbateRecord",  # gda.model.source.probate.will
    "WillBequest",  # gda.model.source.probate.will
]
