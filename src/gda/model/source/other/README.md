<!--Path: src/gda/model/source/other/README.md-->
# Miscellaneous & Unclassified Archival Records (src/gda/model/source/other)

## Architectural Role
General evidentiary source records for bespoke or uncategorized historical artifacts not covered by specialized domain schemas.

## Quality Gate & Verification Status
- **Quality Gate:** 100.00% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gda/test_model/test_source/test_other/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module             | Version         | Canonical Description                                                                                 |
| :----------------- | :-------------- | :---------------------------------------------------------------------------------------------------- |
| `miscellaneous.py` | `1.0.0+build.6` | Flexible catch-all model for miscellaneous historical sources, ephemera, receipts, and untyped items. |

## Public Exports & Consumption Contract
Exports: `OtherMiscellaneousRecord`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gdrm`).
<!-- gdrm-hash: d75d87ccb927b15b -->
