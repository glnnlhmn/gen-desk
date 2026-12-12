<!--Path: src/gen_desk/model/source/enumerated/taxes/README.md-->
# Package Documentation (src/gen_desk/model/source/enumerated/taxes)

## Architectural Role
Historical tax assessment rolls, septennial censuses, and freemen/exoneration lists.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_model/test_source/test_enumerated/test_taxes/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module          | Version         | Canonical Description                                                      |
| :-------------- | :-------------- | :------------------------------------------------------------------------- |
| `base.py`       | `1.1.1+build.1` | Historical tax assessment and fiscal valuation roll domain models.         |
| `septennial.py` | `1.1.1+build.1` | Pennsylvania Septennial Census, Freemen List, and Exoneration List models. |

## Public Exports & Consumption Contract
Exports: `AssessedProperty`, `SeptennialCensusRecord`, `TaxAssessmentRecord`, `TaxpayerClassification`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 982aa90f0604335a -->
