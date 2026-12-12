"""Path: src/gen_desk/model/base/name/__init__.py

Onomastic domain composites for personal names and historical entity appellations.

Operational Role:
    Unified package facade exporting NameLifecycleMixin, NameBase, NamePerson,
    HistoricVariant, NameThing, HistoricNameType, and backward-compatible
    aliases CanonicalName and HistoricalName.
"""

from __future__ import annotations

from gen_desk.core.enums.vital import HistoricNameType
from gen_desk.model.base.name._helpers import NameLifecycleMixin
from gen_desk.model.base.name.person import NameBase, NamePerson
from gen_desk.model.base.name.thing import HistoricVariant, NameThing

__version__ = "1.0.1+build.1"

__all__ = [
    "CanonicalName",
    "HistoricNameType",
    "HistoricVariant",
    "HistoricalName",
    "NameBase",
    "NameLifecycleMixin",
    "NamePerson",
    "NameThing",
]

# Backward-compatible aliases
CanonicalName = NamePerson
HistoricalName = NameThing
