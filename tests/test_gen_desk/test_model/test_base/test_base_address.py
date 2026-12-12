"""Path: tests/test_gen_desk/test_model/test_base/test_base_address.py

Comprehensive unit, regression, and property-based test suite for gda.model.base.address.

Operational Role:
    Verifies Address non-empty address_line_1 and optional field invariants,
    single-line address formatting, copy-on-write mutators, dict/JSON
    serialization round-trips, and frozen immutability with 100% coverage.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest
from hypothesis import given
from pydantic import ValidationError
from tests.test_gen_desk.test_model.test_base.strategies import st_addresses

from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.geo import Latitude, Longitude
from gen_desk.model.base.address import Address
from gen_desk.model.base.geo import Coordinates

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Single smoke check for full Address creation and formatted_address.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_address_full_creation() -> None:
    """Verify Address with lines, city, state, postal code, and coordinates."""
    coords = Coordinates(latitude=Latitude(43.200000), longitude=Longitude(-71.530000))
    addr = Address(
        address_line_1="100 Main St",
        address_line_2="Suite 4B",
        city="Concord",
        state="NH",
        postal_code="03301",
        coordinates=coords,
    )
    assert addr.formatted_address == "100 Main St, Suite 4B, Concord, NH, 03301"
    assert str(addr) == "100 Main St, Suite 4B, Concord, NH, 03301"
    assert "Address(address_line_1='100 Main St'" in repr(addr)


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Partial formatting, .create() normalization, mutators, and round-trips.
# ==============================================================================


@pytest.mark.unit
def test_address_partial_formatting_and_factory_create() -> None:
    """Verify formatting branches and Address.create() whitespace normalization."""
    assert Address(address_line_1="Rural Route 2").formatted_address == "Rural Route 2"
    assert Address(address_line_1="100 Main St", city="Bow").formatted_address == "100 Main St, Bow"
    assert Address(address_line_1="100 Main St", state="NH").formatted_address == "100 Main St, NH"

    addr = Address.create(
        address_line_1=" 50 South St ",
        address_line_2=" Apt 2B ",
        city=" Concord ",
        state=" NH ",
        postal_code=" 03304 ",
    )
    assert addr.address_line_1 == "50 South St"
    assert addr.address_line_2 == "Apt 2B"
    assert addr.city == "Concord"
    assert addr.state == "NH"
    assert addr.postal_code == "03304"

    empty_opt = Address.create(
        "50 South St", address_line_2=" ", city="", state=None, postal_code=""
    )
    assert empty_opt.address_line_2 is None
    assert empty_opt.city is None
    assert empty_opt.state is None
    assert empty_opt.postal_code is None


@pytest.mark.unit
def test_address_copy_on_write_mutators(sample_coordinates: Coordinates) -> None:
    """Verify Address mutators produce fresh copies and return self on idempotent updates."""
    original = Address(address_line_1="100 Main St")

    up1 = original.update_line_1("200 Elm St")
    assert up1 is not original
    assert up1.address_line_1 == "200 Elm St"
    assert up1.update_line_1("200 Elm St") is up1

    up2 = original.update_line_2("Floor 3")
    assert up2.address_line_2 == "Floor 3"
    assert up2.update_line_2("Floor 3") is up2
    assert up2.update_line_2("   ").address_line_2 is None

    up_city = original.update_city("Manchester")
    assert up_city.city == "Manchester"
    assert up_city.update_city("Manchester") is up_city

    up_state = original.update_state("NH")
    assert up_state.state == "NH"
    assert up_state.update_state("NH") is up_state

    up_zip = original.update_postal_code("03101")
    assert up_zip.postal_code == "03101"
    assert up_zip.update_postal_code("03101") is up_zip

    up_coords = original.update_coordinates(sample_coordinates)
    assert up_coords.coordinates == sample_coordinates
    assert up_coords.update_coordinates(sample_coordinates) is up_coords
    assert up_coords.update_coordinates(None).coordinates is None


@pytest.mark.unit
def test_address_dict_and_json_roundtrip(sample_coordinates: Coordinates) -> None:
    """Verify Address to_dict, from_dict, to_json, and from_json round-trip fidelity."""
    addr = Address.create(
        address_line_1="100 Main St",
        address_line_2="Suite 4B",
        city="Concord",
        state="NH",
        postal_code="03301",
        coordinates=sample_coordinates,
    )
    payload = addr.to_dict()
    assert Address.from_dict(payload) == addr
    assert Address.from_json(addr.to_json()) == addr
    assert (
        Address.from_dict(
            {"address_line_1": "100 Main St", "coordinates": sample_coordinates}
        ).coordinates
        == sample_coordinates
    )


@pytest.mark.unit
@given(addr=st_addresses)
def test_address_hypothesis_json_roundtrip(addr: Address) -> None:
    """Verify every Hypothesis-generated Address round-trips losslessly via JSON."""
    assert Address.from_json(addr.to_json()) == addr


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Blank line 1, blank optional fields on direct init, bad dict/JSON.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize("blank_field", ["address_line_2", "city", "state", "postal_code"])
def test_address_direct_init_rejects_blank_optional_fields(blank_field: str) -> None:
    """Verify direct Address() rejects whitespace-only optional string fields."""
    kwargs = {"address_line_1": "100 Main St", blank_field: "   "}
    with pytest.raises(ModelFormatError, match=f"Address {blank_field} cannot be blank"):
        Address(**kwargs)  # type: ignore[arg-type]


@pytest.mark.unit
@pytest.mark.regression
def test_address_validation_and_deserialization_errors() -> None:
    """Verify Address rejects blank line 1, non-string types, and invalid dict/JSON."""
    with pytest.raises(ModelFormatError, match="address_line_1 cannot be empty"):
        Address(address_line_1="   ")

    with pytest.raises(ModelFormatError, match="address_line_1 cannot be empty"):
        Address.create("   ")

    with pytest.raises(ModelFormatError, match="address_line_1 cannot be empty"):
        Address(address_line_1="100 Main St").update_line_1("   ")

    with pytest.raises(ValidationError):
        Address(address_line_1=123)  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="Address payload must be a dictionary"):
        Address.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="Missing required field 'address_line_1'"):
        Address.from_dict({"city": "Concord"})

    with pytest.raises(ModelFormatError, match="coordinates' must be a dict or Coordinates"):
        Address.from_dict({"address_line_1": "100 Main St", "coordinates": "invalid"})

    with pytest.raises(ModelFormatError, match="Failed to parse Address JSON"):
        Address.from_json("{bad")


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Frozen immutability and IntrospectableMixin help discovery.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_address_immutability_and_introspection() -> None:
    """Verify Address is frozen and exposes .help()."""
    addr = Address(address_line_1="100 Main St")
    with pytest.raises((FrozenInstanceError, TypeError, AttributeError)):
        addr.city = "Bow"

    assert "Address" in (addr.help(as_str=True) or "")
