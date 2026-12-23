"""Structural validation for decoded provenance dictionaries."""

import json
from datetime import datetime
from functools import cache
from importlib.resources import files
from pathlib import PurePosixPath, PureWindowsPath

from jsonschema import Draft201909Validator, FormatChecker
from jsonschema.exceptions import best_match

from .serialization import _check_json


@cache
def _validator() -> Draft201909Validator:
    resource = files("iamprov") / "schema" / "iamprov.schema.json"
    schema = json.loads(resource.read_text(encoding="utf-8"))
    formats = FormatChecker(formats=[])

    @formats.checks("date-time", raises=ValueError)
    def valid_timestamp(value: object) -> bool:
        if isinstance(value, str):
            # The schema pattern enforces UTC and six fractional digits.
            datetime.fromisoformat(value)
        return True

    @formats.checks("absolute-path")
    def absolute_path(value: object) -> bool:
        if not isinstance(value, str):
            return True
        return PurePosixPath(value).is_absolute() or PureWindowsPath(value).is_absolute()

    return Draft201909Validator(schema, format_checker=formats)


def validate_structure(history: object) -> None:
    """Raise ValueError at the first invalid field. IDs are not resolved here."""
    _check_json(history, "$")
    error = next(_validator().iter_errors(history), None)
    if error is not None:
        # Follow the matching branch of list-or-map constraints where possible.
        detail = best_match([error]) or error
        raise ValueError(f"{detail.json_path}: {detail.message}") from detail
