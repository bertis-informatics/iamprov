"""Check the behavior of @pv.activity() before recording is enabled."""

from inspect import signature
from unittest.mock import patch

import pytest

import iamprov as pv
from iamprov._activity import _bind_arguments, _in_activity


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
