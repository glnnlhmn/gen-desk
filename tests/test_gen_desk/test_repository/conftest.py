"""Path: tests/test_gen_desk/test_repository/conftest.py

Shared pytest fixtures for the gda.repository verification suite.

Operational Role:
    Provides canonical AtomID and AuditStamp fixtures for repository and
    collection test modules while inheriting seeded_session and valid_audit
    directly from tests/test_gda/conftest.py without duplication.
"""

from __future__ import annotations

import pytest

from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import (
    IndividualID,
    LocationID,
    OrganizationID,
    RepositoryID,
)
from gen_desk.model.base.audit import AuditStamp

__version__ = "1.0.1+build.1"

__all__ = [
    "golden_audit",
    "sample_individual_id",
    "sample_location_id",
    "sample_organization_id",
    "valid_repo_id",
]


@pytest.fixture
def golden_audit() -> AuditStamp:
    """Return a deterministic AuditStamp fixture for repository tests."""
    ts = IsoTimestamp("2026-01-01T00:00:00Z")
    return AuditStamp(created_at=ts, updated_at=ts)


@pytest.fixture
def valid_repo_id() -> RepositoryID:
    """Return canonical RepositoryID('REP-000001')."""
    return RepositoryID("REP-000001")


@pytest.fixture
def sample_individual_id() -> IndividualID:
    """Return canonical IndividualID('IND-000001')."""
    return IndividualID("IND-000001")


@pytest.fixture
def sample_location_id() -> LocationID:
    """Return canonical LocationID('LOC-000001')."""
    return LocationID("LOC-000001")


@pytest.fixture
def sample_organization_id() -> OrganizationID:
    """Return canonical OrganizationID('ORG-000001')."""
    return OrganizationID("ORG-000001")
