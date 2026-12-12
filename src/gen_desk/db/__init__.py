"""Path: src/gen_desk/db/__init__.py

Database persistence, schema migration, and entity mapping facade for GDA.

Operational Role:
    Exposes the canonical public API for the gda.db package, including
    DatabaseSessionManager, SchemaManager, MIGRATION_REGISTRY, all 6 core
    entity RowMappers, get_mapper, and the complete DatabaseError exception
    hierarchy.
"""

from __future__ import annotations

from gen_desk.db.exceptions import (
    ConnectionTimeoutError,
    ConstraintViolationError,
    DatabaseConnectionError,
    DatabaseError,
    DatabaseOperationalError,
    DirtyStateError,
    EntityMappingError,
    RecordNotFoundError,
    SchemaMigrationError,
    TransactionError,
)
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
from gen_desk.db.schema import MIGRATION_REGISTRY, Migration, SchemaManager
from gen_desk.db.session import DatabaseSessionManager

__version__ = "1.0.1+build.1"

__all__ = [
    "BaseRowMapper",
    "ConnectionTimeoutError",
    "ConstraintViolationError",
    "DatabaseConnectionError",
    "DatabaseError",
    "DatabaseOperationalError",
    "DatabaseSessionManager",
    "DirtyStateError",
    "EntityMappingError",
    "FactRowMapper",
    "FamilyRowMapper",
    "IndividualRowMapper",
    "LocationRowMapper",
    "MIGRATION_REGISTRY",
    "Migration",
    "OrganizationRowMapper",
    "RecordNotFoundError",
    "SchemaManager",
    "SchemaMigrationError",
    "SiteRowMapper",
    "TransactionError",
    "get_mapper",
]
