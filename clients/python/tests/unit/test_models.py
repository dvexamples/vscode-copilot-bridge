"""Unit tests for data models."""

import pytest

from copilot_bridge.models import ChatChoice, HealthResponse, ModelInfo, WorkspaceFolder, WorkspaceResponse


def test_choice_from_dict():
    """ChatChoice.from_dict parses correctly."""
    d = {"index": 0, "message": {"role": "assistant", "content": "hi"}, "finish_reason": "stop"}
    c = ChatChoice.from_dict(d)
    assert c.index == 0
    assert c.message == {"role": "assistant", "content": "hi"}
    assert c.finish_reason == "stop"


def test_choice_from_dict_partial():
    """ChatChoice.from_dict handles missing fields."""
    c = ChatChoice.from_dict({})
    assert c.index == 0
    assert c.message is None
    assert c.delta is None
    assert c.finish_reason is None


def test_health_response():
    """HealthResponse fields."""
    h = HealthResponse(
        ok=True,
        api="vscode.lm",
        notes="",
        status="operational",
        copilot="ok",
        version="1.0",
        features={"chat_completions": True},
        active_requests=0,
    )
    assert h.ok is True
    assert h.copilot == "ok"


def test_workspace_folder():
    """WorkspaceFolder holds path and name."""
    f = WorkspaceFolder(path="/foo", name="bar")
    assert f.path == "/foo"
    assert f.name == "bar"


def test_workspace_response():
    """WorkspaceResponse holds path and folders."""
    ws = WorkspaceResponse(path="/foo", folders=[WorkspaceFolder(path="/foo", name="bar")])
    assert ws.path == "/foo"
    assert len(ws.folders) == 1
    assert ws.folders[0].path == "/foo"
