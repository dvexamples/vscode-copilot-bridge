"""Unit tests for CopilotBridgeClient (mocked HTTP)."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from copilot_bridge import (
    BridgeError,
    CopilotBridgeClient,
    RateLimitError,
    UnauthorizedError,
)


@pytest.fixture
def client():
    return CopilotBridgeClient(base_url="http://localhost:9999", token="test-token")


def _make_async_client_mock(get_return=None, post_return=None):
    """Create mock AsyncClient with async context manager and methods."""
    mock_instance = MagicMock()
    if get_return is not None:
        mock_instance.get = AsyncMock(return_value=get_return)
    if post_return is not None:
        mock_instance.post = AsyncMock(return_value=post_return)
    mock_instance.__aenter__ = AsyncMock(return_value=mock_instance)
    mock_instance.__aexit__ = AsyncMock(return_value=None)
    return mock_instance


@pytest.mark.asyncio
async def test_health_ok(client):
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

    mock_client = _make_async_client_mock(get_return=mock_resp)
    with patch("httpx.AsyncClient", return_value=mock_client):
        result = await client.health()

    assert result.ok is True
    assert result.copilot == "ok"
    assert result.features["chat_completions"] is True


@pytest.mark.asyncio
async def test_health_401_raises_unauthorized(client):
    """401 raises UnauthorizedError."""
    mock_resp = MagicMock()
    mock_resp.is_success = False
    mock_resp.status_code = 401
    mock_resp.json.return_value = {"error": {"message": "unauthorized"}}
    mock_resp.text = "unauthorized"

    mock_client = _make_async_client_mock(get_return=mock_resp)
    with patch("httpx.AsyncClient", return_value=mock_client):
        with pytest.raises(UnauthorizedError) as exc_info:
            await client.health()

    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_list_models_ok(client):
    """List models returns parsed list."""
    mock_resp = MagicMock()
    mock_resp.is_success = True
    mock_resp.json.return_value = {
        "object": "list",
        "data": [
            {"id": "copilot", "object": "model", "created": 0, "owned_by": "copilot"},
        ],
    }

    mock_client = _make_async_client_mock(get_return=mock_resp)
    with patch("httpx.AsyncClient", return_value=mock_client):
        models = await client.list_models()

    assert len(models) == 1
    assert models[0].id == "copilot"


@pytest.mark.asyncio
async def test_get_workspace_ok(client):
    """Get workspace returns path and folders."""
    mock_resp = MagicMock()
    mock_resp.is_success = True
    mock_resp.json.return_value = {
        "path": "/home/user/project",
        "folders": [{"path": "/home/user/project", "name": "project"}],
    }

    mock_client = _make_async_client_mock(get_return=mock_resp)
    with patch("httpx.AsyncClient", return_value=mock_client):
        ws = await client.get_workspace()

    assert ws.path == "/home/user/project"
    assert len(ws.folders) == 1
    assert ws.folders[0].path == "/home/user/project"
    assert ws.folders[0].name == "project"


@pytest.mark.asyncio
async def test_chat_non_stream_ok(client):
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

    mock_client = _make_async_client_mock(post_return=mock_resp)
    with patch("httpx.AsyncClient", return_value=mock_client):
        result = await client.chat(
            messages=[{"role": "user", "content": "hi"}], stream=False
        )

    assert result.id == "chatcmpl-1"
    assert result.choices[0].message["content"] == "Hello!"


@pytest.mark.asyncio
async def test_chat_429_retries_then_succeeds(client):
    """429 retries up to max_retries then succeeds."""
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
        "choices": [
            {"index": 0, "message": {"content": "ok"}, "finish_reason": "stop"}
        ],
    }

    call_count = 0

    async def post_side_effect(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return mock_resp_429
        return mock_resp_ok

    mock_client = _make_async_client_mock()
    mock_client.post = AsyncMock(side_effect=post_side_effect)

    with patch("httpx.AsyncClient", return_value=mock_client):
        with patch("asyncio.sleep", new_callable=AsyncMock):
            result = await client.chat(
                messages=[{"role": "user", "content": "hi"}], stream=False
            )

    assert result.choices[0].message["content"] == "ok"


@pytest.mark.asyncio
async def test_chat_429_exhausts_retries(client):
    """429 with no success raises RateLimitError after retries."""
    client.max_retries = 2
    mock_resp_429 = MagicMock()
    mock_resp_429.is_success = False
    mock_resp_429.status_code = 429
    mock_resp_429.headers = {}
    mock_resp_429.json.return_value = {"error": {"message": "too many requests"}}
    mock_resp_429.text = "too many requests"

    mock_client = _make_async_client_mock(post_return=mock_resp_429)

    with patch("httpx.AsyncClient", return_value=mock_client):
        with patch("asyncio.sleep", new_callable=AsyncMock):
            with pytest.raises(RateLimitError) as exc_info:
                await client.chat(
                    messages=[{"role": "user", "content": "hi"}], stream=False
                )

    assert exc_info.value.retry_after is None


@pytest.mark.asyncio
async def test_headers_include_token(client):
    """Request headers include Authorization when token set."""
    mock_resp = MagicMock()
    mock_resp.is_success = True
    mock_resp.json.return_value = {
        "ok": True,
        "api": "x",
        "notes": "",
        "status": "",
        "copilot": "",
        "version": "",
        "features": {},
        "active_requests": 0,
    }

    mock_client = _make_async_client_mock(get_return=mock_resp)
    with patch("httpx.AsyncClient", return_value=mock_client):
        await client.health()
        call_args = mock_client.get.call_args
        headers = call_args.kwargs["headers"]
        assert headers["Authorization"] == "Bearer test-token"


def test_headers_no_token_when_empty():
    """No Authorization header when token is None."""
    c = CopilotBridgeClient(base_url="http://x", token=None)
    headers = c._headers()
    assert "Authorization" not in headers


@pytest.mark.asyncio
async def test_chat_streaming_yields_chunks(client):
    """Chat streaming yields chunks via async iterator."""
    mock_stream_resp = MagicMock()
    mock_stream_resp.is_success = True

    async def aiter_lines():
        yield "data: {\"id\":\"1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"x\",\"choices\":[{\"index\":0,\"delta\":{\"content\":\"Hi\"}}]}"
        yield "data: [DONE]"

    mock_stream_resp.aiter_lines = aiter_lines

    mock_stream_ctx = MagicMock()
    mock_stream_ctx.__aenter__ = AsyncMock(return_value=mock_stream_resp)
    mock_stream_ctx.__aexit__ = AsyncMock(return_value=None)

    mock_client = MagicMock()
    mock_client.stream = MagicMock(return_value=mock_stream_ctx)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=None)

    with patch("httpx.AsyncClient", return_value=mock_client):
        stream = await client.chat(
            messages=[{"role": "user", "content": "hi"}], stream=True
        )
        chunks = []
        async for chunk in stream:
            chunks.append(chunk)

    assert len(chunks) == 1
    assert chunks[0].choices[0].delta == {"content": "Hi"}


@pytest.mark.asyncio
async def test_chat_with_tool_loop(client):
    """chat_with_tool_loop executes tools and returns final response."""
    from copilot_bridge.models import ChatChoice

    tool_calls_response = MagicMock()
    tool_calls_response.choices = [
        ChatChoice(
            index=0,
            message={
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "call_1",
                        "type": "function",
                        "function": {"name": "ping", "arguments": "{}"},
                    },
                ],
            },
            finish_reason="tool_calls",
        )
    ]

    final_response = MagicMock()
    final_response.choices = [
        ChatChoice(
            index=0,
            message={"role": "assistant", "content": "Pong!"},
            finish_reason="stop",
        )
    ]

    call_count = 0

    async def chat_side_effect(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return tool_calls_response
        return final_response

    with patch.object(client, "chat", side_effect=chat_side_effect):
        result = await client.chat_with_tool_loop(
            messages=[{"role": "user", "content": "ping"}],
            tools=[{"type": "function", "function": {"name": "ping", "parameters": {}}}],
            execute_tool=lambda name, args: "pong",
            max_turns=5,
        )

    assert result == "Pong!"
    assert call_count == 2


@pytest.mark.asyncio
async def test_chat_with_tool_loop_async_executor(client):
    """chat_with_tool_loop supports async execute_tool."""
    from copilot_bridge.models import ChatChoice

    tool_calls_response = MagicMock()
    tool_calls_response.choices = [
        ChatChoice(
            index=0,
            message={
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {"id": "c1", "type": "function", "function": {"name": "x", "arguments": "{}"}},
                ],
            },
            finish_reason="tool_calls",
        )
    ]
    final_response = MagicMock()
    final_response.choices = [
        ChatChoice(
            index=0,
            message={"role": "assistant", "content": "Done"},
            finish_reason="stop",
        )
    ]

    async def execute_tool_async(name: str, args: str) -> str:
        return f"result of {name}"

    call_count = 0

    async def chat_side_effect(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        return tool_calls_response if call_count == 1 else final_response

    with patch.object(client, "chat", side_effect=chat_side_effect):
        result = await client.chat_with_tool_loop(
            messages=[{"role": "user", "content": "go"}],
            tools=[{"type": "function", "function": {"name": "x", "parameters": {}}}],
            execute_tool=execute_tool_async,
        )
    assert result == "Done"
