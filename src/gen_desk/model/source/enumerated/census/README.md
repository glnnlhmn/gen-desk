<!--Path: src/gen_desk/model/source/enumerated/census/README.md-->
# Package Documentation (src/gen_desk/model/source/enumerated/census)

## Architectural Role
Federal, state, and special census schedule source models.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_model/test_source/test_enumerated/test_census/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Subpackages
- **[population/](population/README.md)**: Decennial U.S. Federal Population Schedule models across historical eras (1790-1950).
- **[supplemental/](supplemental/README.md)**: Non-population federal census schedule models (mortality, agricultural, manufacturing, slave, veterans).

## Module Inventory & Descriptions

| Module    | Version         | Canonical Description                                                |
| :-------- | :-------------- | :------------------------------------------------------------------- |
| `base.py` | `1.1.1+build.1` | Foundational census schedule and row-level line entry domain models. |

## Public Exports & Consumption Contract
Exports: `AgriculturalScheduleEntry`, `AgriculturalScheduleRecord`, `CensusLineEntry`, `CensusScheduleRecord`, `HouseholdTallyEntry`, `ManufacturingScheduleEntry`, `ManufacturingScheduleRecord`, `MortalityScheduleEntry`, `MortalityScheduleRecord`, `Population1850_1870Entry`, `Population1880Entry`, `Population1900_1910Entry`, `Population1920Entry`, `Population1930Entry`, `Population1940Entry`, `Population1950Entry`, `PopulationLineEntry`, `PopulationSchedule1790_1840`, `PopulationSchedule1850_1870`, `PopulationSchedule1880`, `PopulationSchedule1900_1910`, `PopulationSchedule1920`, `PopulationSchedule1930`, `PopulationSchedule1940`, `PopulationSchedule1950`, `PopulationScheduleRecord`, `SlaveScheduleEntry`, `SlaveScheduleRecord`, `Veterans1890Entry`, `Veterans1890ScheduleRecord`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 5987dbdc6577cb53 -->
