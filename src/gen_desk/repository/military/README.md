<!--Path: src/gen_desk/repository/military/README.md-->
# Package Documentation (src/gen_desk/repository/military)

## Architectural Role
SQLite repositories and in-memory collections for Military archival source records.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_repository/test_military/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module          | Version         | Canonical Description                                       |
| :-------------- | :-------------- | :---------------------------------------------------------- |
| `collection.py` | `1.1.1+build.1` | In-memory collections for Military archival source records. |
| `repository.py` | `1.1.1+build.1` | SQLite repositories for Military archival source records.   |

## Public Exports & Consumption Contract
Exports: `BountyLandWarrantCollection`, `BountyLandWarrantRepository`, `MilitaryAwardCollection`, `MilitaryAwardRepository`, `MilitaryCasualtyCollection`, `MilitaryCasualtyRepository`, `MilitaryDraftCollection`, `MilitaryDraftRepository`, `MilitaryPensionCollection`, `MilitaryPensionRepository`, `MilitaryServiceCollection`, `MilitaryServiceRepository`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 54d1d8491b2b9107 -->
