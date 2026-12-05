<!--Path: src/gda/model/source/probate/README.md-->
# Probate Wills & Estate Inventories (src/gda/model/source/probate)

## Architectural Role
Last wills and testaments, codicils, testamentary bequests, letters of administration, and itemized estate appraisals.

## Quality Gate & Verification Status
- **Quality Gate:** 100.00% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gda/test_model/test_source/test_probate/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module         | Version         | Canonical Description                                                                          |
| :------------- | :-------------- | :--------------------------------------------------------------------------------------------- |
| `inventory.py` | `1.0.0+build.7` | Estate appraisal inventory, vendue list, and administration accounting models.                 |
| `will.py`      | `1.0.0+build.6` | Last wills and testaments, codicils, letters testamentary/administration, and probate dockets. |

## Public Exports & Consumption Contract
Exports: `EstateInventoryRecord`, `InventoryLineItem`, `ProbateLedgerEntry`, `ProbateRecord`, `WillBequest`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gdrm`).
<!-- gdrm-hash: 5213dc1371f0cf31 -->
