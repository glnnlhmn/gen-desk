"""Path: src/gen_desk/repository/orgs/__init__.py

SQLite repositories and in-memory collections for Organization archival sources.
"""

from __future__ import annotations

from gen_desk.repository.orgs.collection import (
    OrganizationMembershipCollection,
    OrganizationRosterCollection,
)
from gen_desk.repository.orgs.repository import (
    OrganizationMembershipRepository,
    OrganizationRosterRepository,
)

__version__ = "1.0.1+build.1"

__all__ = [
    "OrganizationMembershipCollection",
    "OrganizationMembershipRepository",
    "OrganizationRosterCollection",
    "OrganizationRosterRepository",
]
