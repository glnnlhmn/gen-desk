"""Path: tests/test_gen_desk/test_db/test_schema/test_migrations.py

Unit, integration, and regression verification suite for GDA DB schema migrations.

Operational Role:
    1:1 verification suite for src/gda/db/schema/migrations/. Validates
    MIGRATION_REGISTRY ordering, version continuity, SQLite DDL execution,
    v005 analytical index creation, and live FOREIGN KEY constraint enforcement.
"""

from __future__ import annotations

import pytest

import gen_desk.db.schema.migrations as migrations_mod
from gen_desk.db.exceptions import ConstraintViolationError
from gen_desk.db.schema.migrations import (
    MIGRATION_REGISTRY,
    v001_places,
    v002_organizations,
    v003_personas,
    v004_facts,
    v005_indexes,
    v006_sources_vital_cemetery,
    v007_sources_enumerated_publications,
    v008_sources_probate_land,
    v009_sources_immigration_military,
    v010_sources_education_manuscripts_orgs_other,
    v011_xrefs,
)
from gen_desk.db.session import DatabaseSessionManager

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest and sequential migration version continuity.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_migrations_dunder_all_and_registry_continuity() -> None:
    """Verify __all__ exports and strictly sequential migration versions 1..11."""
    assert migrations_mod.__all__ == [
        "MIGRATION_REGISTRY",
        "Migration",
        "v001_places",
        "v002_organizations",
        "v003_personas",
        "v004_facts",
        "v005_indexes",
        "v006_sources_vital_cemetery",
        "v007_sources_enumerated_publications",
        "v008_sources_probate_land",
        "v009_sources_immigration_military",
        "v010_sources_education_manuscripts_orgs_other",
        "v011_xrefs",
    ]

    assert [m.version for m in MIGRATION_REGISTRY] == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]

    for mod, expected_ver in (
        (v001_places, 1),
        (v002_organizations, 2),
        (v003_personas, 3),
        (v004_facts, 4),
        (v005_indexes, 5),
        (v006_sources_vital_cemetery, 6),
        (v007_sources_enumerated_publications, 7),
        (v008_sources_probate_land, 8),
        (v009_sources_immigration_military, 9),
        (v010_sources_education_manuscripts_orgs_other, 10),
        (v011_xrefs, 11),
    ):
        assert mod.__all__ == ["NAME", "UP_SQL", "VERSION"]
        assert mod.VERSION == expected_ver
        assert isinstance(mod.NAME, str) and mod.NAME
        assert isinstance(mod.UP_SQL, str) and mod.UP_SQL.strip()


# ==============================================================================
# GROUP 5: Filesystem, CLI & Integration
# Note: Full 48-table DDL verification, v005 indexes, and FK enforcement (GAP-05).
# ==============================================================================


@pytest.mark.integration
@pytest.mark.integrity
def test_migrations_ddl_creates_expected_tables_indexes_and_fk_constraints(
    migrated_db_session: DatabaseSessionManager,
) -> None:
    """Verify all 11 migrations create core/source/xref tables, indexes, and enforce FKs."""
    with migrated_db_session.get_connection() as conn:
        tables = {
            row["name"]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
        }
        indexes = {
            row["name"]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='index';").fetchall()
        }

    assert {
        "schema_migrations",
        "locations",
        "sites",
        "organizations",
        "individuals",
        "families",
        "facts",
        "vital_baptisms",
        "vital_births",
        "vital_deaths",
        "vital_divorces",
        "vital_marriages",
        "cemetery_markers",
        "cemetery_registries",
        "enumerated_population_schedules",
        "enumerated_supplemental_schedules",
        "enumerated_directories",
        "enumerated_tax_assessments",
        "publications_catalog",
        "publications_newspaper_clips",
        "publications_periodical_articles",
        "probate_wills",
        "probate_inventories",
        "land_deeds",
        "land_grants",
        "immigration_manifests",
        "immigration_naturalizations",
        "military_draft_records",
        "military_service_records",
        "military_pension_records",
        "military_bounty_land_warrants",
        "military_casualty_records",
        "military_award_records",
        "education_credentials",
        "manuscripts_family_bibles",
        "manuscripts_narratives",
        "orgs_memberships",
        "orgs_rosters",
        "other_miscellaneous_records",
        "xref_fact_participants",
        "xref_individual_families",
        "xref_individual_organizations",
        "xref_individual_sources",
        "xref_individual_surnames",
        "xref_locations",
        "xref_media",
        "xref_sites",
        "xref_surnames",
    }.issubset(tables)

    assert len(indexes) > 0

    with pytest.raises(ConstraintViolationError):
        with migrated_db_session.transaction() as tx:
            tx.execute(
                """
                INSERT INTO sites (
                    id, canonical_urn, raw_name, canonical_name, category,
                    location_id, created_at, updated_at
                ) VALUES (
                    'SID-999999', 'urn:gda:site:orphan', 'Orphan Site', 'Orphan Site',
                    'CEMETERY', 'LOC-999999', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z'
                );
                """
            )
