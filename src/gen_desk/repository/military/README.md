<!--Path: src/gda/repository/military/README.md-->
# Package Documentation (src/gda/repository/military)

## Architectural Role
SQLite repositories and in-memory collections for Military archival source records.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gda/test_repository/test_military/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module          | Version         | Canonical Description                                       |
| :-------------- | :-------------- | :---------------------------------------------------------- |
| `collection.py` | `1.0.1+build.1` | In-memory collections for Military archival source records. |
| `repository.py` | `1.0.1+build.1` | SQLite repositories for Military archival source records.   |

## Public Exports & Consumption Contract
Exports: `BountyLandWarrantCollection`, `BountyLandWarrantRepository`, `MilitaryAwardCollection`, `MilitaryAwardRepository`, `MilitaryCasualtyCollection`, `MilitaryCasualtyRepository`, `MilitaryDraftCollection`, `MilitaryDraftRepository`, `MilitaryPensionCollection`, `MilitaryPensionRepository`, `MilitaryServiceCollection`, `MilitaryServiceRepository`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 9946cdef3d861f67 -->
