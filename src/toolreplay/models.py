from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class ToolCall(BaseModel):
    """One recorded tool call."""

    name: str
    input: dict[str, Any] = Field(default_factory=dict)
    output: Any = None
    latency_ms: float = 0.0
    cost_usd: float = 0.0
    error: str | None = None


class Trace(BaseModel):
    """An ordered list of tool calls from one agent run."""

    name: str = "trace"
    calls: list[ToolCall] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @property
    def tool_names(self) -> list[str]:
        return [c.name for c in self.calls]

    @property
    def total_cost_usd(self) -> float:
        return sum(c.cost_usd for c in self.calls)

    @property
    def total_latency_ms(self) -> float:
        return sum(c.latency_ms for c in self.calls)

    def calls_for(self, name: str) -> list[ToolCall]:
        return [c for c in self.calls if c.name == name]

    def save(self, path: str | Path) -> Path:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.model_dump(), indent=2, sort_keys=True) + "\n")
        return p

    @classmethod
    def load(cls, path: str | Path) -> "Trace":
        return cls.model_validate_json(Path(path).read_text())
