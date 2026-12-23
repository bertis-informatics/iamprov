"""Convert between decoded histories and the per-record JSON storage format."""

import json
import math
from collections.abc import Callable
from typing import Any

_COLLECTIONS = ("entities", "activities", "functions", "environments", "runtimes")


def _check_json(value: object, path: str) -> None:
    """Prevent silent coercion of dictionary keys, tuples and non-finite numbers."""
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


def _encode(record: object, path: str) -> str:
    if not isinstance(record, dict):
        raise ValueError(f"{path}: expected a record dictionary")
    _check_json(record, path)
    return json.dumps(record, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _decode(stored: object, path: str) -> dict[str, Any]:
    if not isinstance(stored, str):
        raise ValueError(f"{path}: expected a JSON string")
    try:
        record = json.loads(stored)
    except ValueError as exc:
        raise ValueError(f"{path}: invalid JSON: {exc}") from exc
    if not isinstance(record, dict):
        raise ValueError(f"{path}: expected a JSON object")
    _check_json(record, path)
    return record


def _convert(history: dict[str, Any], convert: Callable[[object, str], object]) -> dict[str, Any]:
    result = history.copy()
    for collection in _COLLECTIONS:
        records = history[collection]
        if not isinstance(records, dict):
            raise ValueError(f"{collection}: expected a record map")
        result[collection] = {
            key: convert(value, f"{collection}[{key!r}]") for key, value in records.items()
        }
    return result


def encode_history(history: dict[str, Any]) -> dict[str, Any]:
    """Encode each complete record once, leaving head and schema_version readable."""
    return _convert(history, _encode)


def decode_history(stored: dict[str, Any]) -> dict[str, Any]:
    """Decode the five record collections without performing structural validation."""
    return _convert(stored, _decode)


def decode_record(stored: dict[str, Any], collection: str, record_id: str) -> dict[str, Any]:
    """Read only the requested record. Missing collections and IDs raise KeyError."""
    if collection not in _COLLECTIONS:
        raise KeyError(collection)
    return _decode(stored[collection][record_id], f"{collection}[{record_id!r}]")
