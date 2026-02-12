"""Data models for Copilot Bridge API responses."""

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class HealthResponse:
    """Response from GET /health."""

    ok: bool
    api: str
    notes: str
    status: str
    copilot: str
    version: str
    features: dict[str, bool]
    active_requests: int
    reason: Optional[str] = None
    model_attempted: Optional[bool] = None


@dataclass
class ModelInfo:
    """Model object from GET /v1/models."""

    id: str
    object: str
    created: int
    owned_by: str
    permission: list
    root: str
    parent: Optional[Any]


@dataclass
class WorkspaceFolder:
    """Workspace folder from GET /v1/workspace."""

    path: str
    name: Optional[str] = None


@dataclass
class WorkspaceResponse:
    """Response from GET /v1/workspace."""

    path: Optional[str]
    folders: list[WorkspaceFolder]


@dataclass
class ChatMessage:
    """Chat message for completions."""

    role: str
    content: Optional[str] = None
    tool_calls: Optional[list[dict]] = None
    tool_call_id: Optional[str] = None


@dataclass
class ChatChoice:
    """Choice in chat completion response."""

    index: int = 0
    message: Optional[dict] = None
    delta: Optional[dict] = None
    finish_reason: Optional[str] = None

    @classmethod
    def from_dict(cls, d: dict) -> "ChatChoice":
        return cls(
            index=d.get("index", 0),
            message=d.get("message"),
            delta=d.get("delta"),
            finish_reason=d.get("finish_reason"),
        )


@dataclass
class ChatCompletionResponse:
    """Response from POST /v1/chat/completions (non-streaming)."""

    id: str
    object: str
    created: int
    model: str
    choices: list[ChatChoice]
    usage: Optional[dict] = None


@dataclass
class ChatCompletionChunk:
    """Streaming chunk from POST /v1/chat/completions."""

    id: str
    object: str
    created: int
    model: str
    choices: list[ChatChoice]
