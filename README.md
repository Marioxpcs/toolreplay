# toolreplay

Record and replay LLM agent tool calls in pytest. Test your agent offline, with no live model, and assert on tool order, output schemas, cost, and latency.

## Why

Agent tests are slow, flaky, and cost money because every run hits a live model and live tools. toolreplay saves a trace of tool calls once, then replays it in CI in milliseconds. You also get assertions made for agent behavior, and a diff command to see what changed after you edit a prompt.

## Install

```bash
pip install toolreplay
```

## 30 second quickstart

```python
# tests/test_agent.py
from toolreplay import assert_tool_order, assert_max_cost

def test_agent_books_cheapest_flight(toolreplay):
    search = toolreplay.tool("search_flights", cost=0.001)(real_search)
    book = toolreplay.tool("book_flight", cost=0.002)(real_book)

    result = run_agent(search, book, "Toronto")

    assert result["status"] == "confirmed"
    assert_tool_order(toolreplay.trace, ["search_flights", "book_flight"], exact=True)
    assert_max_cost(toolreplay.trace, 0.01)
```

```bash
pytest --toolreplay-record   # first run: real tools, saves tests/traces/*.json
pytest                       # every run after: replays offline
```

Commit the trace files. Re-record whenever the agent's behavior changes on purpose.

## Assertions

| Function | Checks |
| --- | --- |
| `assert_tool_called(trace, name, times=None)` | tool was called, optionally N times |
| `assert_tool_not_called(trace, name)` | tool was never called |
| `assert_tool_order(trace, names, exact=False)` | tools ran in this order |
| `assert_output_schema(trace, name, schema)` | every output matches a JSON schema |
| `assert_max_cost(trace, usd)` | total cost under a limit |
| `assert_max_latency(trace, ms)` | total latency under a limit |
| `assert_no_errors(trace)` | no tool raised |

## Tracking LLM cost

Wrap your model call like any other tool and give it a cost function. Works with OpenAI, Anthropic, and LiteLLM style responses, as objects or dicts.

```python
from toolreplay import price_per_mtok, litellm_cost, assert_max_cost

# your own prices, in USD per million tokens
ask = toolreplay.tool("llm", cost=price_per_mtok(3.00, 15.00))(call_model)

# or let LiteLLM supply prices (pip install "toolreplay[litellm]")
ask = toolreplay.tool("llm", cost=litellm_cost)(call_model)

assert_max_cost(toolreplay.trace, 0.05)
```

No price table is bundled, because prices change. Recorded responses are saved as plain JSON, so on replay your code receives a dict instead of the provider response object.

## Strict input checking

By default replay returns recorded outputs in order per tool. To also fail when the agent calls a tool with different input than was recorded:

```python
@pytest.mark.toolreplay(strict_inputs=True)
def test_agent(toolreplay): ...
```

## CLI

```bash
toolreplay show tests/traces/some_trace.json
toolreplay diff old_trace.json new_trace.json   # exit code 1 if behavior changed
```

## Without pytest

```python
from toolreplay import Recorder, Replayer, Trace

rec = Recorder("my run")
@rec.tool(cost=0.002)
def search(q: str): ...
rec.save("trace.json")

replayer = Replayer(Trace.load("trace.json"))
```

Sync and async tools are both supported.

## Roadmap

- MCP tool call capture
- Trace redaction for secrets
- Pytest report summary of cost and latency per test

## License

MIT
