<!--Path: src/gda/model/source/probate/README.md-->
# Package Documentation (src/gda/model/source/probate)

## Architectural Role
Last wills and testaments, codicils, estate inventories, and probate accounting models.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gda/test_model/test_source/test_probate/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module         | Version         | Canonical Description                                                                          |
| :------------- | :-------------- | :--------------------------------------------------------------------------------------------- |
| `inventory.py` | `1.0.1+build.1` | Estate appraisal inventory, vendue list, and administration accounting models.                 |
| `will.py`      | `1.0.1+build.1` | Last wills and testaments, codicils, letters testamentary/administration, and probate dockets. |

## Public Exports & Consumption Contract
Exports: `EstateInventoryRecord`, `InventoryLineItem`, `ProbateLedgerEntry`, `ProbateRecord`, `WillBequest`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 52cc584a4d039fd4 -->
