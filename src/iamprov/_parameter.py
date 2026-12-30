"""Convert bound Python arguments to the parameter map of an Activity."""

import json
import math
from collections.abc import Iterable, Iterator, Mapping
from typing import NotRequired, TypedDict

import numpy as np
from anndata import AnnData
from pandas import DataFrame, Series
from scipy.sparse import issparse

from ._dataset import is_dataset
from ._lineage import EntityReference

_INLINE_LIMIT = 10 * 1024

type Parameter = dict[str, object]
type ArgumentPath = tuple[str | int, ...]


class FileMetadata(TypedDict):
    path: str
    is_directory: bool
    size_bytes: NotRequired[int]


def _type_name(value: object) -> str:
    cls = type(value)
    if isinstance(value, DataFrame):
        return "pandas.DataFrame"
    if isinstance(value, Series):
        return "pandas.Series"
    if issparse(value):
        return f"scipy.sparse.{cls.__name__}"
    return f"{cls.__module__}.{cls.__qualname__}"


def _metadata(value: object) -> Parameter:
    # SciPy DOK matrices and arrays also inherit from dict.
    if isinstance(value, (list, tuple, dict)) and not issparse(value):
        return {"shape": [len(value)]}
    fields: Parameter = {}
    shape = getattr(value, "shape", None)
    if shape is not None and not isinstance(value, str):
        fields["shape"] = [int(size) for size in shape]
    # A DataFrame may have a column named "dtype", but has no single dtype.
    if not isinstance(value, DataFrame):
        dtype = getattr(value, "dtype", None)
        if dtype is not None:
            fields["dtype"] = str(dtype)
    return fields


class _Summarize(Exception):
    """A value cannot be represented inline for the given ParameterReason."""


class _KeyCollision(ValueError):
    """Two input keys would overwrite each other in the recorded dictionary."""


def _recorded_keys(mapping: Mapping[object, object]) -> dict[str, str | int] | None:
    """Map recorded names back to the original keys used for lookup and hashing."""
    keys: dict[str, str | int] = {}
    supported = True
    for key in mapping:
        if isinstance(key, str):
            name = str.__str__(key)
        elif isinstance(key, int) and not isinstance(key, bool):
            name = int.__repr__(key)
        else:
            supported = False
            continue
        if name in keys:
            raise _KeyCollision(f"Dictionary keys {keys[name]!r} and {key!r} both map to {name!r}")
        keys[name] = key
    return keys if supported else None


def _inline_scalar(value: object, *, nested: bool) -> object:
    """Convert literals without confusing special values with ordinary strings."""
    if value is None:
        return None
    if isinstance(value, str):
        # A str-based Enum can override __str__ with its display name.
        return str.__str__(value)
    if isinstance(value, (complex, np.complexfloating, np.datetime64, np.timedelta64)):
        if nested:
            raise _Summarize("non_json_serializable")
        return str(value)
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        number = float(value)
        if math.isfinite(number):
            return number
        if nested:
            raise _Summarize("non_json_serializable")
        if math.isnan(number):
            return "NaN"
        return "Infinity" if number > 0 else "-Infinity"
    raise _Summarize("non_json_serializable")


def _inline(value: object, ancestors: tuple[int, ...]) -> object:
    """Count compact JSON bytes while converting, stopping at the first summary reason."""
    # Reserve one byte (a JSON zero) for each value, starting with the root.
    # Each conversion charges only the extra bytes beyond that reservation.
    remaining = _INLINE_LIMIT - 1

    def consume(size: int) -> None:
        nonlocal remaining
        remaining -= size
        if remaining < 0:
            raise _Summarize("size_limit_exceeded")

    def scalar_size(scalar: object) -> int:
        # Each character needs at least one byte, plus the two JSON quotes.
        if isinstance(scalar, str) and len(scalar) + 1 > remaining:
            raise _Summarize("size_limit_exceeded")
        encoded = json.dumps(scalar, ensure_ascii=False, allow_nan=False)
        return len(encoded.encode("utf-8"))

    def convert(item: object, parents: tuple[int, ...], *, nested: bool) -> object:
        if id(item) in parents:
            raise _Summarize("serialization_error")
        if isinstance(item, dict) and not issparse(item):
            keys = _recorded_keys(item)
            if keys is None:
                raise _Summarize("non_string_keys")
            # {"a":0,"b":0} costs three extra bytes per entry, plus the quoted keys.
            consume(max(1, 3 * len(item)))
            for name in keys:
                consume(scalar_size(name))
            parents = (*parents, id(item))
            return {name: convert(item[key], parents, nested=True) for name, key in keys.items()}
        if isinstance(item, (np.ndarray, np.void)) and item.dtype.names is not None:
            raise _Summarize("type_policy")
        if isinstance(item, (list, tuple, np.ndarray)):
            parents = (*parents, id(item))
            if isinstance(item, np.ndarray):
                nested = nested or item.dtype.hasobject
                if item.ndim == 0:
                    return convert(item[()], parents, nested=nested)
                # Even a flat array of single digits needs brackets and commas.
                if 2 * item.size > remaining:
                    raise _Summarize("size_limit_exceeded")
            else:
                nested = True
            # [0,0] costs two extra bytes per child. Empty brackets cost one extra byte.
            consume(max(1, 2 * len(item)))
            return [convert(child, parents, nested=nested) for child in item]
        scalar = _inline_scalar(item, nested=nested)
        consume(scalar_size(scalar) - 1)
        return scalar

    return convert(value, ancestors, nested=False)


def _value_parameter(
    value: object, hash_result: Mapping[str, object], ancestors: tuple[int, ...]
) -> Parameter:
    name = _type_name(value)
    summarize = isinstance(value, (DataFrame, Series)) or issparse(value)
    if (
        not summarize
        and value is not None
        and not isinstance(
            value, (str, int, float, complex, list, tuple, dict, np.generic, np.ndarray)
        )
    ):
        return {"kind": "unsupported", "type": name, "reason": "unsupported_type"}

    try:
        metadata = _metadata(value)
    except (AttributeError, TypeError, ValueError, OverflowError):
        return {"kind": "unsupported", "type": name, "reason": "serialization_error"}

    try:
        if summarize:
            raise _Summarize("type_policy")
        literal = _inline(value, ancestors)
        return {"kind": "literal", "type": name, "value": literal, **metadata}
    except _Summarize as exc:
        reason = str(exc)
    except _KeyCollision:
        raise
    except (ValueError, TypeError, OverflowError, RecursionError):
        reason = "serialization_error"

    return {
        "kind": "summary",
        "type": name,
        "reason": reason,
        "hash": dict(hash_result),
        **metadata,
    }


def iter_datasets(value: object, ancestors: tuple[int, ...] = ()) -> Iterator[object]:
    """Visit each container once per search. Parameter roles are recorded separately."""
    return _iter_datasets(value, dict.fromkeys(ancestors))


def _iter_datasets(value: object, visited: dict[int, object]) -> Iterator[object]:
    if id(value) in visited:
        return
    if is_dataset(value):
        yield value
        return

    children: Iterable[object]
    if isinstance(value, dict) and not issparse(value):
        children = value.values()
    elif isinstance(value, (list, tuple)):
        children = value
    elif isinstance(value, np.ndarray) and value.dtype.hasobject:
        children = value.flat
    elif isinstance(value, np.void) and value.dtype.hasobject and value.dtype.names:
        children = (value[key] for key in value.dtype.names)
    else:
        return

    # Keep temporary NumPy row views alive so later rows cannot reuse their IDs.
    visited[id(value)] = value
    for child in children:
        yield from _iter_datasets(child, visited)


def serialize_parameters(
    arguments: Mapping[str, object],
    *,
    entities: Mapping[int, EntityReference] | None = None,
    files: Mapping[str, FileMetadata] | None = None,
    hashes: Mapping[ArgumentPath, Mapping[str, object]] | None = None,
) -> dict[str, Parameter]:
    """Convert the result of _bind_arguments() without inspecting files or hashing inputs.

    Key entities by id(dataset), files by declared argument name and hash results by
    original argument path, e.g. ("datasets", 0, "matrix"). Integer dictionary keys
    become strings only in the recorded value. Omit hashes when hashing is disabled.
    """
    references = entities or {}
    sources = files or {}
    results = hashes or {}

    def convert(
        value: object,
        path: ArgumentPath,
        ancestors: tuple[int, ...],
        source: FileMetadata | None = None,
    ) -> Parameter:
        if is_dataset(value):
            reference = references.get(id(value))
            if reference is None:
                raise ValueError(f"Missing entity reference for {path!r}")
            return {
                "kind": "entity",
                "type": "anndata.AnnData" if isinstance(value, AnnData) else "mudata.MuData",
                "entity_id": reference["entity_id"],
                "continuity": reference["continuity"],
            }

        if next(iter_datasets(value, ancestors), None) is not None:
            ancestors = (*ancestors, id(value))
            items = value
            if isinstance(value, np.void) and value.dtype.names:
                items = {key: value[key] for key in value.dtype.names}
            elif isinstance(value, np.ndarray) and value.ndim == 0:
                items = [value[()]]
            if isinstance(items, dict):
                keys = _recorded_keys(items)
                if keys is None:
                    raise ValueError(f"Expected str or int keys for collection at {path!r}")
                children = {
                    name: convert(items[key], (*path, key), ancestors) for name, key in keys.items()
                }
                return {"kind": "collection", "type": _type_name(value), "value": children}
            if isinstance(items, (list, tuple, np.ndarray)):
                elements = [convert(item, (*path, i), ancestors) for i, item in enumerate(items)]
                return {"kind": "collection", "type": _type_name(value), "value": elements}

        hash_result = results.get(path, {"status": "disabled"})
        if source is not None:
            return {
                "kind": "file",
                "type": _type_name(value),
                "file": dict(source),
                "hash": dict(hash_result),
            }
        return _value_parameter(value, hash_result, ancestors)

    return {
        name: convert(value, (name,), (), sources.get(name)) for name, value in arguments.items()
    }
