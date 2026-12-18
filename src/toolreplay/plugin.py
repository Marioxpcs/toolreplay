from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Callable

import pytest

from .models import Trace
from .recorder import Recorder
from .replay import Replayer


def pytest_addoption(parser: pytest.Parser) -> None:
    group = parser.getgroup("toolreplay")
    group.addoption(
        "--toolreplay-record",
        action="store_true",
        default=False,
        help="Run real tools and save traces instead of replaying saved ones.",
    )
    parser.addini("toolreplay_dir", "Directory for saved traces", default="tests/traces")


class ToolReplaySession:
    """One session per test. The same test code works in record and replay mode."""

    def __init__(self, path: Path, record: bool, name: str, strict_inputs: bool):
        self.path = path
        self.recording = record
        if record:
            self._recorder: Recorder | None = Recorder(name=name)
            self._replayer: Replayer | None = None
            self._trace = self._recorder.trace
        else:
            if not path.exists():
                pytest.fail(
                    f"No saved trace at {path}. Run once with --toolreplay-record to create it.",
                    pytrace=False,
                )
            self._recorder = None
            self._trace = Trace.load(path)
            self._replayer = Replayer(self._trace, strict_inputs=strict_inputs)

    @property
    def trace(self) -> Trace:
        return self._trace

    def tool(self, name: str | None = None, cost: Any = 0.0) -> Callable:
        """Wrap a tool function. Records real calls, or replays saved ones."""
        if self._recorder is not None:
            return self._recorder.tool(name, cost)
        assert self._replayer is not None
        return self._replayer.tool(name, cost)

    def assert_exhausted(self) -> None:
        if self._replayer is not None:
            self._replayer.assert_exhausted()

    def _finish(self) -> None:
        if self._recorder is not None:
            self._recorder.save(self.path)


def _trace_path(request: pytest.FixtureRequest) -> Path:
    root = Path(request.config.rootpath)
    folder = root / request.config.getini("toolreplay_dir")
    safe = re.sub(r"[^\w.]+", "_", request.node.nodeid).strip("_")
    return folder / f"{safe}.json"


@pytest.fixture
def toolreplay(request: pytest.FixtureRequest):
    record = bool(request.config.getoption("--toolreplay-record"))
    marker = request.node.get_closest_marker("toolreplay")
    strict = bool(marker and marker.kwargs.get("strict_inputs"))
    session = ToolReplaySession(
        _trace_path(request), record, request.node.name, strict_inputs=strict
    )
    yield session
    session._finish()


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers", "toolreplay(strict_inputs=False): configure the toolreplay fixture"
    )
