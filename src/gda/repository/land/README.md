<!--Path: src/gda/repository/land/README.md-->
# Package Documentation (src/gda/repository/land)

## Architectural Role
Architectural subsystem package.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_land/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions
| Module | Version | Canonical Description |
| :--- | :--- | :--- |
| `collection.py` | `1.0.0+build.3` | In-memory collections for Land archival source records. |
| `repository.py` | `1.0.0+build.3` | SQLite repositories for Land archival source records. |

## Public Exports & Consumption Contract
Exports: `LandDeedCollection`, `LandDeedRepository`, `LandGrantCollection`, `LandGrantRepository`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gdrm`).
<!-- gdrm-hash: c71325129e0d9e7b -->
