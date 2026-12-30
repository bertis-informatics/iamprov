"""Check conversion of bound arguments to provenance parameters."""

import json
from collections.abc import Iterator
from enum import Enum
from typing import Any

import numpy as np
import pytest
from anndata import AnnData
from pandas import DataFrame, Series
from scipy.sparse import csr_matrix

import iamprov as pv
from iamprov import validate_structure
from iamprov._dataset import iter_datasets
from iamprov._lineage import EntityReference
from iamprov._parameter import FileMetadata, serialize_parameters


def test_parameter_map(history: dict[str, Any]) -> None:
    arguments = {"method": "quantile", "axis": 1}
    parameters = serialize_parameters(arguments)

    assert parameters.keys() == arguments.keys()
    activity = next(iter(history["activities"].values()))
    activity["parameters"] = parameters
    validate_structure(history)


_TIMESTAMP = "2025-03-12T00:00:00.000000123"


class _Mode(str, Enum):  # noqa: UP042 - StrEnum would not exercise Enum.__str__.
    QUANTILE = "quantile"


@pytest.mark.parametrize(
    ("value", "expected", "metadata"),
    [
        pytest.param(None, None, {}, id="none"),
        pytest.param(True, True, {}, id="bool"),
        pytest.param(42, 42, {}, id="int"),
        pytest.param(0.25, 0.25, {}, id="float"),
        pytest.param("정량", "정량", {}, id="str"),
        pytest.param(_Mode.QUANTILE, "quantile", {}, id="str-enum"),
        pytest.param(
            [_Mode.QUANTILE, "_Mode.QUANTILE"],
            ["quantile", "_Mode.QUANTILE"],
            {"shape": [2]},
            id="nested-str-enum",
        ),
        pytest.param([], [], {"shape": [0]}, id="empty-list"),
        pytest.param([1, (2, 3)], [1, [2, 3]], {"shape": [2]}, id="list"),
        pytest.param((1, 2), [1, 2], {"shape": [2]}, id="tuple"),
        pytest.param({"x": None}, {"x": None}, {"shape": [1]}, id="dict"),
        pytest.param(
            {1: [{-2: "mean"}], "01": "median"},
            {"1": [{"-2": "mean"}], "01": "median"},
            {"shape": [2]},
            id="integer-keys",
        ),
        pytest.param(1 + 2j, "(1+2j)", {}, id="complex"),
        pytest.param(float("nan"), "NaN", {}, id="nan"),
        pytest.param(float("inf"), "Infinity", {}, id="positive-infinity"),
        pytest.param(float("-inf"), "-Infinity", {}, id="negative-infinity"),
        pytest.param(np.bool_(False), False, {"dtype": "bool", "shape": []}, id="numpy-bool"),
        pytest.param(np.int64(-7), -7, {"dtype": "int64", "shape": []}, id="numpy-int"),
        pytest.param(np.uint64(7), 7, {"dtype": "uint64", "shape": []}, id="numpy-uint"),
        pytest.param(np.float32(0.25), 0.25, {"dtype": "float32", "shape": []}, id="numpy-float"),
        pytest.param(np.str_("정량"), "정량", {"dtype": str(np.dtype("U2"))}, id="numpy-str"),
        pytest.param(
            np.complex64(1 + 2j),
            "(1+2j)",
            {"dtype": "complex64", "shape": []},
            id="numpy-complex",
        ),
        pytest.param(
            np.datetime64(_TIMESTAMP),
            _TIMESTAMP,
            {"dtype": "datetime64[ns]", "shape": []},
            id="datetime64",
        ),
        pytest.param(
            np.timedelta64(3, "h"),
            "3 hours",
            {"dtype": "timedelta64[h]", "shape": []},
            id="timedelta64",
        ),
        pytest.param(
            np.datetime64("NaT", "ns"),
            "NaT",
            {"dtype": "datetime64[ns]", "shape": []},
            id="datetime-nat",
        ),
        pytest.param(
            np.timedelta64("NaT", "ns"),
            "NaT",
            {"dtype": "timedelta64[ns]", "shape": []},
            id="timedelta-nat",
        ),
        pytest.param(
            np.array(7, dtype=np.int32),
            7,
            {"dtype": "int32", "shape": []},
            id="zero-dimensional-array",
        ),
        pytest.param(
            np.zeros((2, 3)),
            [[0.0, 0.0, 0.0], [0.0, 0.0, 0.0]],
            {"dtype": "float64", "shape": [2, 3]},
            id="matrix",
        ),
        pytest.param(
            np.array([[1.0, np.nan], [np.inf, -np.inf]]),
            [[1.0, "NaN"], ["Infinity", "-Infinity"]],
            {"dtype": "float64", "shape": [2, 2]},
            id="nonfinite-array",
        ),
        pytest.param(
            np.array([1, "x", None], dtype=object),
            [1, "x", None],
            {"dtype": "object", "shape": [3]},
            id="object-array",
        ),
    ],
)
def test_literal_values(value: object, expected: object, metadata: dict[str, object]) -> None:
    parameter = serialize_parameters({"x": value})["x"]

    assert parameter == {
        "kind": "literal",
        "type": f"{type(value).__module__}.{type(value).__qualname__}",
        "value": expected,
        **metadata,
    }
    assert type(parameter["value"]) is type(expected)


@pytest.mark.parametrize(
    ("dataset_type", "reference"),
    [
        pytest.param("anndata.AnnData", {"entity_id": "E1", "continuity": "initial"}, id="anndata"),
        pytest.param("mudata.MuData", {"entity_id": "E2", "continuity": "initial"}, id="mudata"),
    ],
)
def test_entity_parameters(dataset_type: str, reference: EntityReference) -> None:
    data = AnnData(shape=(3, 4))
    if dataset_type == "mudata.MuData":
        data = pytest.importorskip("mudata").MuData({"peptide": data})

    parameters = serialize_parameters({"data": data}, entities={id(data): reference})

    assert parameters["data"] == {"kind": "entity", "type": dataset_type, **reference}


_SOURCE: FileMetadata = {"path": "/data/input.csv", "is_directory": False, "size_bytes": 0}
_DIRECTORY: FileMetadata = {"path": "/data", "is_directory": True}
_DIGEST = {"status": "completed", "policy_version": "1", "digest": "a" * 64, "duration_seconds": 1}


@pytest.mark.parametrize(
    ("value", "source", "digest"),
    [
        pytest.param("input.csv", _SOURCE, _DIGEST, id="file"),
        pytest.param("data", _DIRECTORY, None, id="directory"),
        pytest.param("input.csv", None, None, id="path-string"),
    ],
)
def test_file_parameters(
    value: str, source: FileMetadata | None, digest: dict[str, object] | None
) -> None:
    parameters = serialize_parameters(
        {"path": value},
        files={"path": source} if source is not None else None,
        hashes={("path",): digest} if digest is not None else None,
    )

    if source is None:
        assert parameters["path"] == {"kind": "literal", "type": "builtins.str", "value": value}
    else:
        assert parameters["path"] == {
            "kind": "file",
            "type": "builtins.str",
            "file": source,
            "hash": digest or {"status": "disabled"},
        }


_FAILURE = {"status": "failed", "failure_reason": "unavailable", "duration_seconds": 0}
_ROW_DTYPE = np.dtype([("x", "i4")])


@pytest.mark.parametrize(
    ("value", "value_type", "reason", "metadata", "hash_result"),
    [
        pytest.param(
            DataFrame({"x": [1]}),
            "pandas.DataFrame",
            "type_policy",
            {"shape": [1, 1]},
            None,
            id="dataframe",
        ),
        pytest.param(
            Series([1], dtype="int64"),
            "pandas.Series",
            "type_policy",
            {"dtype": "int64", "shape": [1]},
            None,
            id="series",
        ),
        pytest.param(
            csr_matrix((2, 3)),
            "scipy.sparse.csr_matrix",
            "type_policy",
            {"dtype": "float64", "shape": [2, 3]},
            None,
            id="sparse",
        ),
        pytest.param(
            {"weights": np.zeros(5120)},
            "builtins.dict",
            "size_limit_exceeded",
            {"shape": [1]},
            None,
            id="oversized-nested-array",
        ),
        pytest.param(
            [np.full(5120, np.nan)],
            "builtins.list",
            "size_limit_exceeded",
            {"shape": [1]},
            None,
            id="oversized-nested-nonfinite",
        ),
        pytest.param(
            [np.zeros(5120), np.inf],
            "builtins.list",
            "size_limit_exceeded",
            {"shape": [2]},
            None,
            id="nonfinite-after-oversized-array",
        ),
        pytest.param(
            [np.inf, np.zeros(5120)],
            "builtins.list",
            "non_json_serializable",
            {"shape": [2]},
            None,
            id="nonfinite-before-oversized-array",
        ),
        pytest.param(
            ["é" * 3000, "é" * 3000, np.inf],
            "builtins.list",
            "size_limit_exceeded",
            {"shape": [3]},
            None,
            id="oversized-combined-values",
        ),
        pytest.param(
            np.zeros(1, dtype=_ROW_DTYPE),
            "numpy.ndarray",
            "type_policy",
            {"dtype": str(_ROW_DTYPE), "shape": [1]},
            None,
            id="structured-array",
        ),
        pytest.param(
            {True: float("nan"), "1": "one"},
            "builtins.dict",
            "non_string_keys",
            {"shape": [2]},
            _FAILURE,
            id="unsupported-keys",
        ),
        pytest.param(
            [float("nan"), "NaN"],
            "builtins.list",
            "non_json_serializable",
            {"shape": [2]},
            None,
            id="ambiguous-list",
        ),
        pytest.param(
            np.array([np.inf, "Infinity"], dtype=object),
            "numpy.ndarray",
            "non_json_serializable",
            {"dtype": "object", "shape": [2]},
            None,
            id="ambiguous-object-array",
        ),
        pytest.param("\ud800", "builtins.str", "serialization_error", {}, None, id="invalid-utf8"),
    ],
)
def test_summary_parameters(
    value: object,
    value_type: str,
    reason: str,
    metadata: dict[str, object],
    hash_result: dict[str, object] | None,
) -> None:
    parameters = serialize_parameters(
        {"x": value}, hashes={("x",): hash_result} if hash_result is not None else None
    )

    assert parameters["x"] == {
        "kind": "summary",
        "type": value_type,
        "reason": reason,
        "hash": hash_result or {"status": "disabled"},
        **metadata,
    }


def test_unsupported_parameters() -> None:
    parameters = serialize_parameters({"x": object()})

    assert parameters["x"] == {
        "kind": "unsupported",
        "type": "builtins.object",
        "reason": "unsupported_type",
    }


@pytest.mark.parametrize(
    "container",
    [
        pytest.param("list", id="list"),
        pytest.param("tuple", id="tuple"),
        pytest.param("object", id="object-array"),
        pytest.param("structured", id="structured-array"),
    ],
)
def test_nested_collections(container: str) -> None:
    data = AnnData(shape=(3, 4))
    literal = {"kind": "entity", "entity_id": "ordinary text"}
    samples: object = [literal, data]
    if container == "tuple":
        samples = (literal, data)
    elif container == "object":
        objects = np.empty(2, dtype=object)
        objects[0] = literal
        objects[1] = data
        samples = objects
    elif container == "structured":
        rows = np.empty(1, dtype=[("label", object), ("sample", object)])
        rows["label"][0] = literal
        rows["sample"][0] = data
        samples = rows

    arguments = {"inputs": {"samples": samples, "repeat": data, "notes": "x" * 10240}}
    reference: EntityReference = {"entity_id": "E1", "continuity": "initial"}
    parameters: dict[str, Any] = serialize_parameters(arguments, entities={id(data): reference})

    assert parameters["inputs"]["kind"] == "collection"
    inputs = parameters["inputs"]["value"]
    assert inputs.keys() == {"samples", "repeat", "notes"}
    assert inputs["samples"]["kind"] == "collection"
    children = inputs["samples"]["value"]
    if container == "structured":
        (row,) = children
        opaque, repeated = row["value"]["label"], row["value"]["sample"]
    else:
        opaque, repeated = children
    assert opaque["kind"] == "literal"
    assert opaque["value"] == literal
    assert (
        repeated
        == inputs["repeat"]
        == {
            "kind": "entity",
            "type": "anndata.AnnData",
            **reference,
        }
    )
    assert inputs["notes"]["kind"] == "summary"
    assert inputs["notes"]["reason"] == "size_limit_exceeded"


def test_integer_collection_keys() -> None:
    data = AnnData(shape=(3, 4))
    samples = {1: data, 2: "x" * 10240}
    reference: EntityReference = {"entity_id": "E1", "continuity": "initial"}

    @pv.activity()
    def run(inputs: dict[int, object]) -> dict[int, object]:
        return inputs

    assert run(samples) is samples
    parameters: dict[str, Any] = serialize_parameters(
        {"inputs": samples}, entities={id(data): reference}, hashes={("inputs", 2): _DIGEST}
    )

    assert samples.keys() == {1, 2}
    assert parameters["inputs"]["kind"] == "collection"
    children = parameters["inputs"]["value"]
    assert children["1"] == {"kind": "entity", "type": "anndata.AnnData", **reference}
    assert children["2"]["hash"] == _DIGEST


@pytest.mark.parametrize(
    "inputs",
    [
        pytest.param({1: "first", "1": "second"}, id="literal-key-collision"),
        pytest.param([{"1": "first", 1: "second"}], id="nested-key-collision"),
        pytest.param({"1": AnnData(shape=(3, 4)), 1: "second"}, id="collection-key-collision"),
    ],
)
def test_dictionary_key_collisions(inputs: object) -> None:
    @pv.activity()
    def run(samples: object) -> None:
        pytest.fail("The wrapped function must not run after a key collision")

    with pytest.raises(ValueError, match="both map to '1'"):
        run(inputs)


def test_unsupported_collection_key() -> None:
    data = AnnData(shape=(3, 4))
    reference: EntityReference = {"entity_id": "E1", "continuity": "initial"}
    with pytest.raises(ValueError, match="Expected str or int keys"):
        serialize_parameters({"samples": {(1, 2): data}}, entities={id(data): reference})


@pytest.mark.parametrize(
    "container",
    [
        pytest.param("list", id="cyclic-list"),
        pytest.param("dict", id="indirect-cycle"),
        pytest.param("array", id="cyclic-object-array"),
    ],
)
def test_cyclic_arguments(container: str) -> None:
    if container == "list":
        items: list[object] = []
        items.append(items)
        value: object = items
    elif container == "dict":
        options: dict[str, object] = {}
        options["items"] = [options]
        value = options
    else:
        array = np.empty(1, dtype=object)
        array[0] = array
        value = array

    @pv.activity()
    def run(options: object) -> object:
        return options

    assert run(value) is value
    parameter = serialize_parameters({"options": value})["options"]
    assert parameter["kind"] == "summary"
    assert parameter["reason"] == "serialization_error"
    assert "value" not in parameter


def test_dataset_discovery_visits_shared_containers_once() -> None:
    class CountingList(list[object]):
        visits = 0

        def __iter__(self) -> Iterator[object]:
            CountingList.visits += 1
            return super().__iter__()

    shared = CountingList()
    for _ in range(10):
        shared = CountingList([shared, shared])

    assert list(iter_datasets(shared)) == []
    assert CountingList.visits == 11


def test_dataset_discovery_preserves_structured_rows() -> None:
    rows = np.empty(4, dtype=[("sample", object)])
    samples = [AnnData(shape=(1, 1)) for _ in rows]
    for index, sample in enumerate(samples):
        rows["sample"][index] = sample

    assert list(iter_datasets(rows)) == samples


def test_cyclic_collection() -> None:
    data = AnnData(shape=(3, 4))
    shared = [data]
    inputs: dict[str, object] = {}
    inputs["self"] = inputs
    inputs["left"] = inputs["right"] = shared
    reference: EntityReference = {"entity_id": "E1", "continuity": "initial"}

    assert list(iter_datasets(inputs)) == [data]
    parameters: dict[str, Any] = serialize_parameters(
        {"inputs": inputs}, entities={id(data): reference}
    )

    assert parameters["inputs"]["kind"] == "collection"
    children = parameters["inputs"]["value"]
    assert children["self"]["kind"] == "summary"
    assert children["self"]["reason"] == "serialization_error"
    assert children["left"] == children["right"]
    assert children["left"]["value"] == [{"kind": "entity", "type": "anndata.AnnData", **reference}]


# Two UTF-8 bytes per letter, two for the escaped newline and two for the quotes.
_AT_LIMIT = "é" * 5118 + "\n"


@pytest.mark.parametrize(
    ("value", "size", "kind"),
    [
        pytest.param(_AT_LIMIT, 10240, "literal", id="at-limit"),
        pytest.param(_AT_LIMIT + "x", 10241, "summary", id="over-limit"),
    ],
)
def test_literal_size_limit(value: str, size: int, kind: str) -> None:
    assert len(json.dumps(value, ensure_ascii=False).encode("utf-8")) == size
    parameter = serialize_parameters({"x": value})["x"]

    assert parameter["kind"] == kind
    if kind == "literal":
        assert parameter["value"] == value
    else:
        assert parameter["reason"] == "size_limit_exceeded"
        assert "value" not in parameter
