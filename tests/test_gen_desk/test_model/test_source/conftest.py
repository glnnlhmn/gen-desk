"""Path: tests/test_gen_desk/test_model/test_source/conftest.py

Shared pytest fixtures and canonical constants for gda.model.source test suites.

Operational Role:
    Centralizes canonical SourceRecord UUID constants, URN fixtures, shared
    tombstone and associated-person fixtures, and single-source compatibility
    aliases (valid_source_id, valid_repo_id) delegating to
    tests/test_gda/test_model/conftest.py to eliminate sibling conftest.py
    duplication and parent-child fixture shadowing across all 12 source domains.
"""

from __future__ import annotations

import pytest
from tests.test_gen_desk.test_model.conftest import (
    SAMPLE_MEDIA_UUID_1,
    SAMPLE_MEDIA_UUID_2,
    SAMPLE_SOURCE_UUID_1,
    SAMPLE_SOURCE_UUID_2,
)

from gen_desk.core.enums.core import AssociatedRole
from gen_desk.model.atom.id import IndividualID, RepositoryID, SourceID
from gen_desk.model.atom.urn import (
    CemeteryPlotUrn,
    CensusUrn,
    MilitaryDraftUrn,
    SourceURN,
    VitalCertificateUrn,
)
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.tombstone import Tombstone

__version__ = "1.0.1+build.1"

SAMPLE_PARENT_SOURCE_UUID = "44444444-4444-4444-8444-444444444444"

__all__ = [
    "SAMPLE_MEDIA_UUID_1",
    "SAMPLE_MEDIA_UUID_2",
    "SAMPLE_PARENT_SOURCE_UUID",
    "SAMPLE_SOURCE_UUID_1",
    "SAMPLE_SOURCE_UUID_2",
    "canonical_cemetery_plot_urn",
    "canonical_census_urn",
    "canonical_military_draft_urn",
    "canonical_source_urn",
    "canonical_vital_birth_urn",
    "sample_source_associated_person",
    "sample_source_tombstone",
    "valid_repo_id",
    "valid_source_id",
]


@pytest.fixture(scope="session")
def valid_source_id(golden_source_id: SourceID) -> SourceID:
    """Delegate to golden_source_id from test_model/conftest.py without sibling duplication."""
    return golden_source_id


@pytest.fixture
def valid_repo_id(sample_repository_id: RepositoryID) -> RepositoryID:
    """Delegate to sample_repository_id from test_model/conftest.py without sibling duplication."""
    return sample_repository_id


@pytest.fixture(scope="session")
def canonical_source_urn() -> SourceURN:
    """Return canonical SourceURN fixture for general documentary records."""
    return SourceURN("URN:SRC:1900:NH_MERRIMACK:DOC_000101")


@pytest.fixture(scope="session")
def canonical_vital_birth_urn() -> VitalCertificateUrn:
    """Return canonical VitalCertificateUrn fixture for birth records."""
    return VitalCertificateUrn("URN:VITAL:BIRTH:1880:NH_CONCORD:CERT_00101")


@pytest.fixture(scope="session")
def canonical_cemetery_plot_urn() -> CemeteryPlotUrn:
    """Return canonical CemeteryPlotUrn fixture for cemetery records."""
    return CemeteryPlotUrn("URN:CEM:NH_BLOSSOM_HILL:SEC_A_LOT_12_G1")


@pytest.fixture(scope="session")
def canonical_census_urn() -> CensusUrn:
    """Return canonical CensusUrn fixture for enumerated census schedules."""
    return CensusUrn("URN:CENSUS:1920:NH_MERRIMACK:ED12_S04B_L02")


@pytest.fixture(scope="session")
def canonical_military_draft_urn() -> MilitaryDraftUrn:
    """Return canonical MilitaryDraftUrn fixture for military draft cards."""
    return MilitaryDraftUrn("URN:DRAFT:1917:NH_MERRIMACK:CARD_001")


@pytest.fixture
def sample_source_tombstone(golden_audit: AuditStamp) -> Tombstone[SourceID]:
    """Return a canonical deprecated Tombstone[SourceID] superseded by SAMPLE_SOURCE_UUID_2."""
    return Tombstone[SourceID](
        is_deprecated=True,
        deprecated_at=golden_audit.updated_at,
        superseded_by=SourceID(SAMPLE_SOURCE_UUID_2),
    )


@pytest.fixture
def sample_source_associated_person() -> AssociatedIndividual:
    """Return a canonical AssociatedIndividual fixture for documentary source tests."""
    return AssociatedIndividual(
        individual_id=IndividualID("IND-000001"),
        name_raw="George W. Abbott",
        role=AssociatedRole.PRIMARY,
    )
