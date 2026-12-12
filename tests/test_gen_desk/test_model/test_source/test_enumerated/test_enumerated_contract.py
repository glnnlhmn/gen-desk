"""Path: tests/test_gen_desk/test_model/test_source/test_enumerated/test_enumerated_contract.py

Package topology and public export contract verification for gda.model.source.enumerated.

Operational Role:
    Verifies __all__ alphabetical ordering, public attribute availability,
    SourceRecord and IntrospectableMixin inheritance, frozen/strict Pydantic
    dataclass configuration, and evolve()/serialization method signatures
    across all 36 schedule, roll, entry, and property classes.
"""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

import gen_desk.model.source.enumerated as ge_model
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.model.base.source import SourceRecord

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Top-level sorted __all__ export surface lock for enumerated package.
# ==============================================================================


@pytest.mark.smoke
@pytest.mark.integrity
@pytest.mark.unit
def test_enumerated_package_exports_and_sorting() -> None:
    """Verify gda.model.source.enumerated.__all__ is sorted and all attributes resolve."""
    assert ge_model.__all__ == sorted(ge_model.__all__)
    assert len(ge_model.__all__) == 38
    for symbol_name in ge_model.__all__:
        assert hasattr(ge_model, symbol_name), f"Missing exported symbol: {symbol_name}"


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Inheritance, frozen/strict Pydantic config, and method contracts.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_enumerated_records_and_entries_inheritance_and_config() -> None:
    """Verify every schedule/roll and entry/property enforces frozen, strict, and serde contracts."""
    record_classes: list[type[Any]] = [
        getattr(ge_model, name)
        for name in ge_model.__all__
        if name.endswith("Record") or name.startswith("PopulationSchedule")
    ]
    assert len(record_classes) == 19
    for cls in record_classes:
        cls_name = cls.__name__
        assert issubclass(cls, SourceRecord), f"{cls_name} must extend SourceRecord"
        assert dataclasses.is_dataclass(cls)
        cfg: dict[str, Any] = getattr(cls, "__pydantic_config__", {})
        assert cfg.get("frozen") is True, f"{cls_name} must enforce frozen=True"
        assert cfg.get("extra") == "forbid", f"{cls_name} must enforce extra='forbid'"
        assert cfg.get("strict") is True, f"{cls_name} must enforce strict=True"
        for method in ("evolve", "to_dict", "from_dict", "to_json", "from_json"):
            assert callable(getattr(cls, method, None)), f"{cls_name} missing {method}()"

    entry_classes: list[type[Any]] = [
        getattr(ge_model, name) for name in ge_model.__all__ if name.endswith(("Entry", "Property"))
    ]
    assert len(entry_classes) == 17
    for cls in entry_classes:
        cls_name = cls.__name__
        assert issubclass(cls, IntrospectableMixin), f"{cls_name} must extend IntrospectableMixin"
        assert dataclasses.is_dataclass(cls)
        cfg = getattr(cls, "__pydantic_config__", {})
        assert cfg.get("frozen") is True, f"{cls_name} must enforce frozen=True"
        assert cfg.get("extra") == "forbid", f"{cls_name} must enforce extra='forbid'"
        assert cfg.get("strict") is True, f"{cls_name} must enforce strict=True"
        for method in ("to_dict", "from_dict", "to_json", "from_json"):
            assert callable(getattr(cls, method, None)), f"{cls_name} missing {method}()"
