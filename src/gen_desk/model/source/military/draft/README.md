<!--Path: src/gen_desk/model/source/military/draft/README.md-->
# Package Documentation (src/gen_desk/model/source/military/draft)

## Architectural Role
Military draft registration, militia enrollment, and selective service records.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_model/test_source/test_military/test_draft/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module          | Version         | Canonical Description                                                            |
| :-------------- | :-------------- | :------------------------------------------------------------------------------- |
| `base.py`       | `1.1.1+build.1` | Domain entity model representing military conscription registration records.     |
| `civil_war.py`  | `1.1.1+build.1` | Civil War military draft and enrollment record domain entity model.              |
| `colonial.py`   | `1.1.1+build.1` | Colonial and Revolutionary War militia enrollment and levy record domain entity. |
| `modern_sss.py` | `1.1.1+build.1` | Post-WWII and modern Selective Service System (SSS) draft registration model.    |
| `wwi.py`        | `1.1.1+build.1` | World War I military draft registration card domain entity model.                |
| `wwii.py`       | `1.1.1+build.1` | World War II military draft registration card domain entity model.               |

## Public Exports & Consumption Contract
Exports: `CivilWarConscriptionAllegiance`, `CivilWarDraftRecord`, `CivilWarEnrollmentClass`, `ColonialMilitiaClass`, `ColonialMilitiaRecord`, `ColonialWarPeriod`, `DraftCardTier`, `MilitaryDraftRecord`, `ModernDraftEra`, `ModernSelectiveServiceRecord`, `SssClassification`, `WwiCitizenshipStatus`, `WwiDraftCardRecord`, `WwiPhysicalDescription`, `WwiiDraftCardRecord`, `WwiiDraftWave`, `WwiiPhysicalMetrics`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: e220dd239dc07c1a -->
