<!--Path: src/gen_desk/repository/vital/README.md-->
# Package Documentation (src/gen_desk/repository/vital)

## Architectural Role
SQLite repositories and in-memory collections for Vital archival source records.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_repository/test_vital/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module          | Version         | Canonical Description                                    |
| :-------------- | :-------------- | :------------------------------------------------------- |
| `collection.py` | `1.1.1+build.1` | In-memory collections for Vital archival source records. |
| `repository.py` | `1.1.1+build.1` | SQLite repositories for Vital archival source records.   |

## Public Exports & Consumption Contract
Exports: `BaptismCollection`, `BaptismRepository`, `BirthCollection`, `BirthRepository`, `DeathCollection`, `DeathRepository`, `DivorceCollection`, `DivorceRepository`, `MarriageCollection`, `MarriageRepository`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: b62da43221cc267e -->
