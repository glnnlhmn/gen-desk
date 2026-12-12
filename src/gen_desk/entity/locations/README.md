<!--Path: src/gen_desk/entity/locations/README.md-->
# Package Documentation (src/gen_desk/entity/locations)

## Architectural Role
Authoritative jurisdiction and location entity management subpackage.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_entity/test_locations/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module          | Version         | Canonical Description                                                                      |
| :-------------- | :-------------- | :----------------------------------------------------------------------------------------- |
| `collection.py` | `1.1.1+build.1` | Authoritative in-memory collection and relational graph manager for location records.      |
| `errors.py`     | `1.1.1+build.1` | Subsystem exception hierarchy for the locations domain entity library.                     |
| `util.py`       | `1.1.1+build.1` | Authoritative jurisdictional hierarchy construction, graveyard lifecycle, and persistence. |
| `validation.py` | `1.1.1+build.1` | Authoritative jurisdictional URN, structural hierarchy, and path validation routines.      |

## Public Exports & Consumption Contract
Exports: `LocationError`, `LocationHierarchyError`, `LocationNotFoundError`, `Locations`, `build_jurisdiction_hierarchy`, `can_tombstone`, `can_undelete`, `clean_string`, `export_file`, `import_file`, `load_from_db`, `save_to_db`, `slugify`, `tombstone_location`, `undelete_location`, `valid_collection_all`, `valid_collection_cycles`, `valid_collection_indexes`, `valid_collection_patterns`, `valid_collection_roots`, `valid_collection_tombstones`, `valid_display_text`, `valid_hierarchy`, `valid_urn`, `validate_urn_tier_sequence`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 1caa2206d5d40890 -->
