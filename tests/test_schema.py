"""Check the LinkML model and the decoded example without a runtime schema dependency."""

import json
from collections.abc import Callable
from importlib.resources import files
from pathlib import Path
from typing import Any

import pytest

import iamprov

SCHEMA = files(iamprov) / "schema" / "iamprov.yaml"
EXAMPLE = Path(__file__).parent / "fixtures" / "provenance.json"
Record = dict[str, Any]
Validate = Callable[[str, Record], bool]


@pytest.fixture
def history() -> Record:
    data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def test_three_call_history(history: Record) -> None:
    assert history["schema_version"] == ".".join(iamprov.__version__.split(".")[:2])
    for collection in ("entities", "activities", "functions", "environments", "runtimes"):
        assert history[collection]
        for key, record in history[collection].items():
            assert key == record["id"]

    # Follow the actual references, independently of dictionary insertion order.
    calls = history["activities"].values()
    (reader,) = (call for call in calls if "returned" in call["outputs"])
    assert reader["parameters"]["path"]["kind"] == "file"
    (state,) = reader["outputs"]["returned"]
    updates = {
        call["parameters"]["adata"]["entity_id"]: call
        for call in calls
        if "mutated" in call["outputs"]
    }
    assert len(calls) == 3
    assert len(updates) == 2
    assert len(history["entities"]) == 3
    assert len(history["functions"]) == 2
    assert {call["function_id"] for call in calls} == history["functions"].keys()
    assert {call["environment_id"] for call in calls} == history["environments"].keys()
    assert {call["runtime_id"] for call in calls} == history["runtimes"].keys()
    normalize_id = updates[state]["function_id"]
    assert normalize_id != reader["function_id"]
    for method in ("quantile", "vsn"):
        assert state in history["entities"]
        call = updates.pop(state)
        assert call["function_id"] == normalize_id
        assert call["parameters"]["method"]["value"] == method
        assert call["parameters"]["adata"]["continuity"] == "unverified"
        state = call["outputs"]["mutated"]["adata"]["entity_id"]
    assert state == history["head"]
    assert state in history["entities"]


@pytest.fixture(scope="module")
def validates() -> Validate:
    # Preserve nulls and empty containers that the LinkML CLI's data loader drops.
    generator = pytest.importorskip("linkml.generators.jsonschemagen")
    jsonschema = pytest.importorskip("jsonschema")
    model = generator.JsonSchemaGenerator(
        str(SCHEMA), include_range_class_descendants=True, include_null=False
    )
    schema = json.loads(model.serialize())
    assert schema["version"] == ".".join(iamprov.__version__.split(".")[:2])
    validator = jsonschema.validators.validator_for(schema)
    validator.check_schema(schema)

    def accepts(name: str, record: Record) -> bool:
        fragment = {"$defs": schema["$defs"], "$ref": f"#/$defs/{name}"}
        return bool(validator(fragment).is_valid(record))

    return accepts


def test_root_and_required_maps(validates: Validate, history: Record) -> None:
    assert validates("Provenance", history)
    for key in history:
        assert not validates("Provenance", {k: v for k, v in history.items() if k != key})
        assert not validates("Provenance", {**history, key: {}})
    for collection, key in (("environments", "packages"), ("runtimes", "thread")):
        record = next(iter(history[collection].values()))
        record[key] = {}
        assert validates("Provenance", history)
        del record[key]
        assert not validates("Provenance", history)
        record[key] = {}


def test_dataset_shapes_and_modalities(validates: Validate, history: Record) -> None:
    entity = history["entities"][history["head"]]
    assert validates("Entity", entity)
    assert not validates("Entity", {**entity, "shape": [1]})
    modalities = {"peptide": {"shape": [12, 240]}}
    assert not validates("Entity", {**entity, "modalities": modalities})
    entity["type"] = "MuData"
    assert not validates("Entity", entity)
    assert not validates("Entity", {**entity, "modalities": {}})
    assert validates("Entity", {**entity, "modalities": modalities})
    assert not validates("Entity", {**entity, "modalities": {"peptide": {"shape": [12, -1]}}})


def test_nested_parameters_and_opaque_literals(validates: Validate) -> None:
    literal: Record = {"type": "builtins.NoneType", "kind": "literal", "value": None}
    assert validates("LiteralParameter", literal)
    assert not validates("LiteralParameter", {**literal, "continuity": "initial"})
    del literal["value"]
    assert not validates("LiteralParameter", literal)
    literal.update(type="builtins.list", value=[None, [1, "x"], {"kind": "entity"}])

    entity: Record = {
        "kind": "entity",
        "type": "anndata.AnnData",
        "entity_id": "54e9b1e6-3e77-466b-b760-6b5396e5c31a",
        "continuity": "initial",
    }
    inner = {"kind": "collection", "type": "builtins.dict", "value": {"input": entity}}
    outer = {"kind": "collection", "type": "builtins.list", "value": [inner, literal]}
    assert validates("CollectionParameter", outer)
    del entity["continuity"]
    assert not validates("CollectionParameter", outer)


def test_summary_and_unsupported_reasons(validates: Validate) -> None:
    summary = {
        "type": "pandas.DataFrame",
        "kind": "summary",
        "reason": "type_policy",
        "hash": {"status": "disabled"},
    }
    unsupported = {"type": "builtins.object", "kind": "unsupported", "reason": "unsupported_type"}
    assert validates("ParameterMap", {"table": summary, "other": unsupported})
    assert not validates("ParameterMap", {"table": {**summary, "reason": "unsupported_type"}})
    assert not validates("ParameterMap", {"other": {**unsupported, "hash": summary["hash"]}})


def test_function_origins_and_annotations(validates: Validate, history: Record) -> None:
    functions = {fn["origin"]: fn for fn in history["functions"].values()}
    custom, package = functions["custom"], functions["package"]
    assert not validates("Function", {**package, "source_digest": custom["source_digest"]})
    assert not validates("Function", {**custom, "version": "1.0"})
    assert not validates("Function", {**custom, "cv": ["MS:"]})
    assert not validates("Function", {**custom, "cv": None})
    assert validates("Function", {**custom, "cv": ["CUSTOM:abc:def"]})


def test_output_roles(validates: Validate, history: Record) -> None:
    returned = {"returned": [history["head"]]}
    mutated = {"mutated": {"adata": {"entity_id": history["head"]}}}
    assert validates("Outputs", returned | mutated)
    empty_roles: list[Record] = [{}, {"returned": []}, {"mutated": {}}]
    for empty in empty_roles:
        assert not validates("Outputs", empty)


def test_hash_variants(validates: Validate) -> None:
    disabled = {"status": "disabled"}
    failed = {"status": "failed", "duration_seconds": 0.0, "failure_reason": "read error"}
    completed = {
        "status": "completed",
        "duration_seconds": 0.1,
        "policy_version": "1",
        "digest": "ab",
    }
    for record in (disabled, failed, completed):
        assert validates("Hash", record)
        for key in record:
            assert not validates("Hash", {k: v for k, v in record.items() if k != key})
    assert not validates("Hash", {**disabled, "duration_seconds": 0.0})
    assert not validates("Hash", {**failed, "digest": "ab"})
    assert not validates("Hash", {**completed, "failure_reason": "read error"})
