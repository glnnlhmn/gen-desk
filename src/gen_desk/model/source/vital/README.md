<!--Path: src/gen_desk/model/source/vital/README.md-->
# Package Documentation (src/gen_desk/model/source/vital)

## Architectural Role
Vital and sacramental event record definitions.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_model/test_source/test_vital/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module        | Version         | Canonical Description                                                                |
| :------------ | :-------------- | :----------------------------------------------------------------------------------- |
| `baptism.py`  | `1.1.1+build.1` | Ecclesiastical baptismal, christening, and cradle roll record models.                |
| `birth.py`    | `1.1.1+build.1` | Civil and hospital birth certificate and birth register domain models.               |
| `death.py`    | `1.1.1+build.1` | Civil death certificate, coroner inquest, transit permit, and death register models. |
| `divorce.py`  | `1.1.1+build.1` | Civil divorce decree, divorce report, docket entry, and annulment models.            |
| `marriage.py` | `1.1.1+build.1` | Civil and ecclesiastical marriage license, certificate, bond, and register models.   |

## Public Exports & Consumption Contract
Exports: `BaptismRecord`, `BirthRecord`, `DeathRecord`, `DivorceRecord`, `MarriageRecord`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: f176d9241c8f401d -->
