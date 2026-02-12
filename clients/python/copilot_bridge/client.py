"""
Copilot Bridge Python client.

Exposes Copilot Bridge extension capabilities:
- Chat completions (streaming and non-streaming)
- Model listing
- Tool calling
- Workspace path
- Health checks
- Authentication (bearer token)
- Rate limiting (retry with Retry-After on 429)

All methods are async and use httpx.AsyncClient.
"""

import asyncio
import json
from collections.abc import AsyncIterator, Callable
from typing import Any, Optional

import httpx

from copilot_bridge.models import (
    ChatChoice,
    ChatCompletionChunk,
    ChatCompletionResponse,
    HealthResponse,
    ModelInfo,
    WorkspaceFolder,
    WorkspaceResponse,
)


class BridgeError(Exception):
    """Base exception for Copilot Bridge client errors."""

    def __init__(self, message: str, status_code: Optional[int] = None, body: Optional[dict] = None):
        super().__init__(message)
        self.status_code = status_code
        self.body = body


class UnauthorizedError(BridgeError):
    """401 Unauthorized — token missing or invalid."""


class RateLimitError(BridgeError):
    """429 Too Many Requests — concurrent limit exceeded."""

    def __init__(self, message: str, retry_after: Optional[int] = None, **kwargs):
        super().__init__(message, **kwargs)
        self.retry_after = retry_after


class CopilotBridgeClient:
    """
    Async client for the Copilot Bridge HTTP API.

    Requires the bridge to be enabled in VS Code and a valid bearer token.
    All methods are coroutines and must be awaited.
    """

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:7567",
        token: Optional[str] = None,
        timeout: float = 60.0,
        max_retries: int = 3,
    ):
        """
        Initialize the client.

        Args:
            base_url: Bridge base URL (default 127.0.0.1:7567).
            token: Bearer token (must match bridge.token in VS Code).
            timeout: Request timeout in seconds.
            max_retries: Max retries on 429 (rate limit).
        """
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self.max_retries = max_retries

    def _headers(self) -> dict[str, str]:
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def _raise_for_status(self, response: httpx.Response) -> None:
        if response.is_success:
            return
        try:
            body = response.json()
        except Exception:
            body = None
        err_msg = body.get("error", {}).get("message", response.text) if body else response.text
        if response.status_code == 401:
            raise UnauthorizedError(err_msg, status_code=401, body=body)
        if response.status_code == 429:
            retry_after = None
            if "Retry-After" in response.headers:
                try:
                    retry_after = int(response.headers["Retry-After"])
                except ValueError:
                    pass
            raise RateLimitError(
                err_msg,
                status_code=429,
                body=body,
                retry_after=retry_after,
            )
        raise BridgeError(
            f"HTTP {response.status_code}: {err_msg}",
            status_code=response.status_code,
            body=body,
        )

    async def health(self) -> HealthResponse:
        """
        Check bridge health and availability.

        No authentication required.

        Returns:
            HealthResponse with status, copilot availability, features.
        """
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(f"{self.base_url}/health", headers=self._headers())
        self._raise_for_status(resp)
        data = resp.json()
        return HealthResponse(
            ok=data.get("ok", True),
            api=data.get("api", ""),
            notes=data.get("notes", ""),
            status=data.get("status", ""),
            copilot=data.get("copilot", ""),
            version=data.get("version", ""),
            features=data.get("features", {}),
            active_requests=data.get("active_requests", 0),
            reason=data.get("reason"),
            model_attempted=data.get("model_attempted"),
        )

    async def list_models(self) -> list[ModelInfo]:
        """
        List available models.

        Requires authentication.

        Returns:
            List of ModelInfo objects.
        """
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(
                f"{self.base_url}/v1/models",
                headers=self._headers(),
            )
        self._raise_for_status(resp)
        data = resp.json()
        models = []
        for m in data.get("data", []):
            models.append(
                ModelInfo(
                    id=m.get("id", ""),
                    object=m.get("object", "model"),
                    created=m.get("created", 0),
                    owned_by=m.get("owned_by", ""),
                    permission=m.get("permission", []),
                    root=m.get("root", ""),
                    parent=m.get("parent"),
                )
            )
        return models

    async def get_workspace(self) -> WorkspaceResponse:
        """
        Get workspace path(s) of the folder(s) open in VS Code.

        Requires authentication.

        Returns:
            WorkspaceResponse with path and folders list.
        """
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(
                f"{self.base_url}/v1/workspace",
                headers=self._headers(),
            )
        self._raise_for_status(resp)
        data = resp.json()
        folders = [
            WorkspaceFolder(path=f.get("path", ""), name=f.get("name"))
            for f in data.get("folders", [])
        ]
        return WorkspaceResponse(
            path=data.get("path"),
            folders=folders,
        )

    async def chat(
        self,
        messages: list[dict[str, Any]],
        model: Optional[str] = None,
        stream: bool = False,
        tools: Optional[list[dict]] = None,
        tool_choice: Optional[str | dict] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> ChatCompletionResponse | AsyncIterator[ChatCompletionChunk]:
        """
        Create a chat completion.

        Supports streaming and tool calling. On 429, retries with backoff.

        Args:
            messages: List of chat messages (role, content, etc.).
            model: Model ID (optional; bridge picks default).
            stream: If True, yields chunks; if False, returns full response.
            tools: Optional tool definitions for tool calling.
            tool_choice: 'auto', 'none', or {type, function: {name}}.
            temperature: Sampling temperature.
            max_tokens: Max tokens in response.

        Returns:
            ChatCompletionResponse if stream=False, else async iterator of chunks.
        """
        payload: dict[str, Any] = {"messages": messages}
        if model:
            payload["model"] = model
        if stream:
            payload["stream"] = True
        if tools is not None:
            payload["tools"] = tools
        if tool_choice is not None:
            payload["tool_choice"] = tool_choice
        if temperature is not None:
            payload["temperature"] = temperature
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens

        if stream:
            return self._chat_stream(payload)
        return await self._chat_non_stream(payload)

    async def chat_with_tool_loop(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict],
        execute_tool: Callable[[str, str], str | Any],
        *,
        model: Optional[str] = None,
        tool_choice: str | dict = "auto",
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        max_turns: int = 10,
    ) -> Optional[str]:
        """
        Run a chat completion loop that automatically executes tool calls
        and feeds results back until the model returns a final text response.

        Args:
            messages: Initial chat messages.
            tools: Tool definitions (OpenAI format).
            execute_tool: Callable (name, arguments_json) -> result string.
                Can be sync or async; async callables are awaited.
            model: Optional model ID.
            tool_choice: 'auto', 'none', or {type, function: {name}}.
            temperature: Optional sampling temperature.
            max_tokens: Optional max tokens.
            max_turns: Max tool-call rounds before giving up (default 10).

        Returns:
            Final assistant text content, or None if max_turns reached.
        """
        for _ in range(max_turns):
            result = await self.chat(
                messages=messages,
                model=model,
                stream=False,
                tools=tools,
                tool_choice=tool_choice,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            choice = result.choices[0]
            assistant_msg = choice.message

            msg_for_history: dict[str, Any] = {
                "role": "assistant",
                "content": assistant_msg.get("content") or None,
                "tool_calls": assistant_msg.get("tool_calls"),
            }

            if choice.finish_reason in ("stop", "length"):
                return assistant_msg.get("content") or None

            if choice.finish_reason == "tool_calls":
                messages.append(msg_for_history)
                for tc in assistant_msg.get("tool_calls", []):
                    fn_name = tc["function"]["name"]
                    fn_args = tc["function"].get("arguments", "{}")
                    result_val = execute_tool(fn_name, fn_args)
                    if asyncio.iscoroutine(result_val):
                        result_str = await result_val
                    else:
                        result_str = str(result_val)
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "content": result_str,
                    })
            else:
                return assistant_msg.get("content") or None

        return None

    async def _chat_stream(
        self, payload: dict[str, Any]
    ) -> AsyncIterator[ChatCompletionChunk]:
        """Stream chat completion; keeps connection open while yielding."""
        for attempt in range(self.max_retries):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as http_client:
                    async with http_client.stream(
                        "POST",
                        f"{self.base_url}/v1/chat/completions",
                        headers=self._headers(),
                        json=payload,
                    ) as r:
                        self._raise_for_status(r)
                        async for chunk in self._stream_chat(r):
                            yield chunk
                return
            except RateLimitError as e:
                wait = e.retry_after or 1
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(wait)
                else:
                    raise
        raise BridgeError("Unexpected: no response")

    async def _chat_non_stream(self, payload: dict[str, Any]) -> ChatCompletionResponse:
        """Non-streaming chat completion."""
        for attempt in range(self.max_retries):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as http_client:
                    resp = await http_client.post(
                        f"{self.base_url}/v1/chat/completions",
                        headers=self._headers(),
                        json=payload,
                    )
                    self._raise_for_status(resp)
                    return self._parse_completion(resp.json())
            except RateLimitError as e:
                wait = e.retry_after or 1
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(wait)
                else:
                    raise
        raise BridgeError("Unexpected: no response")

    async def _stream_chat(
        self, response: httpx.Response
    ) -> AsyncIterator[ChatCompletionChunk]:
        """Parse SSE stream into ChatCompletionChunk objects."""
        async for line in response.aiter_lines():
            if line.startswith("data: "):
                data = line[6:].strip()
                if data == "[DONE]":
                    return
                try:
                    obj = json.loads(data)
                except json.JSONDecodeError:
                    continue
                choices_raw = obj.get("choices", [])
                if choices_raw:
                    choices = [ChatChoice.from_dict(c) for c in choices_raw]
                    yield ChatCompletionChunk(
                        id=obj.get("id", ""),
                        object=obj.get("object", ""),
                        created=obj.get("created", 0),
                        model=obj.get("model", ""),
                        choices=choices,
                    )

    def _parse_completion(self, data: dict) -> ChatCompletionResponse:
        choices = [ChatChoice.from_dict(c) for c in data.get("choices", [])]
        return ChatCompletionResponse(
            id=data.get("id", ""),
            object=data.get("object", ""),
            created=data.get("created", 0),
            model=data.get("model", ""),
            choices=choices,
            usage=data.get("usage"),
        )
