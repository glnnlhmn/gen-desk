<!--Path: src/gen_desk/model/source/military/casualty/README.md-->
# Package Documentation (src/gen_desk/model/source/military/casualty)

## Architectural Role
Military casualty reports, combat actions, prisoner of war records, and burials.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_model/test_source/test_military/test_casualty/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module      | Version         | Canonical Description                                                         |
| :---------- | :-------------- | :---------------------------------------------------------------------------- |
| `base.py`   | `1.1.1+build.1` | Foundational military casualty domain entity model.                           |
| `burial.py` | `1.1.1+build.1` | Military cemetery interments, national cemeteries, and government headstones. |
| `combat.py` | `1.1.1+build.1` | Battlefield combat casualty records (KIA, WIA, DOW, MIA).                     |
| `pow.py`    | `1.1.1+build.1` | Prisoner of War (POW) internment, detention, and repatriation records.        |

## Public Exports & Consumption Contract
Exports: `CasualtyCategory`, `CombatCasualtyRecord`, `IntermentCemeteryType`, `MilitaryBurialRecord`, `MilitaryCasualtyRecord`, `PowCampType`, `PrisonerOfWarRecord`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 6ca8de11dd5b1d58 -->
