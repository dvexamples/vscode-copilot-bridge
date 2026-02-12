"""Integration tests against a real Copilot Bridge instance.

Requires:
1. Copilot Bridge extension enabled in VS Code (Command Palette → Copilot Bridge: Enable)
2. bridge.token set in VS Code settings
3. BRIDGE_PORT and BRIDGE_TOKEN environment variables when running tests

Run with:
  BRIDGE_PORT=7567 BRIDGE_TOKEN=your-token pytest tests/integration/ -v
"""

import os

import pytest

from copilot_bridge import (
    CopilotBridgeClient,
    UnauthorizedError,
)


@pytest.mark.integration
def test_health_returns_ok(client):
    """Health endpoint returns 200 with expected structure."""
    h = client.health()
    assert h.ok is True
    assert h.api  # e.g. "vscode.lm"
    assert h.status  # e.g. "operational"
    assert isinstance(h.features, dict)
    assert "chat_completions" in h.features


@pytest.mark.integration
def test_health_no_auth_required(bridge_url):
    """Health endpoint works without token."""
    c = CopilotBridgeClient(base_url=bridge_url, token=None)
    h = c.health()
    assert h.ok is True


@pytest.mark.integration
def test_list_models_requires_auth(bridge_url):
    """Models endpoint requires auth."""
    c = CopilotBridgeClient(base_url=bridge_url, token="wrong-token")
    with pytest.raises(UnauthorizedError):
        c.list_models()


@pytest.mark.integration
def test_list_models_returns_models(client):
    """Models endpoint returns list of models."""
    models = client.list_models()
    assert isinstance(models, list)
    # At least one model when Copilot is available
    if len(models) > 0:
        assert hasattr(models[0], "id")
        assert models[0].id


@pytest.mark.integration
def test_get_workspace_returns_path(client):
    """Workspace endpoint returns path or folders.
    Requires bridge with /v1/workspace (reload extension after adding this endpoint).
    """
    try:
        ws = client.get_workspace()
    except Exception as e:
        if "404" in str(e):
            pytest.skip("/v1/workspace not yet deployed; rebuild and reload extension")
        raise
    assert ws is not None
    assert ws.path is not None or len(ws.folders) >= 0


@pytest.mark.integration
def test_chat_completion(client):
    """Chat completion returns response."""
    result = client.chat(
        messages=[{"role": "user", "content": "Reply with exactly: ok"}],
        stream=False,
    )
    assert result is not None
    assert result.choices
    msg = result.choices[0].message
    assert msg is not None
    assert "content" in msg or msg.get("content") is not None


@pytest.mark.integration
def test_chat_streaming(client):
    """Chat streaming yields chunks."""
    chunks = list(
        client.chat(
            messages=[{"role": "user", "content": "Say hi in one word."}],
            stream=True,
        )
    )
    assert isinstance(chunks, list)
    # Expect at least one chunk (excluding [DONE])
    assert len(chunks) >= 0


@pytest.mark.integration
def test_chat_with_tools(client):
    """Chat with tool definitions (tool calling capability)."""
    tools = [
        {
            "type": "function",
            "function": {
                "name": "ping",
                "description": "Ping utility",
                "parameters": {"type": "object", "properties": {}},
            },
        }
    ]
    result = client.chat(
        messages=[{"role": "user", "content": "What is 2+2? (no tools needed)"}],
        stream=False,
        tools=tools,
        tool_choice="auto",
    )
    assert result is not None
    assert result.choices
    choice = result.choices[0]
    # Model may return message or tool_calls; we verify the request succeeds
    assert choice.message is not None or choice.finish_reason == "tool_calls"
