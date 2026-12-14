<!--Path: src/gen_desk/repository/cemetery/README.md-->
# Package Documentation (src/gen_desk/repository/cemetery)

## Architectural Role
SQLite repositories and in-memory collections for Cemetery archival source records.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_repository/test_cemetery/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module          | Version         | Canonical Description                                       |
| :-------------- | :-------------- | :---------------------------------------------------------- |
| `collection.py` | `1.1.1+build.1` | In-memory collections for Cemetery archival source records. |
| `repository.py` | `1.1.1+build.1` | SQLite repositories for Cemetery archival source records.   |

## Public Exports & Consumption Contract
Exports: `CemeteryMarkerCollection`, `CemeteryMarkerRepository`, `CemeteryRegistryCollection`, `CemeteryRegistryRepository`.

---
<!-- Generated dynamically by `gd-readme` -->
<!-- gd-readme-hash: 5765ecc51349500f -->
