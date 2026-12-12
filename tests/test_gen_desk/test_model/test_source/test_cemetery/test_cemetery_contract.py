"""Path: tests/test_gen_desk/test_model/test_source/test_cemetery/test_cemetery_contract.py

Public interface and structural contract tests for gda.model.source.cemetery.

Operational Role:
    Locks down __all__ exports, SourceRecord inheritance, frozen dataclass
    immutability, authoritative field sets, record-type class constants, and
    public factory/evolve/serialization signatures across CemeteryMarkerRecord,
    MarkerInterment, CemeteryRegistryRecord, CemeteryPlotEntry, and
    RegistryInterment to prevent accidental breaking interface drift.
"""

from __future__ import annotations

import dataclasses
import inspect
from typing import Any

import pytest
from pydantic import ValidationError

import gen_desk.model.source.cemetery as cem_pkg
from gen_desk.core.enums.sources import SourceRecordType
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.model.base.source import SourceRecord
from gen_desk.model.source.cemetery import (
    CemeteryMarkerRecord,
    CemeteryPlotEntry,
    CemeteryRegistryRecord,
    MarkerInterment,
    RegistryInterment,
)

__version__ = "1.0.1+build.1"

_EXPECTED_EXPORTS: tuple[str, ...] = (
    "CemeteryMarkerRecord",
    "CemeteryPlotEntry",
    "CemeteryRegistryRecord",
    "MarkerInterment",
    "RegistryInterment",
)

_CEMETERY_SOURCE_CLASSES: tuple[type[SourceRecord], ...] = (
    CemeteryMarkerRecord,
    CemeteryRegistryRecord,
)

_CEMETERY_VALUE_CLASSES: tuple[type[Any], ...] = (
    MarkerInterment,
    CemeteryPlotEntry,
    RegistryInterment,
)

_BASE_SOURCE_FIELDS: frozenset[str] = frozenset(
    {
        "source_id",
        "source_urn",
        "record_category",
        "record_type",
        "description",
        "repository_id",
        "audit",
        "media_ids",
        "associated_people",
        "tombstone",
    }
)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Top-level package export surface lock for gda.model.source.cemetery.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_cemetery_package_public_exports() -> None:
    """Verify gda.model.source.cemetery.__all__ matches the exact locked export surface."""
    assert tuple(cem_pkg.__all__) == _EXPECTED_EXPORTS
    for symbol in _EXPECTED_EXPORTS:
        assert hasattr(cem_pkg, symbol)


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Inheritance, frozen/strict config, signatures, fields, and enum bounds.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
@pytest.mark.parametrize("record_cls", _CEMETERY_SOURCE_CLASSES, ids=lambda c: c.__name__)
def test_cemetery_record_inheritance_immutability_and_methods(
    record_cls: type[SourceRecord],
) -> None:
    """Verify SourceRecord inheritance, frozen/strict config, and core methods."""
    cls_name = record_cls.__name__
    assert issubclass(record_cls, SourceRecord)
    assert issubclass(record_cls, IntrospectableMixin)
    assert dataclasses.is_dataclass(record_cls)

    pydantic_cfg: dict[str, Any] = getattr(record_cls, "__pydantic_config__", {})
    assert pydantic_cfg.get("frozen") is True, f"{cls_name} must enforce frozen=True"
    assert pydantic_cfg.get("extra") == "forbid", f"{cls_name} must enforce extra='forbid'"
    assert pydantic_cfg.get("strict") is True, f"{cls_name} must enforce strict=True"

    for method_name in ("create", "evolve", "to_dict", "from_dict", "to_json", "from_json"):
        assert callable(getattr(record_cls, method_name, None))

    create_sig = inspect.signature(record_cls.create)
    for required_param in ("source_id", "source_urn", "description", "repository_id"):
        assert required_param in create_sig.parameters


@pytest.mark.unit
@pytest.mark.integrity
@pytest.mark.parametrize("value_cls", _CEMETERY_VALUE_CLASSES, ids=lambda c: c.__name__)
def test_cemetery_value_object_immutability_and_serialization(
    value_cls: type[Any],
) -> None:
    """Verify frozen/strict config and serialization quartet on cemetery value objects."""
    assert issubclass(value_cls, IntrospectableMixin)
    assert dataclasses.is_dataclass(value_cls)
    pydantic_cfg: dict[str, Any] = getattr(value_cls, "__pydantic_config__", {})
    assert pydantic_cfg.get("frozen") is True
    assert pydantic_cfg.get("extra") == "forbid"
    assert pydantic_cfg.get("strict") is True

    with pytest.raises(ValidationError):
        value_cls(__unexpected_extra_probe__="bad")

    for method_name in ("create", "to_dict", "from_dict", "to_json", "from_json"):
        assert callable(getattr(value_cls, method_name, None))


@pytest.mark.unit
@pytest.mark.integrity
def test_cemetery_marker_field_and_enum_contract() -> None:
    """Lock down CemeteryMarkerRecord and MarkerInterment fields and record types."""
    interment_fields = {f.name for f in dataclasses.fields(MarkerInterment)}
    assert interment_fields == {
        "inscribed_name",
        "individual_id",
        "birth_date",
        "death_date",
        "age_at_death",
        "relationship_inscribed",
    }

    rec_fields = {f.name for f in dataclasses.fields(CemeteryMarkerRecord)}
    expected_rec_fields = _BASE_SOURCE_FIELDS | {
        "cemetery_name_raw",
        "interments",
        "cemetery_site_id",
        "location_id",
        "plot_location",
        "findagrave_id",
        "billiongraves_id",
        "cemetery_grave_id",
        "marker_type",
        "material",
        "carver",
        "physical_condition",
        "inscription_verbatim",
        "survey_date",
    }
    assert rec_fields == expected_rec_fields
    assert CemeteryMarkerRecord.ALLOWED_RECORD_TYPES == frozenset(
        {
            SourceRecordType.CEMETERY_MARKER,
            SourceRecordType.HEADSTONE,
            SourceRecordType.FOOTSTONE,
            SourceRecordType.FAMILY_MONUMENT,
            SourceRecordType.MEMORIAL_PLAQUE,
            SourceRecordType.MAUSOLEUM_CRYPT,
        }
    )


@pytest.mark.unit
@pytest.mark.integrity
def test_cemetery_registry_field_and_enum_contract() -> None:
    """Lock down CemeteryRegistryRecord, CemeteryPlotEntry, and RegistryInterment fields."""
    interment_fields = {f.name for f in dataclasses.fields(RegistryInterment)}
    assert interment_fields == {
        "inscribed_name",
        "individual_id",
        "birth_year",
        "death_year",
        "age_inscribed",
        "relationship_text",
    }

    plot_fields = {f.name for f in dataclasses.fields(CemeteryPlotEntry)}
    assert plot_fields == {
        "plot_locator",
        "interments",
        "marker_urn",
        "marker_source_id",
        "condition",
    }

    rec_fields = {f.name for f in dataclasses.fields(CemeteryRegistryRecord)}
    expected_rec_fields = _BASE_SOURCE_FIELDS | {
        "cemetery_site_id",
        "cemetery_name_raw",
        "plots",
        "location_id",
        "sexton_or_custodian",
        "survey_date",
    }
    assert rec_fields == expected_rec_fields
    assert CemeteryRegistryRecord.ALLOWED_RECORD_TYPES == frozenset(
        {
            SourceRecordType.REGISTER_ENTRY,
            SourceRecordType.CEMETERY_MARKER,
            SourceRecordType.MISCELLANEOUS,
        }
    )
