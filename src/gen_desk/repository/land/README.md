<!--Path: src/gen_desk/repository/land/README.md-->
# Package Documentation (src/gen_desk/repository/land)

## Architectural Role
SQLite repositories and in-memory collections for Land archival source records.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_repository/test_land/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module          | Version         | Canonical Description                                   |
| :-------------- | :-------------- | :------------------------------------------------------ |
| `collection.py` | `1.1.1+build.1` | In-memory collections for Land archival source records. |
| `repository.py` | `1.1.1+build.1` | SQLite repositories for Land archival source records.   |

## Public Exports & Consumption Contract
Exports: `LandDeedCollection`, `LandDeedRepository`, `LandGrantCollection`, `LandGrantRepository`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: b767f3948a8e1974 -->
