from types import SimpleNamespace

import pytest

from toolreplay import Recorder, assert_max_cost
from toolreplay.cost import cost_from_tokens, litellm_cost, price_per_mtok, usage_from_response


def test_usage_openai_object_and_anthropic_dict():
    openai_like = SimpleNamespace(usage=SimpleNamespace(prompt_tokens=1000, completion_tokens=500))
    anthropic_like = {"usage": {"input_tokens": 2000, "output_tokens": 100}}
    assert usage_from_response(openai_like) == (1000, 500)
    assert usage_from_response(anthropic_like) == (2000, 100)
    assert usage_from_response({"no": "usage"}) == (0, 0)
    assert usage_from_response(None) == (0, 0)


def test_cost_from_tokens():
    assert cost_from_tokens(1_000_000, 1_000_000, 3.0, 15.0) == pytest.approx(18.0)


def test_price_per_mtok_works_as_tool_cost():
    rec = Recorder()

    @rec.tool("llm", cost=price_per_mtok(3.0, 15.0))
    def ask(prompt: str):
        return {"text": "hi", "usage": {"input_tokens": 1000, "output_tokens": 200}}

    ask("hello")
    assert rec.trace.calls[0].cost_usd == pytest.approx(0.006)
    assert_max_cost(rec.trace, 0.01)


def test_litellm_cost_is_safe_without_litellm():
    assert litellm_cost({"usage": {}}) == 0.0
