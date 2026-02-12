# Copilot Bridge Python Client

Python client library for the [Copilot Bridge](https://marketplace.visualstudio.com/items?itemName=thinkability.copilot-bridge) VS Code extension.

## Capabilities

Exposes all bridge capabilities:

| Capability | Method | Description |
|------------|--------|-------------|
| **Health checks** | `await health()` | Check bridge availability, no auth required |
| **Model listing** | `await list_models()` | List available models |
| **Workspace path** | `await get_workspace()` | Get VS Code workspace folder path(s) |
| **Chat completions** | `await chat()` / `async for` | Non-streaming and streaming |
| **Tool loop** | `await chat_with_tool_loop()` | Continuous tool-call loop until final response |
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

All methods are async and must be awaited. Use `asyncio.run()` or an async framework.

```python
import asyncio
from copilot_bridge import CopilotBridgeClient

async def main():
    client = CopilotBridgeClient(
        base_url="http://127.0.0.1:7567",
        token="your-bridge-token",  # Must match bridge.token in VS Code
    )

    # Health check (no auth)
    h = await client.health()
    print(h.copilot)  # "ok" when Copilot is available

    # List models
    models = await client.list_models()
    print([m.id for m in models])

    # Get workspace path
    ws = await client.get_workspace()
    print(ws.path)

    # Chat completion
    result = await client.chat(messages=[{"role": "user", "content": "Hello!"}])
    print(result.choices[0].message["content"])

    # Streaming
    stream = await client.chat(messages=[...], stream=True)
    async for chunk in stream:
        delta = chunk.choices[0].delta
        if delta and delta.get("content"):
            print(delta["content"], end="")

    # With tools
    result = await client.chat(
        messages=[{"role": "user", "content": "Use list_dir to show files"}],
        tools=[{"type": "function", "function": {"name": "list_dir", "parameters": {...}}}],
        tool_choice="auto",
    )

    # Tool loop (no manual loop — executes tools until final response)
    final = await client.chat_with_tool_loop(
        messages=[{"role": "user", "content": "List . and summarize"}],
        tools=[...],
        execute_tool=lambda name, args: "result",
    )

asyncio.run(main())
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

## Full Usage Guide

See [doc/usage.md](doc/usage.md) for all usage examples including:

- Health check, model listing, workspace path
- Chat (non-streaming and streaming)
- `chat_with_tool_loop()` — continuous tool-call loop (no manual loop needed)
- Tool calling with multi-turn flow
- Error handling
- Integration with FastAPI and other async frameworks

## Requirements

- Python 3.9+
- httpx
- Copilot Bridge extension enabled in VS Code
- GitHub Copilot subscription
