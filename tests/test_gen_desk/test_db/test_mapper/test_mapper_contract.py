"""Path: tests/test_gen_desk/test_db/test_mapper/test_mapper_contract.py

Interface contract and registry verification test suite for gda.db.mapper (__init__.py).

Operational Role:
    1:1 verification suite for src/gda/db/mapper/__init__.py. Validates __all__
    exports, alphabetical sorting, get_mapper() dispatching across all 43+
    registered entity, archival source, polymorphic subclass, and cross-reference
    model classes (GAP-04), and EntityMappingError on unknown classes.
"""

from __future__ import annotations

import pytest

import gen_desk.db.mapper as mapper_pkg
from gen_desk.db.exceptions import EntityMappingError
from gen_desk.db.mapper import (
    BaseRowMapper,
    FactRowMapper,
    FamilyRowMapper,
    IndividualRowMapper,
    LocationRowMapper,
    OrganizationRowMapper,
    SiteRowMapper,
    get_mapper,
)
from gen_desk.model.entity.fact import Fact
from gen_desk.model.entity.family import Family
from gen_desk.model.entity.individual import Individual
from gen_desk.model.entity.location import Location
from gen_desk.model.entity.organization import Organization
from gen_desk.model.entity.site import Site

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest and core entity registry dispatch smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_mapper_package_dunder_all_and_core_registry_contract() -> None:
    """Verify gda.db.mapper.__all__ is sorted and get_mapper resolves all 6 core entities."""
    assert mapper_pkg.__all__ == sorted(mapper_pkg.__all__)
    for symbol in mapper_pkg.__all__:
        assert hasattr(mapper_pkg, symbol), f"Missing exported symbol: {symbol}"

    assert isinstance(get_mapper(Location), LocationRowMapper)
    assert isinstance(get_mapper(Site), SiteRowMapper)
    assert isinstance(get_mapper(Organization), OrganizationRowMapper)
    assert isinstance(get_mapper(Individual), IndividualRowMapper)
    assert isinstance(get_mapper(Family), FamilyRowMapper)
    assert isinstance(get_mapper(Fact), FactRowMapper)


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Full 43-mapper and polymorphic subclass registry coverage (GAP-04).
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_get_mapper_resolves_all_registered_entity_source_and_xref_models() -> None:
    """Verify every registered model class and polymorphic subclass resolves via get_mapper()."""
    assert len(mapper_pkg._ALL_MAPPER_INSTANCES) == 47
    assert len(mapper_pkg._MAPPER_REGISTRY) >= len(mapper_pkg._ALL_MAPPER_INSTANCES)

    for model_cls, expected_mapper in mapper_pkg._MAPPER_REGISTRY.items():
        resolved = get_mapper(model_cls)
        assert resolved is expected_mapper
        assert isinstance(resolved, BaseRowMapper)


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Unregistered model class error guard.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_get_mapper_unregistered_class_raises_entity_mapping_error() -> None:
    """Verify get_mapper raises EntityMappingError when given an unregistered class."""

    class UnregisteredEntity:
        pass

    with pytest.raises(EntityMappingError, match="No registered row mapper"):
        get_mapper(UnregisteredEntity)
