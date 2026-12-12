<!--Path: src/gen_desk/model/base/source/README.md-->
# Package Documentation (src/gen_desk/model/base/source)

## Architectural Role
Foundational documentary source citations, metadata headers, and base record models.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_model/test_base/test_source/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module         | Version         | Canonical Description                                                                         |
| :------------- | :-------------- | :-------------------------------------------------------------------------------------------- |
| `_helpers.py`  | `1.1.1+build.1` | Shared composite coercion, serialization, and factory helpers for documentary source records. |
| `metadata.py`  | `1.1.1+build.1` | Cataloging metadata header envelope for documentary source records.                           |
| `record.py`    | `1.1.1+build.1` | Foundational documentary source record base class and reflection serializers.                 |
| `reference.py` | `1.1.1+build.1` | Evidentiary source reference citation value object.                                           |

## Public Exports & Consumption Contract
Exports: `RecordMetadata`, `SourceRecord`, `SourceReference`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: cbf5caea77ccdd88 -->
