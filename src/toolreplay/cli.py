from __future__ import annotations

import argparse
import sys

from .diff import diff_traces, summarize_delta
from .models import Trace


def _show(path: str) -> int:
    t = Trace.load(path)
    print(f"Trace: {t.name}  ({len(t.calls)} calls)")
    for i, c in enumerate(t.calls):
        flag = f"  ERROR {c.error}" if c.error else ""
        print(f"  {i}. {c.name}  {c.latency_ms:.1f} ms  ${c.cost_usd:.4f}{flag}")
    print(f"Total: {t.total_latency_ms:.1f} ms  ${t.total_cost_usd:.4f}")
    return 0


def _diff(a: str, b: str) -> int:
    ta, tb = Trace.load(a), Trace.load(b)
    changes = diff_traces(ta, tb)
    print(summarize_delta(ta, tb))
    if not changes:
        print("No behavioral differences.")
        return 0
    print()
    for c in changes:
        print(c)
    return 1


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="toolreplay", description="Inspect and compare agent traces.")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("show", help="Print a trace summary")
    s.add_argument("trace")
    d = sub.add_parser("diff", help="Compare two traces. Exit code 1 if they differ.")
    d.add_argument("a")
    d.add_argument("b")
    args = p.parse_args(argv)
    return _show(args.trace) if args.cmd == "show" else _diff(args.a, args.b)


if __name__ == "__main__":
    sys.exit(main())
