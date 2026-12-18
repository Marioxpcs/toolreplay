from __future__ import annotations

import functools
import inspect
import time
from typing import Any, Callable

from .models import ToolCall, Trace

CostSpec = float | Callable[[Any], float]


def jsonable(value: Any) -> Any:
    """Best effort conversion of a value to something JSON serializable."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [jsonable(v) for v in value]
    if hasattr(value, "model_dump"):
        return jsonable(value.model_dump())
    if hasattr(value, "__dict__"):
        return jsonable(vars(value))
    return repr(value)


def _bind_inputs(fn: Callable, args: tuple, kwargs: dict) -> dict[str, Any]:
    try:
        bound = inspect.signature(fn).bind(*args, **kwargs)
        bound.apply_defaults()
        return {k: jsonable(v) for k, v in bound.arguments.items()}
    except (TypeError, ValueError):
        return {"args": jsonable(list(args)), "kwargs": jsonable(kwargs)}


class Recorder:
    """Wraps real tool functions and records every call into a Trace."""

    def __init__(self, name: str = "trace", metadata: dict[str, Any] | None = None):
        self.trace = Trace(name=name, metadata=metadata or {})

    def log(
        self,
        name: str,
        input: dict[str, Any] | None = None,
        output: Any = None,
        latency_ms: float = 0.0,
        cost_usd: float = 0.0,
        error: str | None = None,
    ) -> ToolCall:
        """Manually add a call, for tools you cannot wrap with a decorator."""
        call = ToolCall(
            name=name,
            input=jsonable(input or {}),
            output=jsonable(output),
            latency_ms=latency_ms,
            cost_usd=cost_usd,
            error=error,
        )
        self.trace.calls.append(call)
        return call

    def tool(self, name: str | None = None, cost: CostSpec = 0.0) -> Callable:
        """Decorator. Works on sync and async functions.

        cost can be a number or a function that takes the tool output and
        returns the cost in USD.
        """

        def decorate(fn: Callable) -> Callable:
            tool_name = name or fn.__name__

            def cost_of(output: Any) -> float:
                return float(cost(output)) if callable(cost) else float(cost)

            if inspect.iscoroutinefunction(fn):

                @functools.wraps(fn)
                async def async_wrapper(*args, **kwargs):
                    inputs = _bind_inputs(fn, args, kwargs)
                    start = time.perf_counter()
                    try:
                        out = await fn(*args, **kwargs)
                    except Exception as exc:
                        self.log(tool_name, inputs, None, _ms(start), 0.0, repr(exc))
                        raise
                    self.log(tool_name, inputs, out, _ms(start), cost_of(out))
                    return out

                return async_wrapper

            @functools.wraps(fn)
            def wrapper(*args, **kwargs):
                inputs = _bind_inputs(fn, args, kwargs)
                start = time.perf_counter()
                try:
                    out = fn(*args, **kwargs)
                except Exception as exc:
                    self.log(tool_name, inputs, None, _ms(start), 0.0, repr(exc))
                    raise
                self.log(tool_name, inputs, out, _ms(start), cost_of(out))
                return out

            return wrapper

        return decorate

    def save(self, path) -> Any:
        return self.trace.save(path)


def _ms(start: float) -> float:
    return round((time.perf_counter() - start) * 1000, 3)
