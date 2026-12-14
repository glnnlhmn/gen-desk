<!--Path: src/gen_desk/model/source/military/pension/README.md-->
# Package Documentation (src/gen_desk/model/source/military/pension)

## Architectural Role
Military pension applications, invalid disability claims, widow/dependent files,

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_model/test_source/test_military/test_pension/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module               | Version         | Canonical Description                                                          |
| :------------------- | :-------------- | :----------------------------------------------------------------------------- |
| `base.py`            | `1.1.1+build.1` | Foundational military pension domain entity model.                             |
| `bounty_land.py`     | `1.1.1+build.1` | Federal and state military bounty land warrant application and patent records. |
| `veteran_claim.py`   | `1.1.1+build.1` | Invalid veteran disability and service pension claim records.                  |
| `widow_dependent.py` | `1.1.1+build.1` | Surviving spouse, minor orphan, and dependent parent pension claim records.    |

## Public Exports & Consumption Contract
Exports: `BountyLandAct`, `BountyLandWarrantRecord`, `MilitaryPensionRecord`, `PensionClaimantRole`, `PensionPaymentAuthority`, `PensionVeteranClaimRecord`, `PensionWidowDependentRecord`.

---
<!-- Generated dynamically by `gd-readme` -->
<!-- gd-readme-hash: 5843a55ee64dce34 -->
