"""Path: tests/test_gen_desk/test_model/test_source/test_enumerated/conftest.py

Shared pytest fixtures for the gda.model.source.enumerated test suite.

Operational Role:
    Provides enumerated-domain URN fixtures (census sheets, city directories,
    and tax rolls). Inherits valid_audit from tests/test_gda/conftest.py and
    valid_source_id / valid_repo_id from
    tests/test_gda/test_model/test_source/conftest.py with zero shadowing.
"""

from __future__ import annotations

import pytest

from gen_desk.model.atom.urn import CensusUrn, SourceURN

__version__ = "1.0.1+build.1"

__all__ = [
    "valid_census_urn",
    "valid_dir_urn",
    "valid_sheet_urn",
    "valid_tax_urn",
]


@pytest.fixture
def valid_sheet_urn() -> CensusUrn:
    """Return synthetic sheet-level CensusUrn."""
    return CensusUrn("URN:CENSUS:1880:NH_MERRIMACK:ED178_S12A")


@pytest.fixture
def valid_dir_urn() -> SourceURN:
    """Return synthetic directory SourceURN."""
    return SourceURN("URN:SRC:1925:NH_CONCORD:CITY_DIR_P214")


@pytest.fixture
def valid_tax_urn() -> SourceURN:
    """Return synthetic tax SourceURN."""
    return SourceURN("URN:SRC:1807:PA_CUMBERLAND:TAX_HOPEWELL_P14")


@pytest.fixture
def valid_census_urn() -> CensusUrn:
    """Return synthetic CensusUrn."""
    return CensusUrn("URN:CENSUS:1880:NH_MERRIMACK:ED178_S12A")
