<!--Path: src/gen_desk/db/README.md-->
# Package Documentation (src/gen_desk/db)

## Architectural Role
Database persistence, schema migration, and entity mapping facade for GDA.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_db/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Subpackages
- **[mapper/](mapper/README.md)**: Public facade and registry for GDA bidirectional SQLite row mappers.
- **[schema/](schema/README.md)**: Schema management facade for GDA persistence layer.

## Module Inventory & Descriptions

| Module          | Version         | Canonical Description                                                               |
| :-------------- | :-------------- | :---------------------------------------------------------------------------------- |
| `exceptions.py` | `1.1.1+build.1` | Database persistence exception hierarchy for the Genealogy Digital Archive.         |
| `session.py`    | `1.1.1+build.1` | SQLite connection lifecycle, atomic transaction management, and WAL-safe utilities. |

## Public Exports & Consumption Contract
Exports: `BaseRowMapper`, `ConnectionTimeoutError`, `ConstraintViolationError`, `DatabaseConnectionError`, `DatabaseError`, `DatabaseOperationalError`, `DatabaseSessionManager`, `DirtyStateError`, `EntityMappingError`, `FactRowMapper`, `FamilyRowMapper`, `IndividualRowMapper`, `LocationRowMapper`, `MIGRATION_REGISTRY`, `Migration`, `OrganizationRowMapper`, `RecordNotFoundError`, `SchemaManager`, `SchemaMigrationError`, `SiteRowMapper`, `TransactionError`, `get_mapper`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 96ff6366673c503c -->
