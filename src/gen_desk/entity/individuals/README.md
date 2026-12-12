<!--Path: src/gen_desk/entity/individuals/README.md-->
# Package Documentation (src/gen_desk/entity/individuals)

## Architectural Role
Authoritative individual persona entity management subpackage.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_entity/test_individuals/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module          | Version         | Canonical Description                                                               |
| :-------------- | :-------------- | :---------------------------------------------------------------------------------- |
| `collection.py` | `1.1.1+build.1` | Authoritative in-memory collection and relational lookup manager for individuals.   |
| `errors.py`     | `1.1.1+build.1` | Domain-specific exception hierarchy for individual persona entity management.       |
| `util.py`       | `1.1.1+build.1` | Individual persistence, graveyard lifecycle operations, and serialization routines. |
| `validation.py` | `1.1.1+build.1` | Authoritative individual validation, URN verification, and relational diagnostics.  |

## Public Exports & Consumption Contract
Exports: `IndividualError`, `IndividualNotFoundError`, `IndividualValidationError`, `Individuals`, `can_tombstone`, `can_undelete`, `export_file`, `import_file`, `load_from_db`, `save_to_db`, `tombstone_individual`, `undelete_individual`, `valid_collection_all`, `valid_collection_indexes`, `valid_collection_references`, `valid_collection_tombstones`, `valid_individual`, `valid_urn`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: c6c11e10482c10bf -->
