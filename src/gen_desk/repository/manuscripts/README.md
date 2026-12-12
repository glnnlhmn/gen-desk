<!--Path: src/gda/repository/manuscripts/README.md-->
# Package Documentation (src/gda/repository/manuscripts)

## Architectural Role
SQLite repositories and in-memory collections for Manuscripts archival sources.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gda/test_repository/test_manuscripts/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module          | Version         | Canonical Description                                          |
| :-------------- | :-------------- | :------------------------------------------------------------- |
| `collection.py` | `1.0.1+build.1` | In-memory collections for Manuscripts archival source records. |
| `repository.py` | `1.0.1+build.1` | SQLite repositories for Manuscripts archival source records.   |

## Public Exports & Consumption Contract
Exports: `FamilyBibleCollection`, `FamilyBibleRepository`, `NarrativeManuscriptCollection`, `NarrativeManuscriptRepository`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 7e598fb978974a7b -->
