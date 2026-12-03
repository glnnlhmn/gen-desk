<!--Path: src/gda/model/base/source/README.md-->
# Package Documentation (src/gda/model/base/source)

## Architectural Role
Architectural subsystem package.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_source/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions
| Module | Version | Canonical Description |
| :--- | :--- | :--- |
| `_helpers.py` | `1.0.0+build.1` | Shared composite coercion, serialization, and factory helpers for documentary source records. |
| `metadata.py` | `1.0.0+build.1` | Cataloging metadata header envelope for documentary source records. |
| `record.py` | `1.0.0+build.2` | Foundational documentary source record base class and reflection serializers. |
| `reference.py` | `1.0.0+build.1` | Evidentiary source reference citation value object. |

## Public Exports & Consumption Contract
Exports: `RecordMetadata`, `SourceRecord`, `SourceReference`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gdrm`).
<!-- gdrm-hash: f997c8bc0d82ce79 -->
