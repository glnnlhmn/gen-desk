"""Path: tests/test_gen_desk/test_model/test_source/test_military/conftest.py

Shared pytest fixtures for the gda.model.source.military test suite.

Operational Role:
    Provides military-domain URN and identifier fixtures (awards, casualties,
    drafts, pensions, and service records). Inherits valid_audit from
    tests/test_gda/conftest.py and valid_source_id / valid_repo_id from
    tests/test_gda/test_model/test_source/conftest.py with zero shadowing.
"""

from __future__ import annotations

import pytest

from gen_desk.model.atom.id import DraftRecordID, ServiceRecordID
from gen_desk.model.atom.urn import MilitaryDraftUrn, SourceURN

__version__ = "1.0.1+build.1"

__all__ = [
    "valid_award_urn",
    "valid_bounty_urn",
    "valid_casualty_urn",
    "valid_draft_record_id",
    "valid_draft_urn",
    "valid_pension_urn",
    "valid_service_record_id",
    "valid_service_urn",
]


@pytest.fixture
def valid_award_urn() -> SourceURN:
    """Return synthetic military award SourceURN."""
    return SourceURN("URN:SRC:1945:WAR_DEPT:GO_112_AWD")


@pytest.fixture
def valid_casualty_urn() -> SourceURN:
    """Return synthetic military casualty SourceURN."""
    return SourceURN("URN:SRC:1945:VA:NAT_CEM_BURIAL_102")


@pytest.fixture
def valid_draft_urn() -> MilitaryDraftUrn:
    """Return synthetic MilitaryDraftUrn for Civil War enrollment."""
    return MilitaryDraftUrn("URN:DRAFT:1863:NH_DIST2:ROLL_001")


@pytest.fixture
def valid_draft_record_id(sample_draft_record_id: DraftRecordID) -> DraftRecordID:
    """Delegate to sample_draft_record_id from test_model/conftest.py."""
    return sample_draft_record_id


@pytest.fixture
def valid_bounty_urn() -> SourceURN:
    """Return synthetic bounty land warrant SourceURN."""
    return SourceURN("URN:SRC:1855:GLO:BLW_10492")


@pytest.fixture
def valid_pension_urn() -> SourceURN:
    """Return synthetic military pension SourceURN."""
    return SourceURN("URN:SRC:1890:US_PENSION:CW_VET_9012")


@pytest.fixture
def valid_service_urn() -> SourceURN:
    """Return synthetic military service SourceURN."""
    return SourceURN("URN:SRC:1862:NH_MUSTER:VOL1_P102")


@pytest.fixture
def valid_service_record_id() -> ServiceRecordID:
    """Return synthetic ServiceRecordID."""
    return ServiceRecordID("a1a646d3-9c61-4a70-8b14-c48c8b417c8a")
