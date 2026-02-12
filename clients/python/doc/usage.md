# Copilot Bridge Python Client — Usage Guide

Complete usage examples for the `copilot-bridge-client` library. All methods are **async** and must be awaited.

## Prerequisites

- Copilot Bridge VS Code extension enabled (Command Palette → "Copilot Bridge: Enable")
- `bridge.token` set in VS Code settings
- `bridge.port` configured (or use default 7567)
- Python 3.9+
- GitHub Copilot subscription

---

## Installation

```bash
pip install -e .
# or with dev dependencies for tests
pip install -e ".[dev]"
```

---

## Client Setup

```python
import asyncio
from copilot_bridge import CopilotBridgeClient

# Basic setup
client = CopilotBridgeClient(
    base_url="http://127.0.0.1:7567",
    token="your-bridge-token",  # Must match bridge.token in VS Code
)

# With custom timeout and retries
client = CopilotBridgeClient(
    base_url="http://127.0.0.1:7567",
    token="your-bridge-token",
    timeout=120.0,      # Request timeout in seconds
    max_retries=5,      # Retries on 429 rate limit
)
```

---

## Health Check

No authentication required. Use to verify the bridge is running and Copilot is available.

```python
async def check_health():
    h = await client.health()
    print(f"Bridge OK: {h.ok}")
    print(f"Copilot: {h.copilot}")  # "ok" or "unavailable"
    print(f"VS Code API: {h.api}")  # e.g. "vscode.lm"
    print(f"Features: {h.features}")
    print(f"Active requests: {h.active_requests}")
    if h.reason:
        print(f"Reason: {h.reason}")

asyncio.run(check_health())
```

---

## List Models

Returns available Copilot models. Requires authentication.

```python
async def list_models():
    models = await client.list_models()
    for m in models:
        print(f"  {m.id} (owned by {m.owned_by})")
    return models

asyncio.run(list_models())
```

---

## Get Workspace

Returns the path(s) of the folder(s) open in VS Code. Requires authentication.

```python
async def get_workspace():
    ws = await client.get_workspace()
    print(f"Primary path: {ws.path}")
    for folder in ws.folders:
        print(f"  - {folder.path} ({folder.name or 'unnamed'})")
    return ws

asyncio.run(get_workspace())
```

---

## Chat Completion (Non-Streaming)

Simple request–response chat. Returns the full response when complete.

```python
async def simple_chat():
    result = await client.chat(
        messages=[{"role": "user", "content": "What is 2 + 2?"}],
    )
    msg = result.choices[0].message
    print(msg["content"])
    return result

asyncio.run(simple_chat())
```

### Multi-Turn Conversation

```python
async def multi_turn_chat():
    messages = [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "My name is Alice."},
        {"role": "assistant", "content": "Hello Alice! How can I help you?"},
        {"role": "user", "content": "What's my name?"},
    ]
    result = await client.chat(messages=messages)
    print(result.choices[0].message["content"])

asyncio.run(multi_turn_chat())
```

### With Model Selection

```python
async def chat_with_model():
    models = await client.list_models()
    model_id = models[0].id if models else None

    result = await client.chat(
        messages=[{"role": "user", "content": "Hello!"}],
        model=model_id,
    )
    return result

asyncio.run(chat_with_model())
```

### With Temperature and Max Tokens

```python
async def chat_with_params():
    result = await client.chat(
        messages=[{"role": "user", "content": "Write a haiku."}],
        temperature=0.8,
        max_tokens=100,
    )
    return result

asyncio.run(chat_with_params())
```

---

## Chat Completion (Streaming)

Yields chunks as they arrive. Use for real-time output.

```python
async def stream_chat():
    stream = await client.chat(
        messages=[{"role": "user", "content": "Count from 1 to 5."}],
        stream=True,
    )
    async for chunk in stream:
        for choice in chunk.choices:
            if choice.delta and choice.delta.get("content"):
                print(choice.delta["content"], end="", flush=True)
    print()

asyncio.run(stream_chat())
```

### Collecting Streamed Content

```python
async def collect_stream():
    stream = await client.chat(
        messages=[{"role": "user", "content": "Say hello."}],
        stream=True,
    )
    full_content = []
    async for chunk in stream:
        for choice in chunk.choices:
            if choice.delta and choice.delta.get("content"):
                full_content.append(choice.delta["content"])
    return "".join(full_content)

asyncio.run(collect_stream())
```

---

## Tool Calling

Define tools and let the model decide when to call them. Execute tools locally and send results back.

```python
async def chat_with_tools():
    tools = [
        {
            "type": "function",
            "function": {
                "name": "get_weather",
                "description": "Get the current weather for a location.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "location": {"type": "string", "description": "City name"},
                    },
                    "required": ["location"],
                },
            },
        },
    ]

    messages = [{"role": "user", "content": "What's the weather in Tokyo?"}]
    result = await client.chat(
        messages=messages,
        tools=tools,
        tool_choice="auto",
    )

    choice = result.choices[0]
    if choice.finish_reason == "tool_calls":
        # Model requested tool calls — execute and send results back
        for tc in choice.message.get("tool_calls", []):
            # Execute your tool here
            tool_result = f"Weather in {tc['function']['arguments']}: 72°F"
            messages.append(choice.message)
            messages.append({
                "role": "tool",
                "tool_call_id": tc["id"],
                "content": tool_result,
            })
        # Continue conversation with tool results
        result = await client.chat(messages=messages, tools=tools)
        print(result.choices[0].message["content"])
    else:
        print(choice.message["content"])

asyncio.run(chat_with_tools())
```

### Tool Choice: None (Disable Tools)

```python
async def chat_no_tools():
    result = await client.chat(
        messages=[{"role": "user", "content": "Hello!"}],
        tools=[...],
        tool_choice="none",  # Model won't use tools
    )
    return result

asyncio.run(chat_no_tools())
```

### Tool Choice: Required (Force a Specific Tool)

```python
async def chat_force_tool():
    result = await client.chat(
        messages=[{"role": "user", "content": "Get weather for Paris."}],
        tools=[...],
        tool_choice={"type": "function", "function": {"name": "get_weather"}},
    )
    return result

asyncio.run(chat_force_tool())
```

### Continuous Loop with Sequences of Tool Calls

Use `chat_with_tool_loop()` to avoid duplicating the loop logic. It runs the tool-call cycle until the model returns a final text response.

```python
import json
import os

def execute_tool(name: str, arguments: str) -> str:
    """Execute a tool by name and return the result as a string."""
    args = json.loads(arguments or "{}")
    if name == "list_directory":
        path = args.get("path", ".")
        try:
            entries = os.listdir(path)
            return "\n".join(entries) if entries else "(empty)"
        except Exception as e:
            return f"Error: {e}"
    if name == "get_weather":
        location = args.get("location", "unknown")
        return f"Weather in {location}: 72°F, sunny"
    return f"Unknown tool: {name}"


async def example():
    tools = [
        {
            "type": "function",
            "function": {
                "name": "list_directory",
                "description": "List files and folders in a directory.",
                "parameters": {
                    "type": "object",
                    "properties": {"path": {"type": "string", "description": "Directory path"}},
                    "required": ["path"],
                },
            },
        },
    ]

    messages = [{"role": "user", "content": "List the current directory and summarize what you see."}]

    final = await client.chat_with_tool_loop(
        messages=messages,
        tools=tools,
        execute_tool=execute_tool,
        max_turns=10,
    )
    print(final)


asyncio.run(example())
```

**With async tool executor:**

```python
async def execute_tool_async(name: str, arguments: str) -> str:
    # Simulate async I/O (e.g. network call, DB query)
    await asyncio.sleep(0.1)
    args = json.loads(arguments or "{}")
    if name == "fetch_url":
        # ... async fetch ...
        return "fetched content"
    return "done"

final = await client.chat_with_tool_loop(
    messages=messages,
    tools=tools,
    execute_tool=execute_tool_async,
    max_turns=10,
)
```

**Manual loop (if you need full control):**

If you need to inspect or modify each turn, implement the loop yourself:

```python
messages = [{"role": "user", "content": "List the directory and summarize."}]
for _ in range(10):
    result = await client.chat(messages=messages, tools=tools, tool_choice="auto")
    choice = result.choices[0]
    assistant_msg = choice.message

    if choice.finish_reason in ("stop", "length"):
        print(assistant_msg.get("content", ""))
        break

    if choice.finish_reason == "tool_calls":
        messages.append({"role": "assistant", "content": assistant_msg.get("content"), "tool_calls": assistant_msg.get("tool_calls")})
        for tc in assistant_msg.get("tool_calls", []):
            result_str = execute_tool(tc["function"]["name"], tc["function"]["arguments"])
            messages.append({"role": "tool", "tool_call_id": tc["id"], "content": result_str})
```

---

## Error Handling

```python
from copilot_bridge import (
    CopilotBridgeClient,
    BridgeError,
    UnauthorizedError,
    RateLimitError,
)

async def chat_with_error_handling():
    try:
        result = await client.chat(
            messages=[{"role": "user", "content": "Hi"}],
        )
        print(result.choices[0].message["content"])
    except UnauthorizedError as e:
        print(f"401: Token missing or invalid. {e}")
    except RateLimitError as e:
        print(f"429: Too many requests. Retry after {e.retry_after}s")
    except BridgeError as e:
        print(f"Error {e.status_code}: {e}")

asyncio.run(chat_with_error_handling())
```

---

## Running with asyncio.run()

For scripts, wrap your async code in a main coroutine and run it:

```python
async def main():
    client = CopilotBridgeClient(
        base_url="http://127.0.0.1:7567",
        token="your-token",
    )
    h = await client.health()
    print(h.copilot)
    result = await client.chat(messages=[{"role": "user", "content": "Hi"}])
    print(result.choices[0].message["content"])

if __name__ == "__main__":
    asyncio.run(main())
```

---

## Using with Async Frameworks

### FastAPI

```python
from fastapi import FastAPI
from copilot_bridge import CopilotBridgeClient

app = FastAPI()
client = CopilotBridgeClient(
    base_url="http://127.0.0.1:7567",
    token="your-token",
)

@app.get("/health")
async def proxy_health():
    h = await client.health()
    return {"ok": h.ok, "copilot": h.copilot}

@app.post("/chat")
async def proxy_chat(messages: list[dict]):
    result = await client.chat(messages=messages)
    return result.choices[0].message
```

### Streaming with FastAPI

```python
from fastapi.responses import StreamingResponse

@app.post("/chat/stream")
async def stream_chat(messages: list[dict]):
    async def generate():
        stream = await client.chat(messages=messages, stream=True)
        async for chunk in stream:
            for choice in chunk.choices:
                if choice.delta and choice.delta.get("content"):
                    yield choice.delta["content"]

    return StreamingResponse(generate(), media_type="text/plain")
```

---

## Environment Variables

Use environment variables for configuration:

```python
import os

client = CopilotBridgeClient(
    base_url=os.environ.get("BRIDGE_URL", "http://127.0.0.1:7567"),
    token=os.environ.get("BRIDGE_TOKEN", ""),
)
```

---

## Response Types Reference

| Method | Returns |
|--------|---------|
| `health()` | `HealthResponse` (ok, api, copilot, features, ...) |
| `list_models()` | `list[ModelInfo]` (id, object, owned_by, ...) |
| `get_workspace()` | `WorkspaceResponse` (path, folders) |
| `chat(stream=False)` | `ChatCompletionResponse` (id, choices, usage) |
| `chat(stream=True)` | `AsyncIterator[ChatCompletionChunk]` |
| `chat_with_tool_loop()` | `str | None` (final text after tool loop) |

### ChatCompletionResponse.choices[0]

- `message` — `{"role": "assistant", "content": "...", "tool_calls": [...]}`
- `finish_reason` — `"stop"`, `"length"`, `"tool_calls"`

### ChatCompletionChunk.choices[0]

- `delta` — `{"content": "..."}` or `{"role": "assistant"}` or tool call data
- `finish_reason` — Present in final chunk
