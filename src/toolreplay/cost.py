"""Cost helpers for LLM calls.

Plug any of these into the `cost` argument of a tool decorator:

    @toolreplay.tool("llm", cost=price_per_mtok(3.00, 15.00))
    def ask(prompt): ...

The cost function receives the tool output (the provider response) and
returns USD. No price table is bundled, because prices change. Pass your
own numbers, or use litellm_cost to read LiteLLM's maintained prices.
"""
from __future__ import annotations

from typing import Any, Callable


def _get(obj: Any, key: str) -> Any:
    if obj is None:
        return None
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def usage_from_response(resp: Any) -> tuple[int, int]:
    """Return (input_tokens, output_tokens) from an OpenAI, Anthropic, or
    LiteLLM style response. Works on response objects and on plain dicts,
    so it also works on replayed traces."""
    usage = _get(resp, "usage")
    if usage is None:
        return 0, 0
    tokens_in = _get(usage, "prompt_tokens")
    if tokens_in is None:
        tokens_in = _get(usage, "input_tokens")
    tokens_out = _get(usage, "completion_tokens")
    if tokens_out is None:
        tokens_out = _get(usage, "output_tokens")
    return int(tokens_in or 0), int(tokens_out or 0)


def cost_from_tokens(
    tokens_in: int,
    tokens_out: int,
    input_per_mtok: float,
    output_per_mtok: float,
) -> float:
    """USD cost given token counts and prices per million tokens."""
    return (tokens_in * input_per_mtok + tokens_out * output_per_mtok) / 1_000_000


def price_per_mtok(input_per_mtok: float, output_per_mtok: float) -> Callable[[Any], float]:
    """Build a cost function from your model's prices per million tokens."""

    def cost(resp: Any) -> float:
        tokens_in, tokens_out = usage_from_response(resp)
        return cost_from_tokens(tokens_in, tokens_out, input_per_mtok, output_per_mtok)

    return cost


def litellm_cost(resp: Any) -> float:
    """Cost from LiteLLM's maintained price data. Returns 0.0 if litellm is
    not installed or does not know the model. Install with:
    pip install "toolreplay[litellm]"
    """
    try:
        import litellm
    except ImportError:
        return 0.0
    try:
        return float(litellm.completion_cost(completion_response=resp))
    except Exception:
        return 0.0
