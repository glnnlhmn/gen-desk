"""Path: src/gen_desk/model/xref/__init__.py

Cross-reference bridge and derived index models for the GDA domain layer.

Operational Role:
    Exports immutable cross-reference and index dataclasses and target ID type
    aliases for entity, fact, family, source, media, organization, geographic,
    and onomastic lookups.
"""

from __future__ import annotations

from gen_desk.model.xref.fact_participant_xref import FactParticipantXRef
from gen_desk.model.xref.individual_family_xref import IndividualFamilyXRef
from gen_desk.model.xref.individual_organization_xref import IndividualOrganizationXRef
from gen_desk.model.xref.individual_source_xref import IndividualSourceXRef
from gen_desk.model.xref.individual_surname_xref import IndividualSurnameXRef
from gen_desk.model.xref.location_xref import LocationTargetID, LocationXRef
from gen_desk.model.xref.media_xref import MediaTargetID, MediaXRef
from gen_desk.model.xref.site_xref import SiteTargetID, SiteXRef
from gen_desk.model.xref.surname_xref import SurnameXRef

__version__ = "1.0.1+build.1"

__all__ = [
    "FactParticipantXRef",  # fact_participant_xref.py
    "IndividualFamilyXRef",  # individual_family_xref.py
    "IndividualOrganizationXRef",  # individual_organization_xref.py
    "IndividualSourceXRef",  # individual_source_xref.py
    "IndividualSurnameXRef",  # individual_surname_xref.py
    "LocationTargetID",  # location_xref.py
    "LocationXRef",  # location_xref.py
    "MediaTargetID",  # media_xref.py
    "MediaXRef",  # media_xref.py
    "SiteTargetID",  # site_xref.py
    "SiteXRef",  # site_xref.py
    "SurnameXRef",  # surname_xref.py
]
