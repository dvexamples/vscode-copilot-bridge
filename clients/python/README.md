# Copilot Bridge Python Client

Python client library for the [Copilot Bridge](https://marketplace.visualstudio.com/items?itemName=thinkability.copilot-bridge) VS Code extension.

## Capabilities

Exposes all bridge capabilities:

| Capability | Method | Description |
|------------|--------|-------------|
| **Health checks** | `health()` | Check bridge availability, no auth required |
| **Model listing** | `list_models()` | List available models |
| **Workspace path** | `get_workspace()` | Get VS Code workspace folder path(s) |
| **Chat completions** | `chat()` | Non-streaming and streaming |
| **Tool calling** | `chat(tools=...)` | Pass tool definitions, handle tool calls |
| **Authentication** | bearer token | All non-health endpoints require token |
| **Rate limiting** | auto-retry | Retries on 429 with Retry-After backoff |

## Installation

```bash
pip install -e .
# or with dev deps for tests
pip install -e ".[dev]"
```

## Usage

```python
from copilot_bridge import CopilotBridgeClient

client = CopilotBridgeClient(
    base_url="http://127.0.0.1:7567",
    token="your-bridge-token",  # Must match bridge.token in VS Code
)

# Health check (no auth)
h = client.health()
print(h.copilot)  # "ok" when Copilot is available

# List models
models = client.list_models()
print([m.id for m in models])

# Get workspace path
ws = client.get_workspace()
print(ws.path)

# Chat completion
result = client.chat(messages=[{"role": "user", "content": "Hello!"}])
print(result.choices[0].message["content"])

# Streaming
for chunk in client.chat(messages=[...], stream=True):
    delta = chunk.choices[0].delta
    if delta and delta.get("content"):
        print(delta["content"], end="")

# With tools
result = client.chat(
    messages=[{"role": "user", "content": "Use list_dir to show files"}],
    tools=[{"type": "function", "function": {"name": "list_dir", "parameters": {...}}}],
    tool_choice="auto",
)
```

## Exceptions

- `UnauthorizedError` — 401, token missing or invalid
- `RateLimitError` — 429, too many concurrent requests (has `retry_after` attr)
- `BridgeError` — Other HTTP errors

## Testing

### Unit tests (no bridge required)

```bash
pytest tests/unit/ -v
```

### Integration tests (bridge must be running)

1. Enable Copilot Bridge in VS Code (Command Palette → "Copilot Bridge: Enable")
2. Set `bridge.token` in VS Code settings
3. Run:

```bash
BRIDGE_PORT=7567 BRIDGE_TOKEN=your-token pytest tests/integration/ -v -m integration
```

## Requirements

- Python 3.9+
- httpx
- Copilot Bridge extension enabled in VS Code
- GitHub Copilot subscription
