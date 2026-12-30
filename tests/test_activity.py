"""Check decorated calls and Activity record creation."""

from copy import deepcopy
from inspect import signature
from typing import Any
from unittest.mock import patch
from uuid import UUID

import pytest
from anndata import AnnData

import iamprov as pv
from iamprov._activity import _bind_arguments, _in_activity, create_activity
from iamprov._lineage import Outputs, resolve_output_entities
from iamprov._parameter import ParameterMap


def test_wrapped_function() -> None:
    calls = []
    result = object()

    def normalize(data: object, method: str = "quantile") -> object:
        """Normalize the input."""
        calls.append((data, method))
        return result

    wrapped = pv.activity()(normalize)
    assert wrapped.__name__ == normalize.__name__
    assert wrapped.__doc__ == normalize.__doc__
    assert signature(wrapped) == signature(normalize)

    data = object()
    assert wrapped(data, method="vsn") is result
    assert calls == [(data, "vsn")]
    assert not _in_activity.get()


def test_argument_binding() -> None:
    def combine(
        first: object,
        /,
        method: str = "mean",
        *datasets: object,
        axis: int = 0,
        **options: object,
    ) -> None:
        pass

    sig = signature(combine)
    data = object()
    defaults = {
        "first": data,
        "method": "mean",
        "*datasets": (),
        "axis": 0,
        "**options": {},
    }
    assert _bind_arguments(sig, data) == defaults
    assert _bind_arguments(sig, data, method="mean", axis=0) == defaults
    assert _bind_arguments(sig, data, "sum", data, "extra", axis=1, label="x") == {
        "first": data,
        "method": "sum",
        "*datasets": (data, "extra"),
        "axis": 1,
        "**options": {"label": "x"},
    }


def test_only_outermost_call_is_captured() -> None:
    calls = 0

    @pv.activity()
    def helper() -> None:
        nonlocal calls
        calls += 1

    @pv.activity()
    def outer() -> None:
        helper()
        helper()

    with patch("iamprov._activity._bind_arguments", wraps=_bind_arguments) as bind:
        outer()
        assert bind.call_count == 1
        helper()
        assert bind.call_count == 2
    assert calls == 3
    assert not _in_activity.get()


def test_exception_restores_call_state() -> None:
    error = RuntimeError("failed")

    @pv.activity()
    def run(fail: bool) -> None:
        assert _in_activity.get()
        if fail:
            raise error

    with pytest.raises(RuntimeError) as raised:
        run(True)
    assert raised.value is error
    assert not _in_activity.get()
    run(False)
    assert not _in_activity.get()


@pytest.fixture
def call_metadata(history: dict[str, Any]) -> dict[str, Any]:
    return {
        "function_id": next(iter(history["functions"])),
        "environment_id": next(iter(history["environments"])),
        "runtime_id": next(iter(history["runtimes"])),
        "started_at": "2026-12-16T08:00:00.000000Z",
        "ended_at": "2026-12-16T08:00:00.125000Z",
        "duration_seconds": 0.1249,
    }


def test_activity_schema(history: dict[str, Any], call_metadata: dict[str, Any]) -> None:
    entities, outputs = resolve_output_entities(AnnData(shape=(3, 4)))

    record = create_activity({}, outputs, **call_metadata)

    assert record is not None
    assert record["function_id"] == call_metadata["function_id"]
    assert record["environment_id"] == call_metadata["environment_id"]
    assert record["runtime_id"] == call_metadata["runtime_id"]
    assert record["outputs"] == {"returned": list(entities)}
    history["entities"].update(entities)
    history["activities"][record["id"]] = record
    pv.validate_structure(history)


def test_distinct_activity_ids(call_metadata: dict[str, Any]) -> None:
    _, outputs = resolve_output_entities(AnnData(shape=(3, 4)))

    first = create_activity({}, outputs, **call_metadata)
    second = create_activity({}, outputs, **call_metadata)

    assert first is not None and second is not None
    assert UUID(first["id"]).version == UUID(second["id"]).version == 4
    assert first["id"] != second["id"]


def test_activity_parameters(call_metadata: dict[str, Any]) -> None:
    parameters: ParameterMap = {
        "method": {"kind": "literal", "type": "builtins.str", "value": "mean"}
    }

    record = create_activity(deepcopy(parameters), {"returned": ["E1"]}, **call_metadata)

    assert record is not None
    assert record["parameters"] == parameters


def test_activity_output_roles(call_metadata: dict[str, Any]) -> None:
    outputs: Outputs = {"returned": ["E1"], "mutated": {"adata": {"entity_id": "E1"}}}

    record = create_activity({}, deepcopy(outputs), **call_metadata)

    assert record is not None
    assert record["outputs"] == outputs


def test_activity_timing(call_metadata: dict[str, Any]) -> None:
    _, outputs = resolve_output_entities(AnnData(shape=(3, 4)))

    record = create_activity({}, outputs, **call_metadata)

    assert record is not None
    assert record["started_at"] == call_metadata["started_at"]
    assert record["ended_at"] == call_metadata["ended_at"]
    assert record["duration_seconds"] == call_metadata["duration_seconds"]
    assert record["hash_duration_seconds"] == 0.0


def test_no_activity_without_outputs(call_metadata: dict[str, Any]) -> None:
    _, outputs = resolve_output_entities(None)

    assert create_activity({}, outputs, **call_metadata) is None
