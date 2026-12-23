"""One test per acceptance criterion in iamprov issue #17, in issue order."""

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


def test_complete_provenance_example(history: Record) -> None:
    """A complete provenance example is provided."""
    iamprov.validate_structure(history)
    assert history["schema_version"] == ".".join(iamprov.__version__.split(".")[:2])
    assert history.keys() == {"schema_version", "head", *COLLECTIONS}
    for collection in COLLECTIONS:
        assert history[collection]
        for key, record in history[collection].items():
            assert key == record["id"]

    inputs: set[str] = set()
    outputs: set[str] = set()
    for call in history["activities"].values():
        assert call["function_id"] in history["functions"]
        assert call["environment_id"] in history["environments"]
        assert call["runtime_id"] in history["runtimes"]
        for parameter in call["parameters"].values():
            if parameter["kind"] == "entity":
                inputs.add(parameter["entity_id"])
        outputs.update(call["outputs"].get("returned", []))
        for mutation in call["outputs"].get("mutated", {}).values():
            outputs.add(mutation["entity_id"])

    assert inputs <= history["entities"].keys()
    assert outputs <= history["entities"].keys()
    assert history["head"] in outputs - inputs


@requires_linkml
def test_reproducible_json_schema() -> None:
    """JSON Schema can be reproducibly generated from LinkML."""
    subprocess.run([sys.executable, "scripts/generate_schema.py", "--check"], cwd=ROOT, check=True)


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
