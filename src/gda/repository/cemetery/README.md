<!--Path: src/gda/repository/cemetery/README.md-->
# Package Documentation (src/gda/repository/cemetery)

## Architectural Role
Architectural subsystem package.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_cemetery/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions
| Module | Version | Canonical Description |
| :--- | :--- | :--- |
| `collection.py` | `1.0.0+build.4` | In-memory collections for Cemetery archival source records. |
| `repository.py` | `1.0.0+build.2` | SQLite repositories for Cemetery archival source records. |

## Public Exports & Consumption Contract
Exports: `CemeteryMarkerCollection`, `CemeteryMarkerRepository`, `CemeteryRegistryCollection`, `CemeteryRegistryRepository`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gdrm`).
<!-- gdrm-hash: c98207b94e937b20 -->
