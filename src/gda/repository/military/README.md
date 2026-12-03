<!--Path: src/gda/repository/military/README.md-->
# Package Documentation (src/gda/repository/military)

## Architectural Role
Architectural subsystem package.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_military/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions
| Module | Version | Canonical Description |
| :--- | :--- | :--- |
| `collection.py` | `1.0.0+build.5` | In-memory collections for Military archival source records. |
| `repository.py` | `1.0.0+build.2` | SQLite repositories for Military archival source records. |

## Public Exports & Consumption Contract
Exports: `BountyLandWarrantCollection`, `BountyLandWarrantRepository`, `MilitaryAwardCollection`, `MilitaryAwardRepository`, `MilitaryCasualtyCollection`, `MilitaryCasualtyRepository`, `MilitaryDraftCollection`, `MilitaryDraftRepository`, `MilitaryPensionCollection`, `MilitaryPensionRepository`, `MilitaryServiceCollection`, `MilitaryServiceRepository`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gdrm`).
<!-- gdrm-hash: 95514f5e5728ad75 -->
