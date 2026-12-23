from typing import Any

import pytest

import iamprov as pv


def test_example_history(history: dict[str, Any]) -> None:
    pv.validate_structure(history)


@pytest.mark.parametrize(
    ("collection", "field", "invalid"),
    [
        ("entities", "id", "not-a-uuid"),
        ("entities", "hash", {"status": "completed"}),
        ("functions", "id", "f" * 63),
        ("activities", "function_id", 42),
        ("activities", "started_at", "2026-02-28T00:00:00Z"),
        ("activities", "ended_at", "2026-02-28T25:00:00.000000"),
        ("activities", "duration_seconds", float("inf")),
        ("activities", "outputs", {"returned": [123]}),
        ("activities", "outputs", {"mutated": {"adata": None}}),
        ("environments", "packages", {"numpy": 123}),
        ("functions", "parameter_annotations", {"method": {"values": {"x": ["bad"]}}}),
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


def test_keys_and_references_are_strings(history: dict[str, Any]) -> None:
    history["entities"]["E1"] = history["entities"].pop(history["head"])
    history["head"] = "E1"
    activity = next(iter(history["activities"].values()))
    activity["function_id"] = "F1"
    activity["outputs"]["returned"] = ["E1"]
    pv.validate_structure(history)
    history["head"] = 1
    with pytest.raises(ValueError, match="head"):
        pv.validate_structure(history)


def test_timestamp_checks_spelling_only(history: dict[str, Any]) -> None:
    activity = next(iter(history["activities"].values()))
    activity["started_at"] = "2026-02-30T25:00:00.000000Z"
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


def test_file_path_is_a_string(history: dict[str, Any]) -> None:
    activity = next(iter(history["activities"].values()))
    source = activity["parameters"]["path"]["file"]
    source["path"] = "data/counts.csv"
    pv.validate_structure(history)
    source["path"] = 123
    with pytest.raises(ValueError, match="parameters.*file.*path"):
        pv.validate_structure(history)


def test_linkml_compact_forms(history: dict[str, Any]) -> None:
    for collection in ("entities", "activities", "functions", "environments", "runtimes"):
        for record in history[collection].values():
            del record["id"]

    entity = history["entities"][history["head"]]
    entity.update(type="MuData", modalities={"peptide": [12, 240]})
    for activity in history["activities"].values():
        if "mutated" in activity["outputs"]:
            mutated = activity["outputs"]["mutated"]
            mutated["adata"] = mutated["adata"]["entity_id"]
    environment = next(iter(history["environments"].values()))
    environment["packages"] = {"numpy": "2.5.5"}
    for function in history["functions"].values():
        if "parameter_annotations" in function:
            function["parameter_annotations"]["method"]["values"]["vsn"] = ["MS:1002211"]

    pv.validate_structure(history)


@pytest.mark.parametrize("bad", [float("nan"), {1: "x"}, ("x",)])
def test_non_json_literals(history: dict[str, Any], bad: object) -> None:
    activity = next(iter(history["activities"].values()))
    activity["parameters"]["arg"] = {"kind": "literal", "type": "example.Type", "value": bad}
    with pytest.raises(ValueError, match="arg.*value"):
        pv.validate_structure(history)
