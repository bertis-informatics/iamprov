"""Call handling for the activity decorator."""

from collections.abc import Callable
from contextvars import ContextVar
from functools import wraps
from inspect import Parameter, Signature, signature

_in_activity: ContextVar[bool] = ContextVar("iamprov_in_activity", default=False)


def _argument_name(parameter: Parameter) -> str:
    if parameter.kind is Parameter.VAR_POSITIONAL:
        return f"*{parameter.name}"
    if parameter.kind is Parameter.VAR_KEYWORD:
        return f"**{parameter.name}"
    return parameter.name


def _bind_arguments(sig: Signature, /, *args: object, **kwargs: object) -> dict[str, object]:
    bound = sig.bind(*args, **kwargs)
    bound.apply_defaults()
    return {_argument_name(sig.parameters[key]): value for key, value in bound.arguments.items()}


def activity[**P, R]() -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Capture the outermost call while a decorated function runs.

    The call is transient. This decorator does not yet create or store records.
    """

    def decorate(function: Callable[P, R]) -> Callable[P, R]:
        sig = signature(function)

        @wraps(function)
        def wrapped(*args: P.args, **kwargs: P.kwargs) -> R:
            if _in_activity.get():
                return function(*args, **kwargs)

            _bind_arguments(sig, *args, **kwargs)
            token = _in_activity.set(True)
            try:
                return function(*args, **kwargs)
            finally:
                _in_activity.reset(token)

        return wrapped

    return decorate
