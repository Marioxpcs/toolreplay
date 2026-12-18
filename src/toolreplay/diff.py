from __future__ import annotations

from .models import Trace


def diff_traces(a: Trace, b: Trace) -> list[str]:
    """Human readable differences between two traces. Empty list means equal
    in tool sequence, inputs, and outputs."""
    out: list[str] = []
    if a.tool_names != b.tool_names:
        out.append(f"Tool sequence changed:\n  A: {a.tool_names}\n  B: {b.tool_names}")
    for i, (x, y) in enumerate(zip(a.calls, b.calls)):
        if x.name != y.name:
            continue
        if x.input != y.input:
            out.append(f"Call #{i} '{x.name}' input changed:\n  A: {x.input}\n  B: {y.input}")
        if x.output != y.output:
            out.append(f"Call #{i} '{x.name}' output changed:\n  A: {x.output}\n  B: {y.output}")
        if bool(x.error) != bool(y.error):
            out.append(f"Call #{i} '{x.name}' error state changed: A={x.error} B={y.error}")
    if len(a.calls) != len(b.calls):
        out.append(f"Call count changed: A={len(a.calls)} B={len(b.calls)}")
    return out


def summarize_delta(a: Trace, b: Trace) -> str:
    dc = b.total_cost_usd - a.total_cost_usd
    dl = b.total_latency_ms - a.total_latency_ms
    return f"Cost: ${a.total_cost_usd:.4f} -> ${b.total_cost_usd:.4f} ({dc:+.4f})\nLatency: {a.total_latency_ms:.1f} ms -> {b.total_latency_ms:.1f} ms ({dl:+.1f})"
