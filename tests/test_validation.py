from typing import Any

import pytest

import iamprov as pv


@pytest.mark.parametrize(
    ("collection", "field", "invalid"),
    [
        ("entities", "id", "not-a-uuid"),
        ("entities", "hash", {"status": "completed"}),
        ("activities", "function_id", "f" * 63),
        ("activities", "runtime_id", "G" * 64),
        ("activities", "started_at", "2026-02-30T00:00:00.000000Z"),
        ("activities", "ended_at", "2026-02-28T25:00:00.000000Z"),
        ("activities", "duration_seconds", float("inf")),
        ("activities", "outputs", {"returned": ["malformed"]}),
        ("activities", "outputs", {"mutated": {"adata": None}}),
        ("environments", "packages", {"My_Package": {"version": "1.0"}}),
        ("environments", "packages", {"numpy": "1.0"}),
        ("environments", "packages", {"numpy": {"name": "numpy", "version": "1.0"}}),
        ("functions", "parameter_annotations", {"method": None}),
        ("functions", "parameter_annotations", {"method": {"values": {"x": ["EX:1"]}}}),
        ("runtimes", "thread", {"OMP_NUM_THREADS": 4}),
    ],
)
def test_error_identifies_record(
    history: dict[str, Any], collection: str, field: str, invalid: object
) -> None:
    key = next(iter(history[collection]))
    history[collection][key][field] = invalid
    with pytest.raises(ValueError, match=f"{collection}.*{key}.*{field}"):
        pv.validate_structure(history)


def test_record_ids_and_keys(history: dict[str, Any]) -> None:
    entities = history["entities"]
    head = history["head"]
    record = entities.pop(head)
    entities["bad-key"] = record
    with pytest.raises(ValueError, match="entities.*bad-key"):
        pv.validate_structure(history)
    entities[head] = entities.pop("bad-key")
    del record["id"]
    with pytest.raises(ValueError, match=f"entities.*{head}.*id"):
        pv.validate_structure(history)


def test_unresolved_references_are_separate(history: dict[str, Any]) -> None:
    history["head"] = "0bc4a012-a56b-4490-a3eb-25f8c8a1d23c"
    pv.validate_structure(history)
    history["head"] = "malformed"
    with pytest.raises(ValueError, match="head"):
        pv.validate_structure(history)


def test_nested_parameter_path(history: dict[str, Any]) -> None:
    activity = next(iter(history["activities"].values()))
    child = {"kind": "entity", "type": "anndata.AnnData", "entity_id": history["head"]}
    activity["parameters"]["datasets"] = {
        "kind": "collection",
        "type": "builtins.list",
        "value": [{"kind": "collection", "type": "builtins.dict", "value": {"sample": child}}],
    }
    with pytest.raises(ValueError, match=r"datasets.*\[0\].*sample.*continuity"):
        pv.validate_structure(history)
    child["continuity"] = "initial"
    pv.validate_structure(history)


def test_absolute_source_paths(history: dict[str, Any]) -> None:
    activity = next(iter(history["activities"].values()))
    source = activity["parameters"]["path"]["file"]
    source["path"] = r"C:\data\counts.csv"
    pv.validate_structure(history)
    source["path"] = "data/counts.csv"
    with pytest.raises(ValueError, match="parameters.*file.*path"):
        pv.validate_structure(history)
