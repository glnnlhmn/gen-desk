"""Path: tests/test_gen_desk/test_repository/test_query.py

Unit, property-based, and regression tests for QueryBuilder and SQL helpers.

Operational Role:
    1:1 verification suite for src/gda/repository/query.py. Validates SQL
    identifier regex safety (including Hypothesis fuzzing), GDAStrEnum
    inheritance on SortOrder/FilterOp, parameterized SELECT/COUNT/DELETE/INSERT/
    UPSERT compilation, bool-as-int pagination guards, and PK-only UPSERTs.
"""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

import gen_desk.repository.query as query_mod
from gen_desk.core.enums.base import GDAStrEnum
from gen_desk.repository.errors import QueryValidationError
from gen_desk.repository.query import (
    FilterOp,
    QueryBuilder,
    SortOrder,
    build_insert_sql,
    build_upsert_sql,
    validate_sql_identifier,
)

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__, GDAStrEnum inheritance, and QueryBuilder smoke checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_query_module_dunder_all_and_enum_contracts() -> None:
    """Verify query.__all__ sorting, GDAStrEnum inheritance, and basic QueryBuilder init."""
    assert query_mod.__all__ == sorted(query_mod.__all__)
    assert issubclass(SortOrder, GDAStrEnum)
    assert issubclass(FilterOp, GDAStrEnum)

    qb_all = QueryBuilder("sites")
    assert qb_all.table_name == "sites"
    assert qb_all.columns == ()

    qb_cols = QueryBuilder("sites", columns=["id", "canonical_urn"])
    assert qb_cols.columns == ("id", "canonical_urn")


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: SELECT, COUNT, DELETE, INSERT, and multi-column UPSERT SQL compilation.
# ==============================================================================


@pytest.mark.unit
def test_query_builder_select_where_order_limit_offset() -> None:
    """Verify full SELECT compilation with filters, IN, NULL, ORDER BY, LIMIT, and OFFSET."""
    qb = (
        QueryBuilder("individuals", columns=("id", "surname"))
        .where("birth_year", 1850, FilterOp.GE)
        .where("surname", "Lehman", "=")
        .where("category", ["A", "B"], FilterOp.IN)
        .where_null("deprecated_at", is_null=True)
        .where_null("canonical_urn", is_null=False)
        .order_by("birth_year", SortOrder.DESC)
        .order_by("id", "asc")
        .limit(25)
        .offset(50)
    )
    sql, params = qb.build_select()
    assert sql == (
        "SELECT id, surname FROM individuals "
        "WHERE birth_year >= ? AND surname = ? AND category IN (?, ?) "
        "AND deprecated_at IS NULL AND canonical_urn IS NOT NULL "
        "ORDER BY birth_year DESC, id ASC LIMIT ? OFFSET ?;"
    )
    assert params == (1850, "Lehman", "A", "B", 25, 50)


@pytest.mark.unit
def test_query_builder_unfiltered_select_count_and_delete() -> None:
    """Verify unfiltered SELECT *, SELECT COUNT(*), and conditional/unconditional DELETE."""
    qb = QueryBuilder("organizations")
    assert qb.build_select() == ("SELECT * FROM organizations;", ())
    assert qb.build_count() == ("SELECT COUNT(*) FROM organizations;", ())

    qb_empty = QueryBuilder("facts")
    assert qb_empty.build_delete(allow_unconditional=True) == ("DELETE FROM facts;", ())

    qb_filtered = QueryBuilder("facts").where("id", "fac_123")
    assert qb_filtered.build_delete() == ("DELETE FROM facts WHERE id = ?;", ("fac_123",))


@pytest.mark.unit
def test_build_insert_and_upsert_sql_multi_column() -> None:
    """Verify build_insert_sql and multi-column build_upsert_sql SQL generation."""
    assert (
        build_insert_sql("sites", ["id", "name"])
        == "INSERT INTO sites (id, name) VALUES (:id, :name);"
    )
    assert build_upsert_sql("sites", ["id", "name", "urn"], primary_key="id") == (
        "INSERT INTO sites (id, name, urn) VALUES (:id, :name, :urn) "
        "ON CONFLICT(id) DO UPDATE SET name = excluded.name, urn = excluded.urn;"
    )


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: PK-only UPSERT (RARE-01), bool-as-int (RARE-02), and Hypothesis fuzzing.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_build_upsert_sql_pk_only_table_edge_case() -> None:
    """Verify PK-only table emits ON CONFLICT(pk) DO NOTHING without empty SET (RARE-01)."""
    pk_only_sql = build_upsert_sql("tags", ["id"], primary_key="id")
    assert pk_only_sql == "INSERT INTO tags (id) VALUES (:id) ON CONFLICT(id) DO NOTHING;"


@pytest.mark.unit
@pytest.mark.integrity
@given(
    ident=st.from_regex(r"^[A-Za-z_][A-Za-z0-9_]{0,62}$", fullmatch=True),
)
def test_hypothesis_validate_sql_identifier_accepts_valid_identifiers(ident: str) -> None:
    """Verify validate_sql_identifier accepts arbitrary valid SQL identifiers."""
    assert validate_sql_identifier(ident) == ident


@pytest.mark.unit
@pytest.mark.integrity
@given(
    unsafe=st.text().filter(
        lambda s: not s or s[0].isdigit() or any(not (c.isalnum() or c == "_") for c in s)
    ),
)
def test_hypothesis_validate_sql_identifier_rejects_unsafe_strings(unsafe: str) -> None:
    """Verify validate_sql_identifier rejects SQL injection and non-identifier strings."""
    with pytest.raises(QueryValidationError):
        validate_sql_identifier(unsafe)


@pytest.mark.unit
@pytest.mark.integrity
@given(
    lim=st.integers(min_value=0, max_value=10_000),
    off=st.integers(min_value=0, max_value=10_000),
)
def test_hypothesis_query_builder_pagination_bounds(lim: int, off: int) -> None:
    """Verify QueryBuilder binds non-negative integer LIMIT and OFFSET parameters."""
    sql, params = QueryBuilder("sites").limit(lim).offset(off).build_select()
    assert sql == "SELECT * FROM sites LIMIT ? OFFSET ?;"
    assert params == (lim, off)


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Validation failures for identifiers, operators, sort order, and bool bounds.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    "bad_ident",
    ["", "123col", "users; DROP TABLE", "table.col", "col-name", None],
    ids=["empty", "leading-digit", "semicolon-injection", "dotted", "hyphenated", "none"],
)
def test_validate_sql_identifier_rejects_known_bad_inputs(bad_ident: object) -> None:
    """Verify validate_sql_identifier rejects known malformed and injection inputs."""
    with pytest.raises(QueryValidationError):
        validate_sql_identifier(bad_ident)  # type: ignore[arg-type]


@pytest.mark.unit
@pytest.mark.regression
def test_query_builder_validation_errors() -> None:
    """Verify QueryBuilder raises QueryValidationError on invalid operators, bounds, and deletes."""
    with pytest.raises(QueryValidationError, match="cannot be empty"):
        QueryBuilder("sites", columns=[])

    qb = QueryBuilder("facts")
    with pytest.raises(QueryValidationError, match="unconditional DELETE"):
        qb.build_delete()

    with pytest.raises(QueryValidationError, match="Unsupported filter operator"):
        qb.where("id", "loc_1", op="BETWEEN")

    with pytest.raises(QueryValidationError, match="requires a non-string sequence"):
        qb.where("id", "not-a-list", op=FilterOp.IN)

    with pytest.raises(QueryValidationError, match="cannot be empty"):
        qb.where_in("id", [])

    with pytest.raises(QueryValidationError, match="Invalid sort direction"):
        qb.order_by("id", "SIDEWAYS")

    # Bool-as-int traps (RARE-02) and negative bounds
    for bad_bound in (-1, True, False):
        with pytest.raises(QueryValidationError, match="LIMIT must be a non-negative integer"):
            qb.limit(bad_bound)
        with pytest.raises(QueryValidationError, match="OFFSET must be a non-negative integer"):
            qb.offset(bad_bound)

    with pytest.raises(QueryValidationError, match="OFFSET cannot be specified without"):
        QueryBuilder("locations").offset(10).build_select()

    with pytest.raises(QueryValidationError, match="empty column list"):
        build_insert_sql("sites", [])

    with pytest.raises(QueryValidationError, match="empty column list"):
        build_upsert_sql("sites", [])

    with pytest.raises(QueryValidationError, match="Primary key 'id' must be present"):
        build_upsert_sql("sites", ["name", "urn"], primary_key="id")


# ==============================================================================
# GROUP 5: Filesystem, CLI & Integration
# Note: Placeholder group for integration parity.
# ==============================================================================


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Placeholder group for invariant parity.
# ==============================================================================
