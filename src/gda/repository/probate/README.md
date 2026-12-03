<!--Path: src/gda/repository/probate/README.md-->
# Package Documentation (src/gda/repository/probate)

## Architectural Role
Architectural subsystem package.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_probate/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions
| Module | Version | Canonical Description |
| :--- | :--- | :--- |
| `collection.py` | `1.0.0+build.4` | In-memory collections for Probate archival source records. |
| `repository.py` | `1.0.0+build.3` | SQLite repositories for Probate archival source records. |

## Public Exports & Consumption Contract
Exports: `EstateInventoryCollection`, `EstateInventoryRepository`, `ProbateCollection`, `ProbateRepository`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gdrm`).
<!-- gdrm-hash: 55aa33eca7d05206 -->
