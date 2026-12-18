"""Example: testing a tiny agent with toolreplay.

Run once with real tools to save traces:
    pytest --toolreplay-record
After that, plain `pytest` replays the saved traces offline.
"""
from toolreplay import (
    assert_max_cost,
    assert_max_latency,
    assert_no_errors,
    assert_output_schema,
    assert_tool_order,
)


def run_agent(search_flights, book_flight, city: str) -> dict:
    """A stand in for an LLM agent loop that picks tools."""
    options = search_flights(city)
    cheapest = min(options["flights"], key=lambda f: f["price"])
    return book_flight(cheapest["id"])


def real_search(city: str) -> dict:
    return {"flights": [{"id": "F1", "price": 420}, {"id": "F2", "price": 310}]}


def real_book(flight_id: str) -> dict:
    return {"status": "confirmed", "flight_id": flight_id}


def test_agent_books_cheapest_flight(toolreplay):
    search = toolreplay.tool("search_flights", cost=0.001)(real_search)
    book = toolreplay.tool("book_flight", cost=0.002)(real_book)

    result = run_agent(search, book, "Toronto")

    assert result == {"status": "confirmed", "flight_id": "F2"}
    t = toolreplay.trace
    assert_tool_order(t, ["search_flights", "book_flight"], exact=True)
    assert_output_schema(t, "book_flight", {"type": "object", "required": ["status", "flight_id"]})
    assert_no_errors(t)
    assert_max_cost(t, 0.01)
    assert_max_latency(t, 5_000)
    toolreplay.assert_exhausted()
