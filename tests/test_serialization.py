import json
from copy import deepcopy
from typing import Any

import pytest

import iamprov as pv


def test_example_round_trip(history: dict[str, Any]) -> None:
    original = deepcopy(history)
    pv.validate_structure(history)
    stored = pv.encode_history(history)
    assert stored.keys() == history.keys()
    for key in ("schema_version", "head"):
        assert stored[key] == history[key]
    for name in ("entities", "activities", "functions", "environments", "runtimes"):
        assert stored[name].keys() == history[name].keys()
        for record_id, text in stored[name].items():
            assert json.loads(text) == history[name][record_id]
            assert pv.decode_record(stored, name, record_id) == history[name][record_id]

    decoded = pv.decode_history(stored)
    pv.validate_structure(decoded)
    assert decoded == original == history
    assert isinstance(stored["entities"][stored["head"]], str)


def test_nested_roles_and_literal_data(history: dict[str, Any]) -> None:
    # Extend the example with all six representations in a single call.
    reader, first, last = history["activities"].values()
    args = last["parameters"]
    args["inputs"] = {
        "kind": "collection",
        "type": "builtins.list",
        "value": [
            {
                "kind": "collection",
                "type": "builtins.dict",
                "value": {"왼쪽": args["adata"], "right": first["parameters"]["adata"]},
            },
            reader["parameters"]["path"],
            {
                "kind": "summary",
                "type": "numpy.ndarray",
                "dtype": "float64",
                "shape": [],
                "reason": "size_limit_exceeded",
                "hash": {"status": "disabled"},
            },
            {"kind": "unsupported", "type": "builtins.object", "reason": "unsupported_type"},
            {"kind": "literal", "type": "builtins.NoneType", "value": None},
            {
                "kind": "literal",
                "type": "builtins.dict",
                "value": {"kind": "entity", "entity_id": "opaque", "값": [1, [True, None], []]},
            },
        ],
    }
    last["outputs"]["returned"] = [history["head"]]
    next(iter(history["environments"].values())).update(packages={}, gpus=[])
    next(iter(history["runtimes"].values()))["thread"] = {}
    pv.validate_structure(history)
    stored = pv.encode_history(history)
    decoded = pv.decode_history(stored)
    assert decoded == history
    pv.validate_structure(decoded)


def test_selective_read_isolates_malformed_json(history: dict[str, Any]) -> None:
    stored = pv.encode_history(history)
    bad_id = next(iter(stored["entities"]))
    stored["entities"][bad_id] = "{"
    head = history["head"]
    assert pv.decode_record(stored, "entities", head) == history["entities"][head]
    with pytest.raises(ValueError, match=f"entities.*{bad_id}"):
        pv.decode_record(stored, "entities", bad_id)
    with pytest.raises(ValueError, match=f"entities.*{bad_id}"):
        pv.decode_history(stored)
    with pytest.raises(KeyError):
        pv.decode_record(stored, "entities", "missing")


@pytest.mark.parametrize("bad", [None, "[]", "null", '{"value": NaN}', '{"value": 1e999}'])
def test_reject_invalid_record_json(history: dict[str, Any], bad: object) -> None:
    stored = pv.encode_history(history)
    head = stored["head"]
    stored["entities"][head] = bad
    with pytest.raises(ValueError, match=f"entities.*{head}"):
        pv.decode_record(stored, "entities", head)


@pytest.mark.parametrize("bad", [float("inf"), float("nan"), {1: "x"}, ("x",)])
def test_reject_lossy_conversions(history: dict[str, Any], bad: object) -> None:
    activity = next(iter(history["activities"].values()))
    activity["parameters"]["arg"] = {"kind": "literal", "type": "example.Type", "value": bad}
    with pytest.raises(ValueError, match="arg.*value"):
        pv.encode_history(history)
    with pytest.raises(ValueError, match="arg.*value"):
        pv.validate_structure(history)
