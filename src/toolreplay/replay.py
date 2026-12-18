from __future__ import annotations

import functools
import inspect
from collections import defaultdict, deque
from typing import Any, Callable

from .models import ToolCall, Trace
from .recorder import _bind_inputs


class ReplayMismatch(AssertionError):
    """The agent made a call that does not match the recorded trace."""


class Replayer:
    """Serves recorded outputs instead of running the real tools."""

    def __init__(self, trace: Trace, strict_inputs: bool = False):
        self.trace = trace
        self.strict_inputs = strict_inputs
        self._queues: dict[str, deque[ToolCall]] = defaultdict(deque)
        for call in trace.calls:
            self._queues[call.name].append(call)

    def _next(self, name: str, inputs: dict[str, Any]) -> ToolCall:
        queue = self._queues[name]
        if not queue:
            raise ReplayMismatch(
                f"Tool '{name}' was called more times than it was recorded. "
                "Re-record the trace with --toolreplay-record if the agent changed."
            )
        call = queue.popleft()
        if self.strict_inputs and call.input != inputs:
            raise ReplayMismatch(
                f"Tool '{name}' was called with different input.\n"
                f"  recorded: {call.input}\n  actual:   {inputs}"
            )
        return call

    def tool(self, name: str | None = None, cost: Any = 0.0) -> Callable:
        """Same decorator shape as Recorder.tool, but returns recorded outputs."""

        def decorate(fn: Callable) -> Callable:
            tool_name = name or fn.__name__

            def serve(args: tuple, kwargs: dict) -> Any:
                call = self._next(tool_name, _bind_inputs(fn, args, kwargs))
                if call.error:
                    raise RuntimeError(f"Recorded error from '{tool_name}': {call.error}")
                return call.output

            if inspect.iscoroutinefunction(fn):

                @functools.wraps(fn)
                async def async_wrapper(*args, **kwargs):
                    return serve(args, kwargs)

                return async_wrapper

            @functools.wraps(fn)
            def wrapper(*args, **kwargs):
                return serve(args, kwargs)

            return wrapper

        return decorate

    def remaining(self) -> dict[str, int]:
        return {k: len(v) for k, v in self._queues.items() if v}

    def assert_exhausted(self) -> None:
        left = self.remaining()
        if left:
            raise ReplayMismatch(f"Recorded calls were never made by the agent: {left}")
