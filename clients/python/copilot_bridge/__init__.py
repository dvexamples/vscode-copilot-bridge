"""
Copilot Bridge Python client.

Exposes the Copilot Bridge extension capabilities:
- Chat completions (streaming and non-streaming)
- Model listing
- Tool calling
- Workspace path
- Health checks
- Authentication
- Rate limiting (client-side retry with Retry-After)
"""

from copilot_bridge.client import (
    BridgeError,
    CopilotBridgeClient,
    RateLimitError,
    UnauthorizedError,
)
from copilot_bridge.models import (
    ChatChoice,
    ChatCompletionChunk,
    ChatCompletionResponse,
    ChatMessage,
    HealthResponse,
    ModelInfo,
    WorkspaceFolder,
    WorkspaceResponse,
)

__all__ = [
    "BridgeError",
    "CopilotBridgeClient",
    "ChatChoice",
    "ChatCompletionChunk",
    "ChatCompletionResponse",
    "ChatMessage",
    "HealthResponse",
    "ModelInfo",
    "RateLimitError",
    "UnauthorizedError",
    "WorkspaceFolder",
    "WorkspaceResponse",
]
