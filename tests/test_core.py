import asyncio

import pytest

from toolreplay import (
    Recorder,
    Replayer,
    ReplayMismatch,
    Trace,
    assert_max_cost,
    assert_max_latency,
    assert_no_errors,
    assert_output_schema,
    assert_tool_called,
    assert_tool_not_called,
    assert_tool_order,
    diff_traces,
)
from toolreplay.cli import main


def make_trace() -> Trace:
    rec = Recorder("demo")

    @rec.tool(cost=0.002)
    def search(query: str, limit: int = 3):
        return {"hits": [query] * limit}

    @rec.tool("book")
    def book_it(hit: str):
        return {"status": "ok", "hit": hit}

    search("paris")
    book_it("paris")
    return rec.trace


def test_recorder_captures_inputs_outputs_cost():
    t = make_trace()
    assert t.tool_names == ["search", "book"]
    assert t.calls[0].input == {"query": "paris", "limit": 3}
    assert t.calls[0].output == {"hits": ["paris"] * 3}
    assert t.total_cost_usd == pytest.approx(0.002)


def test_recorder_cost_function_and_errors():
    rec = Recorder()

    @rec.tool(cost=lambda out: len(out) * 0.001)
    def echo(text: str):
        return text

    @rec.tool()
    def boom():
        raise ValueError("nope")

    echo("abcd")
    with pytest.raises(ValueError):
        boom()
    assert rec.trace.calls[0].cost_usd == pytest.approx(0.004)
    assert "nope" in rec.trace.calls[1].error
    with pytest.raises(AssertionError):
        assert_no_errors(rec.trace)


def test_async_tools_record_and_replay():
    rec = Recorder()

    @rec.tool()
    async def fetch(url: str):
        return {"url": url}

    asyncio.run(fetch("a"))
    rp = Replayer(rec.trace)

    @rp.tool()
    async def fetch(url: str):  # noqa: F811
        raise AssertionError("real tool must not run")

    assert asyncio.run(fetch("a")) == {"url": "a"}


def test_replay_returns_recorded_and_flags_extra_calls():
    t = make_trace()
    rp = Replayer(t)

    @rp.tool()
    def search(query: str, limit: int = 3):
        raise AssertionError("real tool must not run")

    assert search("paris") == {"hits": ["paris"] * 3}
    with pytest.raises(ReplayMismatch):
        search("paris")
    with pytest.raises(ReplayMismatch):
        rp.assert_exhausted()


def test_replay_strict_inputs():
    rp = Replayer(make_trace(), strict_inputs=True)

    @rp.tool()
    def search(query: str, limit: int = 3):
        ...

    with pytest.raises(ReplayMismatch):
        search("london")


def test_assertions():
    t = make_trace()
    assert_tool_called(t, "search", times=1)
    assert_tool_not_called(t, "refund")
    assert_tool_order(t, ["search", "book"], exact=True)
    assert_tool_order(t, ["search", "book"])
    with pytest.raises(AssertionError):
        assert_tool_order(t, ["book", "search"])
    assert_output_schema(t, "book", {"type": "object", "required": ["status"]})
    with pytest.raises(AssertionError):
        assert_output_schema(t, "book", {"type": "object", "required": ["id"]})
    assert_max_cost(t, 0.01)
    with pytest.raises(AssertionError):
        assert_max_cost(t, 0.001)
    assert_max_latency(t, 10_000)


def test_save_load_roundtrip_and_diff(tmp_path):
    t = make_trace()
    p = t.save(tmp_path / "a.json")
    loaded = Trace.load(p)
    assert diff_traces(t, loaded) == []
    changed = Trace.load(p)
    changed.calls[1].output = {"status": "failed"}
    assert any("output changed" in d for d in diff_traces(t, changed))


def test_cli_show_and_diff(tmp_path, capsys):
    t = make_trace()
    a = t.save(tmp_path / "a.json")
    t.calls[0].input = {"query": "rome", "limit": 3}
    b = t.save(tmp_path / "b.json")
    assert main(["show", str(a)]) == 0
    assert "search" in capsys.readouterr().out
    assert main(["diff", str(a), str(a)]) == 0
    assert main(["diff", str(a), str(b)]) == 1
