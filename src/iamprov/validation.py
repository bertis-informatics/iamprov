"""Structural validation for provenance dictionaries."""

import json
import math
from functools import cache
from importlib.resources import files

from jsonschema import Draft201909Validator
from jsonschema.exceptions import ValidationError


@cache
def _validator() -> Draft201909Validator:
    resource = files("iamprov") / "schema" / "iamprov.schema.json"
    schema = json.loads(resource.read_text(encoding="utf-8"))
    return Draft201909Validator(schema)


def _check_json(value: object, path: str) -> None:
    """Check that Python input is JSON-compatible, including opaque literal values."""
    if isinstance(value, dict):
        for key, child in value.items():
            if not isinstance(key, str):
                raise ValueError(f"{path}: expected a string key, got {key!r}")
            _check_json(child, f"{path}[{key!r}]")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _check_json(item, f"{path}[{index}]")
    elif isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{path}: expected a finite number")
    elif value is not None and not isinstance(value, str | int | bool):
        raise ValueError(f"{path}: {type(value).__name__} is not a JSON value")


def _error_detail(error: ValidationError) -> ValidationError:
    """Report a nested error when only one anyOf branch matches the type and constants."""
    while error.validator == "anyOf" and error.context:
        excluded = {
            child.schema_path[0]
            for child in error.context
            if child.validator == "const" or (child.validator == "type" and not child.path)
        }
        candidates = [child for child in error.context if child.schema_path[0] not in excluded]
        if len({child.schema_path[0] for child in candidates}) != 1:
            break
        error = candidates[0]
    return error


def validate_structure(history: object) -> None:
    """Raise ValueError at the first invalid field. IDs are not resolved here."""
    _check_json(history, "$")
    error = next(_validator().iter_errors(history), None)
    if error is not None:
        detail = _error_detail(error)
        raise ValueError(f"{detail.json_path}: {detail.message}") from detail
