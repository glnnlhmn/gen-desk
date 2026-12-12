"""Path: src/gen_desk/model/base/entity.py

Foundational base entity schemas and lifecycle mixin for domain entities and assets.

Operational Role:
    Defines EntityLifecycleMixin providing unified audit management, tombstone
    deprecation, dirty-state tracking (_dirty / mark_clean / mark_dirty),
    guarded copy-on-write evolution (evolve()), canonical URN updates
    (update_urn()), and embedded Note container operations. Defines generic
    BaseEntity parameterized by AtomID subclasses, BaseEntityGUID for primary
    digital assets with strict RFC 4122 UUIDv4 validation, and shared entity
    deserialization helpers (CIU-B3B-001).

Classes:
    EntityLifecycleMixin: Reusable lifecycle, dirty-tracking, evolve(), and note mixin.
    BaseEntity: Generic archival entity node parameterized by AtomID.
    BaseEntityGUID: Archival digital asset node keyed by RFC 4122 UUIDv4.
"""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Callable, Mapping
from dataclasses import replace
from typing import TYPE_CHECKING, Any, ClassVar, Literal, Self, cast

if TYPE_CHECKING:
    import re

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.dates import utc_now_iso
from gen_desk.core.enums.archival import NoteType
from gen_desk.core.enums.core import SmartIDPrefix
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.core.logging import GDALogger
from gen_desk.core.types import UUID_V4_REGEX
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import AtomID, NoteID, SourceID
from gen_desk.model.base._coerce import coerce_model_enum
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.note import Note
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.util.id import smart

__version__ = "1.0.1+build.1"

__all__ = [
    "BaseEntity",
    "BaseEntityGUID",
    "EntityLifecycleMixin",
]

_logger = GDALogger(__name__)

_NOTE_SORT_KEYS: dict[str, Callable[[Note], Any]] = {
    "note_type": lambda n: n.note_type.value,
    "updated_at": lambda n: n.audit.updated_at.value,
    "title": lambda n: (n.title or "").lower(),
    "id": lambda n: str(n.note_id),
}


def deserialize_entity_envelope[ID_T: AtomID](
    data: Mapping[str, Any],
    *,
    id_cls: type[ID_T],
) -> tuple[AuditStamp | None, Tombstone[ID_T] | None, list[Note]]:
    """Deserialize shared audit, tombstone, and notes fields from an entity dict payload."""
    audit_payload = data.get("audit")
    audit_obj = AuditStamp.from_dict(audit_payload) if isinstance(audit_payload, dict) else None

    tombstone_payload = data.get("tombstone")
    tombstone_obj = (
        Tombstone.from_dict(tombstone_payload, id_cls=id_cls)
        if isinstance(tombstone_payload, dict)
        else None
    )

    notes_payload = data.get("notes", [])
    notes_list = [Note.from_dict(n) for n in notes_payload if isinstance(n, dict)]
    return audit_obj, tombstone_obj, notes_list


def _validate_and_normalize_urn(
    entity: Any,
    *,
    urn_pattern: re.Pattern[str],
    urn_format_hint: str,
) -> None:
    """Validate canonical_urn format and strip surrounding whitespace on frozen entities."""
    raw_urn: str = getattr(entity, "canonical_urn", "")
    clean_urn = raw_urn.strip() if raw_urn else ""
    if not clean_urn or not urn_pattern.match(clean_urn):
        raise ModelFormatError(
            f"Invalid canonical_urn format: '{raw_urn}'. Must match '{urn_format_hint}'."
        )
    if clean_urn != raw_urn:
        object.__setattr__(entity, "canonical_urn", clean_urn)


def validate_entity_identity_and_urn[ID_T: AtomID](
    entity: BaseEntity[ID_T],
    *,
    expected_id_cls: type[ID_T],
    id_pattern: re.Pattern[str],
    urn_pattern: re.Pattern[str],
    entity_name: str,
    id_format_hint: str,
    urn_format_hint: str,
) -> None:
    """Validate entity ID type/pattern, canonical URN, and tombstone self-supersession."""
    if not isinstance(entity.id, expected_id_cls):
        raise TypeError(
            f"{entity_name} 'id' must be an instance of {expected_id_cls.__name__}, "
            f"got {type(entity.id).__name__}."
        )

    raw_id = entity.id.value
    if not id_pattern.match(raw_id):
        raise ModelFormatError(
            f"Invalid {expected_id_cls.__name__} format: '{raw_id}'. Must match '{id_format_hint}'."
        )

    _validate_and_normalize_urn(
        entity,
        urn_pattern=urn_pattern,
        urn_format_hint=urn_format_hint,
    )

    if (
        entity.tombstone.is_deprecated
        and entity.tombstone.superseded_by is not None
        and entity.tombstone.superseded_by.value == raw_id
    ):
        raise ModelFormatError(f"{entity_name} cannot be superseded by itself.")


def parse_json_object(payload: str, *, entity_name: str) -> dict[str, Any]:
    """Parse a JSON string into a dictionary or raise ModelFormatError."""
    try:
        data = json.loads(payload)
    except Exception as exc:
        raise ModelFormatError(f"Failed to parse {entity_name} JSON string: {exc}") from exc
    if not isinstance(data, dict):
        raise ModelFormatError(f"{entity_name} payload must be a dictionary.")
    return data


def _validate_entity_evolve_keys(
    entity: Any,
    changes: Mapping[str, Any],
    immutable_fields: frozenset[str],
) -> None:
    """Reject read-only or unknown field names passed to EntityLifecycleMixin.evolve()."""
    valid_fields = {f.name for f in dataclasses.fields(entity)}
    for key in changes:
        if key in immutable_fields:
            raise ModelFormatError(
                f"Cannot mutate read-only field '{key}' on {entity.__class__.__name__}."
            )
        if key not in valid_fields:
            raise ModelFormatError(f"Unknown field '{key}' for {entity.__class__.__name__}.")


def _apply_note_updates(
    note: Note,
    *,
    text: str | None,
    title: str | None,
    note_type: NoteType | str | None,
    tags: list[str] | None,
) -> Note:
    """Apply optional field-level copy-on-write updates to a Note instance."""
    cur = note
    if text is not None:
        cur = cur.update_text(text)
    if title is not None:
        cur = cur.update_title(title)
    if note_type is not None:
        cur = cur.update_type(note_type)
    if tags is not None:
        cur = cur.update_tags(tags)
    return cur


def _matches_note_filters(
    note: Note,
    *,
    sub: str | None,
    resolved_type: NoteType | None,
    clean_tag: str | None,
) -> bool:
    """Return True if a single Note satisfies all active filter predicates."""
    if resolved_type is not None and note.note_type != resolved_type:
        return False
    if clean_tag is not None and clean_tag not in [t.lower() for t in note.tags]:
        return False
    if sub is None:
        return True
    in_text = sub in note.text.lower()
    in_title = bool(note.title and sub in note.title.lower())
    return in_text or in_title


def _filter_notes(
    notes: list[Note],
    *,
    text: str | None,
    resolved_type: NoteType | None,
    tag: str | None,
) -> list[Note]:
    """Filter embedded notes by optional note_type, tag, and text substring."""
    clean_tag = tag.strip().lower() if tag is not None else None
    sub = text.strip().lower() if text is not None else None
    return [
        n
        for n in notes
        if _matches_note_filters(n, sub=sub, resolved_type=resolved_type, clean_tag=clean_tag)
    ]


class EntityLifecycleMixin(IntrospectableMixin):
    """Reusable lifecycle, dirty-tracking, copy-on-write evolve(), and note mixin."""

    _IMMUTABLE_FIELDS: ClassVar[frozenset[str]] = frozenset({"id", "_dirty"})
    _URN_PATTERN: ClassVar[re.Pattern[str] | None] = None
    _URN_FORMAT_HINT: ClassVar[str | None] = None

    id: Any
    audit: AuditStamp
    tombstone: Any
    notes: list[Note]
    _dirty: bool

    # ==========================================================================
    # SECTION 1: DIRTY TRACKING & COPY-ON-WRITE EVOLUTION
    # ==========================================================================

    @property
    def is_dirty(self) -> bool:
        """Return True if entity has unpersisted in-memory modifications."""
        return self._dirty

    def mark_clean(self) -> Self:
        """Return an immutable copy marking entity as clean (persisted to storage)."""
        if not self._dirty:
            return self
        return cast(Self, replace(cast(Any, self), _dirty=False))

    def mark_dirty(self) -> Self:
        """Return an immutable copy marking entity as modified in working memory."""
        if self._dirty:
            return self
        return cast(Self, replace(cast(Any, self), _dirty=True))

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce field updates for evolve(); subclasses override and delegate via super()."""
        resolved = dict(changes)
        if "notes" in resolved and isinstance(resolved["notes"], list):
            resolved["notes"] = list(resolved["notes"])
        return resolved

    def evolve(self, **changes: Any) -> Self:
        """Return a validated copy-on-write snapshot with coerced updates, audit touch, and dirty flag."""
        if not changes:
            return self
        _validate_entity_evolve_keys(self, changes, self._IMMUTABLE_FIELDS)
        resolved = self._coerce_evolve_changes(dict(changes))
        if all(resolved[k] == getattr(self, k) for k in resolved):
            return self
        if "audit" not in resolved:
            resolved["audit"] = self.audit.touch(IsoTimestamp(utc_now_iso()))
        resolved["_dirty"] = True
        return cast(Self, replace(cast(Any, self), **resolved))

    def update_urn(self, canonical_urn: str) -> Self:
        """Return a copy with validated canonical_urn, refreshed audit, and dirty flag."""
        urn_pattern = self._URN_PATTERN
        if not hasattr(self, "canonical_urn") or urn_pattern is None:
            raise ModelFormatError(
                f"{self.__class__.__name__} does not define a canonical_urn contract."
            )
        clean_urn = canonical_urn.strip() if canonical_urn else ""
        if not clean_urn or not urn_pattern.match(clean_urn):
            hint = f" Must match '{self._URN_FORMAT_HINT}'." if self._URN_FORMAT_HINT else ""
            raise ModelFormatError(f"Invalid canonical_urn format: '{clean_urn}'.{hint}")
        return self.evolve(canonical_urn=clean_urn)

    # ==========================================================================
    # SECTION 2: AUDIT ATTRIBUTE HELPERS
    # ==========================================================================

    @property
    def created_at(self) -> IsoTimestamp:
        """Expose record creation timestamp from audit stamp."""
        return self.audit.created_at

    @property
    def updated_at(self) -> IsoTimestamp:
        """Expose record updated timestamp from audit stamp."""
        return self.audit.updated_at

    @property
    def is_modified(self) -> bool:
        """Return True if updated_at timestamp is strictly after created_at."""
        return self.audit.updated_at.value > self.audit.created_at.value

    def touch(self, timestamp: IsoTimestamp | None = None) -> Self:
        """Return a copy with refreshed updated_at timestamp and dirty flag set."""
        new_ts = timestamp if timestamp is not None else IsoTimestamp(utc_now_iso())
        _logger.debug(
            "Touching entity lifecycle timestamp",
            details={"entity_id": str(self.id), "timestamp": str(new_ts)},
        )
        return cast(
            Self,
            replace(cast(Any, self), audit=self.audit.touch(new_ts), _dirty=True),
        )

    # ==========================================================================
    # SECTION 3: TOMBSTONE ATTRIBUTE HELPERS
    # ==========================================================================

    @property
    def is_deprecated(self) -> bool:
        """Expose deprecation status from tombstone."""
        return bool(self.tombstone.is_deprecated)

    @property
    def superseded_by(self) -> Any:
        """Expose superseding identifier if deprecated; None otherwise."""
        return self.tombstone.superseded_by

    def deprecate(
        self,
        superseded_by: Any = None,
        timestamp: IsoTimestamp | None = None,
    ) -> Self:
        """Return a copy marked as deprecated with optional successor reference."""
        now_ts = timestamp if timestamp is not None else IsoTimestamp(utc_now_iso())
        _logger.debug(
            "Deprecating entity",
            details={"entity_id": str(self.id), "superseded_by": str(superseded_by)},
        )
        new_tombstone = self.tombstone.retire(timestamp=now_ts, superseded_by=superseded_by)
        return cast(
            Self,
            replace(
                cast(Any, self),
                audit=self.audit.touch(now_ts),
                tombstone=new_tombstone,
                _dirty=True,
            ),
        )

    def restore(self, timestamp: IsoTimestamp | None = None) -> Self:
        """Return a copy with tombstone restored to active state."""
        now_ts = timestamp if timestamp is not None else IsoTimestamp(utc_now_iso())
        _logger.debug("Restoring deprecated entity", details={"entity_id": str(self.id)})
        target_tombstone_cls = type(self.tombstone)
        restored_tombstone = target_tombstone_cls(
            is_deprecated=False,
            deprecated_at=None,
            superseded_by=None,
        )
        return cast(
            Self,
            replace(
                cast(Any, self),
                audit=self.audit.touch(now_ts),
                tombstone=restored_tombstone,
                _dirty=True,
            ),
        )

    # ==========================================================================
    # SECTION 4: EMBEDDED NOTE CONTAINER HELPERS
    # ==========================================================================

    @property
    def has_notes(self) -> bool:
        """Return True if entity has at least one embedded research note."""
        return bool(self.notes)

    @property
    def note_count(self) -> int:
        """Return integer count of embedded research notes."""
        return len(self.notes)

    def add_note(
        self,
        text: str,
        note_type: NoteType | str = NoteType.GENERAL,
        title: str | None = None,
        sources: list[SourceID | str] | None = None,
        tags: list[str] | None = None,
    ) -> Self:
        """Return a copy with an embedded note appended, refreshed audit, and dirty flag."""
        existing_ids = [n.note_id for n in self.notes]
        max_seq = smart.max(str(k) for k in existing_ids)
        next_note_id = NoteID(smart.format(SmartIDPrefix.NOT, max_seq + 1, padding=6))

        _logger.debug(
            "Minting embedded note for entity",
            details={
                "entity_id": str(self.id),
                "note_id": str(next_note_id),
                "note_type": str(note_type),
            },
        )

        new_note = Note.create(
            note_id=next_note_id,
            note_type=note_type,
            text=text,
            title=title,
            sources=sources,
            tags=tags,
        )
        return cast(
            Self,
            replace(
                cast(Any, self),
                audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
                notes=[*self.notes, new_note],
                _dirty=True,
            ),
        )

    def update_note(
        self,
        note_id: NoteID | str,
        *,
        text: str | None = None,
        title: str | None = None,
        note_type: NoteType | str | None = None,
        tags: list[str] | None = None,
    ) -> Self:
        """Update an existing embedded note by NoteID, or return self if not found."""
        target_str = str(note_id).strip()
        updated_list: list[Note] = []
        modified = False

        for n in self.notes:
            if str(n.note_id) == target_str:
                updated_list.append(
                    _apply_note_updates(n, text=text, title=title, note_type=note_type, tags=tags)
                )
                modified = True
            else:
                updated_list.append(n)

        if not modified:
            return self

        return cast(
            Self,
            replace(
                cast(Any, self),
                audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
                notes=updated_list,
                _dirty=True,
            ),
        )

    def delete_note(self, note_id: NoteID | str) -> Self:
        """Return a copy removing target note without compacting sibling IDs."""
        target_str = str(note_id)
        filtered = [n for n in self.notes if str(n.note_id) != target_str]
        if len(filtered) == len(self.notes):
            _logger.debug(
                "Delete note no-op: note not found",
                details={"entity_id": str(self.id), "target_note_id": target_str},
            )
            return self

        _logger.debug(
            "Deleting embedded note from entity",
            details={"entity_id": str(self.id), "deleted_note_id": target_str},
        )
        return cast(
            Self,
            replace(
                cast(Any, self),
                audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
                notes=filtered,
                _dirty=True,
            ),
        )

    def get_note(self, note_id: NoteID | str) -> Note | None:
        """Retrieve a specific embedded note by NoteID or string identifier."""
        target_str = str(note_id)
        for n in self.notes:
            if str(n.note_id) == target_str:
                return n
        return None

    def find_notes(
        self,
        text: str | None = None,
        note_type: NoteType | str | None = None,
        tag: str | None = None,
        sort_by: Literal["id", "note_type", "updated_at", "title"] | None = None,
        reverse: bool = False,
    ) -> list[Note]:
        """Filter and sort embedded notes by text, note_type, tag, or field."""
        resolved_type = (
            coerce_model_enum(NoteType, note_type, field_name="note_type")
            if note_type is not None
            else None
        )
        results = _filter_notes(self.notes, text=text, resolved_type=resolved_type, tag=tag)

        if sort_by is not None:
            key_func = _NOTE_SORT_KEYS.get(sort_by)
            if key_func is not None:
                results.sort(key=key_func, reverse=reverse)

        return results

    # ==========================================================================
    # SECTION 5: SERIALIZATION HELPERS
    # ==========================================================================

    def to_dict(self) -> dict[str, Any]:
        """Serialize entity lifecycle properties and embedded notes to a dictionary."""
        return {
            "id": str(self.id),
            "audit": self.audit.to_dict(),
            "tombstone": {
                "is_deprecated": self.tombstone.is_deprecated,
                "deprecated_at": (
                    str(self.tombstone.deprecated_at)
                    if self.tombstone.deprecated_at is not None
                    else None
                ),
                "superseded_by": (
                    str(self.tombstone.superseded_by)
                    if self.tombstone.superseded_by is not None
                    else None
                ),
            },
            "notes": [n.to_dict() for n in self.notes],
        }


# ==============================================================================
# SECTION 6: CANONICAL CONCRETE ENTITY NODES
# ==============================================================================


@dataclass(
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class BaseEntity[ID_T: AtomID](EntityLifecycleMixin):
    """Generic archival entity node composing identity, audit, tombstone, notes, and dirty flag."""

    id: ID_T = Field(..., description="Canonical strongly-typed domain identifier.")
    audit: AuditStamp = Field(..., description="Lifecycle audit metadata.")
    tombstone: Tombstone[ID_T] = Field(
        default_factory=Tombstone,
        description="Lifecycle deprecation and supersession status.",
    )
    notes: list[Note] = Field(
        default_factory=list,
        description="Associated embedded archival research note value objects.",
    )
    _dirty: bool = Field(
        default=False,
        description="True if entity has unpersisted state changes in working memory.",
    )

    def __post_init__(self) -> None:
        """Enforce identity and supersession type alignment."""
        if self.tombstone.superseded_by is not None and not isinstance(
            self.tombstone.superseded_by, type(self.id)
        ):
            raise TypeError(
                f"superseded_by type mismatch: expected {type(self.id).__name__}, "
                f"got {type(self.tombstone.superseded_by).__name__}."
            )

    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}(id={self.id!r}, audit={self.audit!r}, "
            f"tombstone={self.tombstone!r}, notes={self.notes!r})"
        )


@dataclass(
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class BaseEntityGUID(EntityLifecycleMixin):
    """Archival digital asset entity identified by a UUIDv4 surrogate identifier."""

    id: str = Field(..., description="Canonical lowercase RFC 4122 UUIDv4 surrogate identifier.")
    audit: AuditStamp = Field(..., description="Lifecycle audit metadata.")
    tombstone: Tombstone[Any] = Field(
        default_factory=Tombstone,
        description="Lifecycle deprecation and supersession status.",
    )
    notes: list[Note] = Field(
        default_factory=list,
        description="Associated embedded archival research note value objects.",
    )
    _dirty: bool = Field(
        default=False,
        description="True if entity has unpersisted state changes in working memory.",
    )

    def __post_init__(self) -> None:
        """Enforce strict lowercase RFC 4122 UUIDv4 identity and supersession type alignment."""
        if not UUID_V4_REGEX.match(self.id):
            raise ModelFormatError(
                f"BaseEntityGUID 'id' must be a valid lowercase RFC 4122 UUIDv4, got '{self.id}'.",
                error_code="ERR_MODEL_FORMAT",
                details={"id": self.id},
            )
        if self.tombstone.superseded_by is not None and not isinstance(
            self.tombstone.superseded_by, str
        ):
            raise TypeError(
                f"superseded_by type mismatch: expected str, "
                f"got {type(self.tombstone.superseded_by).__name__}."
            )

    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}(id={self.id!r}, audit={self.audit!r}, "
            f"tombstone={self.tombstone!r}, notes={self.notes!r})"
        )
