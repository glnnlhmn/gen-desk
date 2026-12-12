<!--Path: src/gen_desk/entity/organizations/README.md-->
# Package Documentation (src/gen_desk/entity/organizations)

## Architectural Role
Authoritative voluntary association and institutional organization entity management subpackage.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_entity/test_organizations/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module          | Version         | Canonical Description                                                                        |
| :-------------- | :-------------- | :------------------------------------------------------------------------------------------- |
| `collection.py` | `1.1.1+build.1` | Authoritative in-memory collection and relational lookup manager for organization records.   |
| `errors.py`     | `1.1.1+build.1` | Domain-specific exception hierarchy for organization entity management.                      |
| `util.py`       | `1.1.1+build.1` | Organization persistence, graveyard lifecycle operations, and serialization routines.        |
| `validation.py` | `1.1.1+build.1` | Authoritative organization validation, URN pattern verification, and relational diagnostics. |

## Public Exports & Consumption Contract
Exports: `OrganizationError`, `OrganizationHierarchyError`, `OrganizationNotFoundError`, `OrganizationValidationError`, `Organizations`, `can_tombstone`, `can_undelete`, `export_file`, `import_file`, `load_from_db`, `save_to_db`, `tombstone_organization`, `undelete_organization`, `valid_collection_all`, `valid_collection_hierarchy`, `valid_collection_indexes`, `valid_collection_references`, `valid_collection_tombstones`, `valid_organization`, `valid_urn`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: d508cf275149524e -->
