<!--Path: src/gda/repository/manuscripts/README.md-->
# Package Documentation (src/gda/repository/manuscripts)

## Architectural Role
Architectural subsystem package.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_manuscripts/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions
| Module | Version | Canonical Description |
| :--- | :--- | :--- |
| `collection.py` | `1.0.0+build.3` | In-memory collections for Manuscripts archival source records. |
| `repository.py` | `1.0.0+build.3` | SQLite repositories for Manuscripts archival source records. |

## Public Exports & Consumption Contract
Exports: `FamilyBibleCollection`, `FamilyBibleRepository`, `NarrativeManuscriptCollection`, `NarrativeManuscriptRepository`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gdrm`).
<!-- gdrm-hash: a008ef7569442b22 -->
