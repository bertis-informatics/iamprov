"""One test per acceptance criterion in iamprov issue #17, in issue order."""

import json
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path
from typing import Any

import pytest

import iamprov

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_DIR = ROOT / "src" / "iamprov" / "schema"
requires_linkml = pytest.mark.skipif(
    find_spec("linkml") is None, reason="requires the schema development group"
)
Record = dict[str, Any]
COLLECTIONS = {
    "entities": "Entity",
    "activities": "Activity",
    "functions": "Function",
    "environments": "Environment",
    "runtimes": "Runtime",
}


@requires_linkml
def test_provenance_data_model() -> None:
    """The LinkML schema defines the provenance data model described in the design issues."""
    schemaview = pytest.importorskip("linkml_runtime.utils.schemaview")
    view = schemaview.SchemaView(str(SCHEMA_DIR / "iamprov.yaml"))
    assert view.get_class("Provenance").tree_root
    slots = {slot.name: slot for slot in view.class_induced_slots("Provenance")}
    assert slots.keys() == {"schema_version", "head", *COLLECTIONS}
    assert all(slot.required for slot in slots.values())
    assert slots["head"].range == "Entity"
    assert not slots["head"].inlined

    for name, record in COLLECTIONS.items():
        slot = slots[name]
        assert slot.range == record
        assert slot.multivalued and slot.inlined and not slot.inlined_as_list
        assert slot.minimum_cardinality == 1
        assert view.get_identifier_slot(record).name == "id"

    assert set(view.get_enum("EntityType").permissible_values) == {"AnnData", "MuData"}
    assert view.get_identifier_slot("Modality") is None
    assert view.get_identifier_slot("Modality", use_key=True).name == "name"


@requires_linkml
def test_linkml_metamodel_validation() -> None:
    """The schema passes LinkML metamodel validation."""
    modules = sorted(SCHEMA_DIR.glob("*.yaml"))
    assert modules
    subprocess.run([sys.executable, "-m", "linkml.validator.cli", *modules], check=True)


def test_three_call_history(history: Record) -> None:
    """A three-call example demonstrates a complete provenance history."""
    assert history["schema_version"] == ".".join(iamprov.__version__.split(".")[:2])
    assert history.keys() == {"schema_version", "head", *COLLECTIONS}
    for collection in COLLECTIONS:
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


@requires_linkml
def test_reproducible_json_schema() -> None:
    """JSON Schema can be reproducibly generated from LinkML."""
    subprocess.run([sys.executable, "scripts/generate_schema.py", "--check"], cwd=ROOT, check=True)


def test_validation_without_linkml(history: Record) -> None:
    """The packaged JSON Schema validates the example without LinkML installed."""
    # Block both imports before the first iamprov import, even in a schema development environment.
    script = """
import json
import sys

sys.modules["linkml"] = sys.modules["linkml_runtime"] = None
import iamprov

iamprov.validate_structure(json.load(sys.stdin))
"""
    subprocess.run([sys.executable, "-c", script], input=json.dumps(history), text=True, check=True)


def test_valid_and_invalid_histories(history: Record) -> None:
    """Validation accepts valid histories and reports the field path for invalid data."""
    activity = next(iter(history["activities"].values()))
    child = {
        "kind": "entity",
        "type": "anndata.AnnData",
        "entity_id": history["head"],
        "continuity": "initial",
    }
    activity["parameters"]["datasets"] = {
        "kind": "collection",
        "type": "builtins.list",
        "value": [{"kind": "collection", "type": "builtins.dict", "value": {"sample": child}}],
    }
    iamprov.validate_structure(history)

    del child["continuity"]
    with pytest.raises(ValueError, match=r"datasets.*\[0\].*sample.*continuity"):
        iamprov.validate_structure(history)
