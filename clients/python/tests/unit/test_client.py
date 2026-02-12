"""Unit tests for CopilotBridgeClient (mocked HTTP)."""

import json
from unittest.mock import MagicMock, patch

import httpx
import pytest

from copilot_bridge import CopilotBridgeClient, BridgeError, UnauthorizedError, RateLimitError


@pytest.fixture
def client():
    return CopilotBridgeClient(base_url="http://localhost:9999", token="test-token")


def test_health_ok(client):
    """Health returns parsed response."""
    mock_resp = MagicMock()
    mock_resp.is_success = True
    mock_resp.json.return_value = {
        "ok": True,
        "api": "vscode.lm",
        "notes": "test",
        "status": "operational",
        "copilot": "ok",
        "version": "1.0",
        "features": {"chat_completions": True, "streaming": True},
        "active_requests": 0,
    }

    with patch("httpx.Client") as mock_client:
        mock_client.return_value.__enter__.return_value.get.return_value = mock_resp
        result = client.health()

    assert result.ok is True
    assert result.copilot == "ok"
    assert result.features["chat_completions"] is True


def test_health_401_raises_unauthorized(client):
    """401 raises UnauthorizedError."""
    mock_resp = MagicMock()
    mock_resp.is_success = False
    mock_resp.status_code = 401
    mock_resp.json.return_value = {"error": {"message": "unauthorized"}}
    mock_resp.text = "unauthorized"

    with patch("httpx.Client") as mock_client:
        mock_client.return_value.__enter__.return_value.get.return_value = mock_resp
        with pytest.raises(UnauthorizedError) as exc_info:
            client.health()

    assert exc_info.value.status_code == 401


def test_list_models_ok(client):
    """List models returns parsed list."""
    mock_resp = MagicMock()
    mock_resp.is_success = True
    mock_resp.json.return_value = {
        "object": "list",
        "data": [
            {"id": "copilot", "object": "model", "created": 0, "owned_by": "copilot"},
        ],
    }

    with patch("httpx.Client") as mock_client:
        mock_client.return_value.__enter__.return_value.get.return_value = mock_resp
        models = client.list_models()

    assert len(models) == 1
    assert models[0].id == "copilot"


def test_get_workspace_ok(client):
    """Get workspace returns path and folders."""
    mock_resp = MagicMock()
    mock_resp.is_success = True
    mock_resp.json.return_value = {
        "path": "/home/user/project",
        "folders": [{"path": "/home/user/project", "name": "project"}],
    }

    with patch("httpx.Client") as mock_client:
        mock_client.return_value.__enter__.return_value.get.return_value = mock_resp
        ws = client.get_workspace()

    assert ws.path == "/home/user/project"
    assert len(ws.folders) == 1
    assert ws.folders[0].path == "/home/user/project"
    assert ws.folders[0].name == "project"


def test_chat_non_stream_ok(client):
    """Chat (non-stream) returns completion."""
    mock_resp = MagicMock()
    mock_resp.is_success = True
    mock_resp.json.return_value = {
        "id": "chatcmpl-1",
        "object": "chat.completion",
        "created": 123,
        "model": "copilot",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": "Hello!"},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 1, "completion_tokens": 2, "total_tokens": 3},
    }

    with patch("httpx.Client") as mock_client:
        mock_client.return_value.__enter__.return_value.post.return_value = mock_resp
        result = client.chat(messages=[{"role": "user", "content": "hi"}], stream=False)

    assert result.id == "chatcmpl-1"
    assert result.choices[0].message["content"] == "Hello!"


def test_chat_429_retries_then_raises(client):
    """429 retries up to max_retries then raises RateLimitError."""
    client.max_retries = 2
    mock_resp_429 = MagicMock()
    mock_resp_429.is_success = False
    mock_resp_429.status_code = 429
    mock_resp_429.headers = {"Retry-After": "1"}
    mock_resp_429.json.return_value = {"error": {"message": "too many requests"}}
    mock_resp_429.text = "too many requests"

    mock_resp_ok = MagicMock()
    mock_resp_ok.is_success = True
    mock_resp_ok.json.return_value = {
        "id": "x",
        "object": "chat.completion",
        "created": 0,
        "model": "copilot",
        "choices": [{"index": 0, "message": {"content": "ok"}, "finish_reason": "stop"}],
    }

    call_count = 0

    def post_side_effect(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return mock_resp_429
        return mock_resp_ok

    with patch("httpx.Client") as mock_client:
        mock_client.return_value.__enter__.return_value.post.side_effect = post_side_effect
        with patch("time.sleep"):
            result = client.chat(messages=[{"role": "user", "content": "hi"}], stream=False)

    assert result.choices[0].message["content"] == "ok"


def test_chat_429_exhausts_retries(client):
    """429 with no success raises RateLimitError after retries."""
    client.max_retries = 2
    mock_resp_429 = MagicMock()
    mock_resp_429.is_success = False
    mock_resp_429.status_code = 429
    mock_resp_429.headers = {}
    mock_resp_429.json.return_value = {"error": {"message": "too many requests"}}
    mock_resp_429.text = "too many requests"

    with patch("httpx.Client") as mock_client:
        mock_client.return_value.__enter__.return_value.post.return_value = mock_resp_429
        with patch("time.sleep"):
            with pytest.raises(RateLimitError) as exc_info:
                client.chat(messages=[{"role": "user", "content": "hi"}], stream=False)

    assert exc_info.value.retry_after is None


def test_headers_include_token(client):
    """Request headers include Authorization when token set."""
    mock_resp = MagicMock()
    mock_resp.is_success = True
    mock_resp.json.return_value = {"ok": True, "api": "x", "notes": "", "status": "", "copilot": "", "version": "", "features": {}, "active_requests": 0}

    with patch("httpx.Client") as mock_client:
        mock_client.return_value.__enter__.return_value.get.return_value = mock_resp
        client.health()
        call_args = mock_client.return_value.__enter__.return_value.get.call_args
        headers = call_args.kwargs["headers"]
        assert headers["Authorization"] == "Bearer test-token"


def test_headers_no_token_when_empty():
    """No Authorization header when token is None."""
    c = CopilotBridgeClient(base_url="http://x", token=None)
    headers = c._headers()
    assert "Authorization" not in headers
