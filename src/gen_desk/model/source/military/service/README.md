<!--Path: src/gen_desk/model/source/military/service/README.md-->
# Package Documentation (src/gen_desk/model/source/military/service)

## Architectural Role
Military service, enlistment, muster-in/out, CMSR, and discharge separation records.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_model/test_source/test_military/test_service/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module          | Version         | Canonical Description                                                             |
| :-------------- | :-------------- | :-------------------------------------------------------------------------------- |
| `base.py`       | `1.1.1+build.1` | Foundational military service record domain entity model.                         |
| `enlistment.py` | `1.1.1+build.1` | Enlistment contracts, muster rolls, and Compiled Military Service Records (CMSR). |
| `separation.py` | `1.1.1+build.1` | Discharge separation certificates and release records (DD-214, WD AGO).           |

## Public Exports & Consumption Contract
Exports: `EnlistmentMusterRecord`, `MilitaryBranch`, `MilitaryServiceRecord`, `MusterRollType`, `SeparationCharacter`, `SeparationDischargeRecord`, `SeparationFormType`, `ServiceComponent`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 282265407daf5b23 -->
