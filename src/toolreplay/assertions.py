from __future__ import annotations

from typing import Any, Sequence

import jsonschema

from .models import Trace


def assert_tool_called(trace: Trace, name: str, times: int | None = None) -> None:
    count = len(trace.calls_for(name))
    if times is None:
        assert count > 0, f"Expected tool '{name}' to be called. Called tools: {trace.tool_names}"
    else:
        assert count == times, f"Expected tool '{name}' to be called {times} times, got {count}"


def assert_tool_not_called(trace: Trace, name: str) -> None:
    count = len(trace.calls_for(name))
    assert count == 0, f"Expected tool '{name}' not to be called, but it was called {count} times"


def assert_tool_order(trace: Trace, names: Sequence[str], exact: bool = False) -> None:
    """exact=True requires the full sequence to match. Otherwise names must
    appear in that order, with other calls allowed in between."""
    actual = trace.tool_names
    if exact:
        assert actual == list(names), f"Expected tool sequence {list(names)}, got {actual}"
        return
    it = iter(actual)
    ok = all(any(n == a for a in it) for n in names)
    assert ok, f"Expected tools in order {list(names)}, got {actual}"


def assert_output_schema(trace: Trace, name: str, schema: dict[str, Any]) -> None:
    calls = trace.calls_for(name)
    assert calls, f"Tool '{name}' was never called, cannot validate its output"
    for i, call in enumerate(calls):
        try:
            jsonschema.validate(call.output, schema)
        except jsonschema.ValidationError as exc:
            raise AssertionError(f"Output of '{name}' call #{i} failed schema: {exc.message}") from None


def assert_max_cost(trace: Trace, usd: float) -> None:
    total = trace.total_cost_usd
    assert total <= usd, f"Total cost ${total:.4f} exceeds limit ${usd:.4f}"


def assert_max_latency(trace: Trace, ms: float) -> None:
    total = trace.total_latency_ms
    assert total <= ms, f"Total latency {total:.1f} ms exceeds limit {ms:.1f} ms"


def assert_no_errors(trace: Trace) -> None:
    bad = [(c.name, c.error) for c in trace.calls if c.error]
    assert not bad, f"Tool calls raised errors: {bad}"
