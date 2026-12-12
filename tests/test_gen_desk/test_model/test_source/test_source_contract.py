"""Path: tests/test_gen_desk/test_model/test_source/test_source_contract.py

Authoritative public interface and contract verification suite for gda.model.source.

Operational Role:
    Freezes and validates the 12-subpackage topology of gda.model.source,
    strict alphabetical __all__ sorting across gda.model.source and all 12
    domain subpackages, IntrospectableMixin inheritance, frozen/strict
    Pydantic dataclass configuration, SourceRecord.evolve() and read-only
    source_id contracts, pytest Test* collection safety, canonical URN
    fixture validity, and zero upward or legacy dependency leaks.
"""

from __future__ import annotations

import ast
import dataclasses
import inspect
import pkgutil
from collections.abc import Callable
from enum import Enum
from pathlib import Path
from typing import Any

import pytest

import gen_desk.model.source as source_pkg
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.model.atom.urn import (
    ArchivalURN,
    CemeteryPlotUrn,
    CensusUrn,
    MilitaryDraftUrn,
    SourceURN,
    VitalCertificateUrn,
)
from gen_desk.model.base.source import SourceRecord

__version__ = "1.0.1+build.1"

_EXPECTED_SUBPACKAGES = {
    "cemetery",
    "education",
    "enumerated",
    "immigration",
    "land",
    "manuscripts",
    "military",
    "orgs",
    "other",
    "probate",
    "publications",
    "vital",
}

_FORBIDDEN_IMPORTS = (
    "gen_desk.enums",
    "gen_desk.util.enums",
    "gen_desk.model.xref",
    "gen_desk.entity",
    "gen_desk.manager",
    "gen_desk.db",
    "gen_desk.engine",
    "cli",
)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Top-level 12-subpackage topology and sorted facade export surface.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_source_package_subpackage_topology_and_sorted_exports() -> None:
    """Verify gda.model.source contains the exact 12 domain subpackages and sorted __all__."""
    discovered = {m.name for m in pkgutil.iter_modules(source_pkg.__path__) if m.ispkg}
    assert discovered == _EXPECTED_SUBPACKAGES

    assert source_pkg.__all__ == sorted(source_pkg.__all__)
    assert len(source_pkg.__all__) == 103

    for symbol in source_pkg.__all__:
        assert hasattr(source_pkg, symbol), f"Missing symbol in gda.model.source: {symbol}"


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Subpackage exports, frozen/strict dataclasses, evolve() contract,
# pytest collection safety, canonical URN fixtures, and tier boundaries.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_all_source_subpackages_declare_sorted_all_and_version() -> None:
    """Verify every domain subpackage under gda.model.source declares sorted __all__ and __version__."""
    for subpkg_name in sorted(_EXPECTED_SUBPACKAGES):
        subpkg = getattr(source_pkg, subpkg_name)
        assert hasattr(subpkg, "__all__"), f"gen_desk.model.source.{subpkg_name} missing __all__"
        assert subpkg.__all__ == sorted(subpkg.__all__), (
            f"gen_desk.model.source.{subpkg_name}.__all__ is not sorted alphabetically"
        )
        assert hasattr(subpkg, "__version__")
        assert "+build." in subpkg.__version__


@pytest.mark.unit
@pytest.mark.integrity
def test_all_source_exported_dataclasses_enforce_frozen_strict_and_introspectable() -> None:
    """Verify every exported source dataclass enforces frozen, extra='forbid', strict, and IntrospectableMixin."""
    exported_classes: list[type[Any]] = [
        getattr(source_pkg, name)
        for name in source_pkg.__all__
        if inspect.isclass(getattr(source_pkg, name))
        and not issubclass(getattr(source_pkg, name), Enum)
    ]
    assert len(exported_classes) == 91

    for cls in exported_classes:
        cls_name = cls.__name__
        assert issubclass(cls, IntrospectableMixin), f"{cls_name} must inherit IntrospectableMixin"
        assert dataclasses.is_dataclass(cls), f"{cls_name} must be a dataclass"
        pydantic_cfg: dict[str, Any] = getattr(cls, "__pydantic_config__", {})
        assert pydantic_cfg.get("frozen") is True, f"{cls_name} must be frozen=True"
        assert pydantic_cfg.get("extra") == "forbid", f"{cls_name} must enforce extra='forbid'"
        assert pydantic_cfg.get("strict") is True, f"{cls_name} must enforce strict=True"


@pytest.mark.unit
@pytest.mark.integrity
def test_all_source_records_expose_evolve_and_protect_source_id(
    make_birth_record: Callable[..., Any],
    make_cemetery_marker_record: Callable[..., Any],
) -> None:
    """Verify every exported SourceRecord subclass exposes evolve() and blocks source_id mutation."""
    record_classes = [
        getattr(source_pkg, name)
        for name in source_pkg.__all__
        if inspect.isclass(getattr(source_pkg, name))
        and issubclass(getattr(source_pkg, name), SourceRecord)
    ]
    assert len(record_classes) >= 32

    for cls in record_classes:
        assert callable(getattr(cls, "evolve", None)), f"{cls.__name__} missing evolve()"
        assert "source_id" in cls._IMMUTABLE_FIELDS

    # Verify runtime evolve() and read-only guard on shared cross-tier builders.
    for record in (make_birth_record(), make_cemetery_marker_record()):
        evolved = record.evolve(description="Revised archival description")
        assert evolved is not record
        assert evolved.description == "Revised archival description"
        with pytest.raises(ModelFormatError, match="Cannot mutate read-only field 'source_id'"):
            record.evolve(source_id=record.source_id)


@pytest.mark.unit
@pytest.mark.integrity
def test_source_exports_avoid_pytest_collection_prefix_collisions() -> None:
    """Verify no exported source class starts with 'Test' unless __test__ is explicitly False."""
    for name in source_pkg.__all__:
        obj = getattr(source_pkg, name)
        if inspect.isclass(obj) and name.startswith("Test"):
            assert getattr(obj, "__test__", True) is False, (
                f"{name} starts with 'Test' and must set __test__ = False for pytest safety"
            )


@pytest.mark.unit
@pytest.mark.integrity
def test_source_conftest_canonical_urn_fixtures_are_valid(
    canonical_source_urn: SourceURN,
    canonical_vital_birth_urn: VitalCertificateUrn,
    canonical_cemetery_plot_urn: CemeteryPlotUrn,
    canonical_census_urn: CensusUrn,
    canonical_military_draft_urn: MilitaryDraftUrn,
) -> None:
    """Verify all shared test_source/conftest.py URN fixtures resolve cleanly via ArchivalURN.parse()."""
    for urn in (
        canonical_source_urn,
        canonical_vital_birth_urn,
        canonical_cemetery_plot_urn,
        canonical_census_urn,
        canonical_military_draft_urn,
    ):
        assert ArchivalURN.parse(urn.value) == urn


@pytest.mark.unit
@pytest.mark.integrity
def test_source_package_has_zero_upward_or_legacy_imports() -> None:
    """Verify gda.model.source never imports legacy gda.enums, gda.util.enums, or upward packages."""
    pkg_dir = Path(inspect.getfile(source_pkg)).parent
    for py_path in pkg_dir.rglob("*.py"):
        tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith(_FORBIDDEN_IMPORTS), (
                        f"Forbidden import in {py_path}: '{alias.name}'"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module is not None:
                assert not node.module.startswith(_FORBIDDEN_IMPORTS), (
                    f"Forbidden import in {py_path}: '{node.module}'"
                )
