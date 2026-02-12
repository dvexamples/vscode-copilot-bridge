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
"""

import json
import time
from typing import Any, Iterator, Optional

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
    Client for the Copilot Bridge HTTP API.

    Requires the bridge to be enabled in VS Code and a valid bearer token.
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

    def health(self) -> HealthResponse:
        """
        Check bridge health and availability.

        No authentication required.

        Returns:
            HealthResponse with status, copilot availability, features.
        """
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.get(f"{self.base_url}/health", headers=self._headers())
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

    def list_models(self) -> list[ModelInfo]:
        """
        List available models.

        Requires authentication.

        Returns:
            List of ModelInfo objects.
        """
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.get(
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

    def get_workspace(self) -> WorkspaceResponse:
        """
        Get workspace path(s) of the folder(s) open in VS Code.

        Requires authentication.

        Returns:
            WorkspaceResponse with path and folders list.
        """
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.get(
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

    def chat(
        self,
        messages: list[dict[str, Any]],
        model: Optional[str] = None,
        stream: bool = False,
        tools: Optional[list[dict]] = None,
        tool_choice: Optional[str | dict] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> ChatCompletionResponse | Iterator[ChatCompletionChunk]:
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
            ChatCompletionResponse if stream=False, else iterator of chunks.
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
        return self._chat_non_stream(payload)

    def _chat_stream(self, payload: dict[str, Any]) -> Iterator[ChatCompletionChunk]:
        """Stream chat completion; keeps connection open while yielding."""
        for attempt in range(self.max_retries):
            try:
                with httpx.Client(timeout=self.timeout) as http_client:
                    with http_client.stream(
                        "POST",
                        f"{self.base_url}/v1/chat/completions",
                        headers=self._headers(),
                        json=payload,
                    ) as r:
                        self._raise_for_status(r)
                        for chunk in self._stream_chat(r):
                            yield chunk
                return
            except RateLimitError as e:
                wait = e.retry_after or 1
                if attempt < self.max_retries - 1:
                    time.sleep(wait)
                else:
                    raise
        raise BridgeError("Unexpected: no response")

    def _chat_non_stream(self, payload: dict[str, Any]) -> ChatCompletionResponse:
        """Non-streaming chat completion."""
        for attempt in range(self.max_retries):
            try:
                with httpx.Client(timeout=self.timeout) as http_client:
                    resp = http_client.post(
                        f"{self.base_url}/v1/chat/completions",
                        headers=self._headers(),
                        json=payload,
                    )
                    self._raise_for_status(resp)
                    return self._parse_completion(resp.json())
            except RateLimitError as e:
                wait = e.retry_after or 1
                if attempt < self.max_retries - 1:
                    time.sleep(wait)
                else:
                    raise
        raise BridgeError("Unexpected: no response")

    def _stream_chat(self, response: httpx.Response) -> Iterator[ChatCompletionChunk]:
        """Parse SSE stream into ChatCompletionChunk objects."""
        for line in response.iter_lines():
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
