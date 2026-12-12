<!--Path: src/gen_desk/core/enums/README.md-->
# Package Documentation (src/gen_desk/core/enums)

## Architectural Role
Authoritative categorical and domain enumerations package for GDA Core.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_core/test_enums/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module           | Version         | Canonical Description                                                                            |
| :--------------- | :-------------- | :----------------------------------------------------------------------------------------------- |
| `archival.py`    | `1.1.1+build.1` | Controlled enumerations for physical documents, transcripts, and archival artifacts.             |
| `base.py`        | `1.1.1+build.1` | Tier 0 base classes for all GDA string and integer enumerations.                                 |
| `coercion.py`    | `1.1.1+build.1` | Canonical Tier 0 enum coercion and token normalization utilities.                                |
| `core.py`        | `1.1.1+build.1` | Foundational domain classifications, assessment metrics, and certainty scores.                   |
| `date.py`        | `1.1.1+build.1` | Standardized historical temporal and census enumeration classifications.                         |
| `fiscal.py`      | `1.1.1+build.1` | Fiscal, taxation, housing tenure, and citizenship status enumerations.                           |
| `immigration.py` | `1.1.1+build.1` | Immigration voyage passage classes and naturalization proceeding stages.                         |
| `land.py`        | `1.1.1+build.1` | Real-property conveyance party roles and public-domain land grant basis enums.                   |
| `location.py`    | `1.1.1+build.1` | Categorical enumerations for jurisdictional boundaries and administrative tiers.                 |
| `military.py`    | `1.1.1+build.1` | Military domain enumerations across service, awards, casualty, pension, and draft records.       |
| `orgs.py`        | `1.1.1+build.1` | Categorical enumerations for voluntary associations, religious bodies, and societies.            |
| `probate.py`     | `1.1.1+build.1` | Probate bequest, estate inventory property, and administration accounting enums.                 |
| `site.py`        | `1.1.1+build.1` | Spatial jurisdiction levels, facility venues, and cemetery marker enums.                         |
| `sources.py`     | `1.1.1+build.1` | Source record categories and granular document classifications.                                  |
| `vital.py`       | `1.1.1+build.1` | Demographic statuses, vital event assertions, biographical traits, and domestic relations enums. |

## Public Exports & Consumption Contract
Exports: `AffiliationType`, `ArrivalPassageClass`, `AssociatedRole`, `AwardScope`, `BequestType`, `BirthPlurality`, `BountyLandAct`, `CasualtyCategory`, `CensusYearUS`, `CitizenshipStatus`, `CivilWarConscriptionAllegiance`, `CivilWarEnrollmentClass`, `ColonialMilitiaClass`, `ColonialWarPeriod`, `DateModifier`, `DeedPartyRole`, `DispositionType`, `DivorceDecreeType`, `DocumentSide`, `DraftCardTier`, `EducationLevel`, `EstatePropertyCategory`, `EyeColor`, `FactType`, `GDAIntEnum`, `GDAStrEnum`, `HairColor`, `HistoricNameType`, `HomeOwnership`, `IDType`, `IntermentCemeteryType`, `JurisdictionCategory`, `LandGrantBasis`, `LegalPlaintiff`, `Legibility`, `LocationType`, `MODIFIER_ALIASES`, `MannerOfDeath`, `MaritalStatus`, `MarkerCondition`, `MarkerMaterial`, `MarkerType`, `MembershipStatus`, `MilitaryAwardTier`, `MilitaryBranch`, `MilitaryDraftType`, `MilitaryWar`, `ModernDraftEra`, `MusterRollType`, `NaturalizationStage`, `NoteType`, `OperationalStatus`, `OrganizationCategory`, `PedigreeType`, `PensionClaimantRole`, `PensionPaymentAuthority`, `PhysicalBuild`, `PowCampType`, `ProbateLedgerEntryKind`, `PublicationFrequency`, `QualityAssessment`, `QuayScore`, `ResidentialStatus`, `SeparationCharacter`, `SeparationFormType`, `ServiceComponent`, `Sex`, `SiteType`, `SmartIDPrefix`, `SourceRecordCategory`, `SourceRecordType`, `SssClassification`, `TaxpayerClassification`, `TestimonyMedium`, `TextQuality`, `UnionDissolutionType`, `UnionType`, `VitalModifier`, `WwiCardType`, `WwiCitizenshipStatus`, `WwiiDraftWave`, `coerce_enum`, `normalize_dissolution_type`, `normalize_modifier`, `normalize_pedigree`, `normalize_union_type`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 79835a45795aa382 -->
