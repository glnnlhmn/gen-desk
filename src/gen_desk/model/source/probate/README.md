<!--Path: src/gen_desk/model/source/probate/README.md-->
# Package Documentation (src/gen_desk/model/source/probate)

## Architectural Role
Last wills and testaments, codicils, estate inventories, and probate accounting models.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_model/test_source/test_probate/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module         | Version         | Canonical Description                                                                          |
| :------------- | :-------------- | :--------------------------------------------------------------------------------------------- |
| `inventory.py` | `1.1.1+build.1` | Estate appraisal inventory, vendue list, and administration accounting models.                 |
| `will.py`      | `1.1.1+build.1` | Last wills and testaments, codicils, letters testamentary/administration, and probate dockets. |

## Public Exports & Consumption Contract
Exports: `EstateInventoryRecord`, `InventoryLineItem`, `ProbateLedgerEntry`, `ProbateRecord`, `WillBequest`.

---
<!-- Generated dynamically by `gd-readme` -->
<!-- gd-readme-hash: 201836e03f8aaa8b -->
