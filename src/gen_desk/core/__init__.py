"""Path: src/gen_desk/core/__init__.py

Core infrastructure, configuration, error contracts, and runtime introspection.

Operational Role:
    Unified public export facade for foundational framework classes:
    AppConfig, DatabaseConfig, LoggingConfig, structured exceptions,
    introspective mixins, logging services, temporal formatters, cryptographic
    hashing, controlled vocabulary enums, domain constants, and canonical
    regex/type guard primitives.
"""

from __future__ import annotations

from gen_desk.core import constants, enums
from gen_desk.core.config import (
    AppConfig,
    DatabaseConfig,
    ImmutableBaseModel,
    LoggingConfig,
)
from gen_desk.core.dates import (
    calculate_age_years,
    format_utc_timestamp,
    parse_iso_date_parts,
    parse_iso_timestamp,
    utc_now_iso,
    utc_today_iso,
    validate_iso_date,
    validate_iso_timestamp,
)
from gen_desk.core.errors import (
    ConfigError,
    ConfigParseError,
    ConfigValidationError,
    GenealogyDeskError,
    ModelError,
    ModelFormatError,
    ModelPrefixMismatchError,
    ModelRangeError,
)
from gen_desk.core.hashes import (
    is_valid_sha256,
    sha256_bytes,
    sha256_file,
    sha256_text,
)
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.core.logging import (
    ConsoleFormatter,
    GDALogger,
    JsonFormatter,
)
from gen_desk.core.types import (
    ALPHA_FILTER_PATTERN,
    ALPHA_FILTER_REGEX,
    ANY_WHITESPACE_PATTERN,
    ANY_WHITESPACE_REGEX,
    ATOM_ID_PATTERN,
    ATOM_ID_REGEX,
    ENCLOSING_PUNCTUATION_PATTERN,
    ENCLOSING_PUNCTUATION_REGEX,
    ENTITY_ID_PATTERNS,
    ENTITY_ID_REGEXES,
    ENTITY_URN_PATTERNS,
    ENTITY_URN_REGEXES,
    ENUM_KEY_SEPARATOR_PATTERN,
    ENUM_KEY_SEPARATOR_REGEX,
    ISO_DATE_FMT,
    ISO_DATE_PATTERN,
    ISO_DATE_REGEX,
    ISO_MONTH_FMT,
    ISO_TIMESTAMP_FMT,
    ISO_TIMESTAMP_PATTERN,
    ISO_TIMESTAMP_REGEX,
    ISO_YEAR_FMT,
    NEWS_CATEGORY_PATTERN,
    NEWS_CATEGORY_REGEX,
    NUMERIC_ISO_CANDIDATE_PATTERN,
    NUMERIC_ISO_CANDIDATE_REGEX,
    PUB_CODE_PATTERN,
    PUB_CODE_REGEX,
    REPLACE_CHARACTERS_PATTERN,
    REPLACE_CHARACTERS_REGEX,
    SHA256_PATTERN,
    SHA256_REGEX,
    SLUG_COLON_DELIM_PATTERN,
    SLUG_COLON_DELIM_REGEX,
    SLUG_NON_ALPHANUM_PATTERN,
    SLUG_NON_ALPHANUM_REGEX,
    SMART_ID_PATTERN,
    SMART_ID_REGEX,
    SQL_IDENTIFIER_PATTERN,
    SQL_IDENTIFIER_REGEX,
    URN_BASE_PATTERN,
    URN_BASE_REGEX,
    URN_CLEAN_TOKEN_PATTERN,
    URN_CLEAN_TOKEN_REGEX,
    URN_PATTERNS,
    URN_REGEXES,
    UUID_V4_PATTERN,
    UUID_V4_REGEX,
    is_finite_number,
    is_strict_int,
)

__version__ = "1.0.1+build.1"

__all__ = [
    "ALPHA_FILTER_PATTERN",  # types.py
    "ALPHA_FILTER_REGEX",  # types.py
    "ANY_WHITESPACE_PATTERN",  # types.py
    "ANY_WHITESPACE_REGEX",  # types.py
    "ATOM_ID_PATTERN",  # types.py
    "ATOM_ID_REGEX",  # types.py
    "AppConfig",  # config/
    "ConfigError",  # errors.py
    "ConfigParseError",  # errors.py
    "ConfigValidationError",  # errors.py
    "ConsoleFormatter",  # logging.py
    "DatabaseConfig",  # config/
    "ENCLOSING_PUNCTUATION_PATTERN",  # types.py
    "ENCLOSING_PUNCTUATION_REGEX",  # types.py
    "ENTITY_ID_PATTERNS",  # types.py
    "ENTITY_ID_REGEXES",  # types.py
    "ENTITY_URN_PATTERNS",  # types.py
    "ENTITY_URN_REGEXES",  # types.py
    "ENUM_KEY_SEPARATOR_PATTERN",  # types.py
    "ENUM_KEY_SEPARATOR_REGEX",  # types.py
    "GDALogger",  # logging.py
    "GenealogyDeskError",  # errors.py
    "ISO_DATE_FMT",  # types.py
    "ISO_DATE_PATTERN",  # types.py
    "ISO_DATE_REGEX",  # types.py
    "ISO_MONTH_FMT",  # types.py
    "ISO_TIMESTAMP_FMT",  # types.py
    "ISO_TIMESTAMP_PATTERN",  # types.py
    "ISO_TIMESTAMP_REGEX",  # types.py
    "ISO_YEAR_FMT",  # types.py
    "ImmutableBaseModel",  # config/
    "IntrospectableMixin",  # introspectable.py
    "JsonFormatter",  # logging.py
    "LoggingConfig",  # config/
    "ModelError",  # errors.py
    "ModelFormatError",  # errors.py
    "ModelPrefixMismatchError",  # errors.py
    "ModelRangeError",  # errors.py
    "NEWS_CATEGORY_PATTERN",  # types.py
    "NEWS_CATEGORY_REGEX",  # types.py
    "NUMERIC_ISO_CANDIDATE_PATTERN",  # types.py
    "NUMERIC_ISO_CANDIDATE_REGEX",  # types.py
    "PUB_CODE_PATTERN",  # types.py
    "PUB_CODE_REGEX",  # types.py
    "REPLACE_CHARACTERS_PATTERN",  # types.py
    "REPLACE_CHARACTERS_REGEX",  # types.py
    "SHA256_PATTERN",  # types.py
    "SHA256_REGEX",  # types.py
    "SLUG_COLON_DELIM_PATTERN",  # types.py
    "SLUG_COLON_DELIM_REGEX",  # types.py
    "SLUG_NON_ALPHANUM_PATTERN",  # types.py
    "SLUG_NON_ALPHANUM_REGEX",  # types.py
    "SMART_ID_PATTERN",  # types.py
    "SMART_ID_REGEX",  # types.py
    "SQL_IDENTIFIER_PATTERN",  # types.py
    "SQL_IDENTIFIER_REGEX",  # types.py
    "URN_BASE_PATTERN",  # types.py
    "URN_BASE_REGEX",  # types.py
    "URN_CLEAN_TOKEN_PATTERN",  # types.py
    "URN_CLEAN_TOKEN_REGEX",  # types.py
    "URN_PATTERNS",  # types.py
    "URN_REGEXES",  # types.py
    "UUID_V4_PATTERN",  # types.py
    "UUID_V4_REGEX",  # types.py
    "calculate_age_years",  # dates.py
    "constants",  # constants/
    "enums",  # enums/
    "format_utc_timestamp",  # dates.py
    "is_finite_number",  # types.py
    "is_strict_int",  # types.py
    "is_valid_sha256",  # hashes.py
    "parse_iso_date_parts",  # dates.py
    "parse_iso_timestamp",  # dates.py
    "sha256_bytes",  # hashes.py
    "sha256_file",  # hashes.py
    "sha256_text",  # hashes.py
    "utc_now_iso",  # dates.py
    "utc_today_iso",  # dates.py
    "validate_iso_date",  # dates.py
    "validate_iso_timestamp",  # dates.py
]
