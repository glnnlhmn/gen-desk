<!--Path: src/gen_desk/model/source/land/README.md-->
# Package Documentation (src/gen_desk/model/source/land)

## Architectural Role
Historical land deeds, conveyances, mortgages, patents, warrants, and survey models.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_model/test_source/test_land/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module     | Version         | Canonical Description                                                                            |
| :--------- | :-------------- | :----------------------------------------------------------------------------------------------- |
| `deed.py`  | `1.1.1+build.1` | Historical land deeds, indentures, quitclaims, mortgages, sheriff's deeds, and dower releases.   |
| `grant.py` | `1.1.1+build.1` | Sovereign land grants, patents, land warrants, bounty land claims, and metes-and-bounds surveys. |

## Public Exports & Consumption Contract
Exports: `DeedParty`, `LandDeedRecord`, `LandGrantRecord`, `LandParcel`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: c576ebe17ca25c3b -->
