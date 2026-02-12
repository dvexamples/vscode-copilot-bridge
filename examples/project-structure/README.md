# Project Structure Example — Custom Tools with Copilot Bridge

This example shows how to **add custom tools** to a conversation and use Copilot to analyze a project structure.

## What It Does

1. **Defines a tool** — `list_directory` — that lists files and folders (with optional depth)
2. **Sends a request** to Copilot Bridge with the tool definition
3. **Handles tool calls** — when Copilot returns `tool_calls`, the example executes them locally
4. **Sends tool results back** — appends results as `role: "tool"` messages
5. **Repeats** until Copilot returns a final text response

## Flow

```
User: "Analyze project structure of ./src"
  → Bridge: [Copilot returns tool_calls: list_directory(path: "src")]
  → Client: execute list_directory locally → returns file listing
  → User: [messages + tool result]
  → Bridge: [Copilot reads listing and writes report]
  → Client: prints report
```

## Prerequisites

- [Copilot Bridge](https://marketplace.visualstudio.com/items?itemName=thinkability.copilot-bridge) enabled in VS Code
- `bridge.token` set in VS Code settings
- `BRIDGE_PORT` and `BRIDGE_TOKEN` env vars

## Usage

```bash
# From the examples/project-structure directory
cd examples/project-structure
npm install

# Analyze current directory
BRIDGE_PORT=12345 BRIDGE_TOKEN=your-token npx ts-node index.ts

# Analyze a specific path
BRIDGE_PORT=12345 BRIDGE_TOKEN=your-token npx ts-node index.ts .
BRIDGE_PORT=12345 BRIDGE_TOKEN=your-token npx ts-node index.ts ./src
```

## Tool Structure (OpenAI-compatible)

Tools are defined in the request body:

```json
{
  "tools": [
    {
      "type": "function",
      "function": {
        "name": "list_directory",
        "description": "List files and folders in a directory.",
        "parameters": {
          "type": "object",
          "properties": {
            "path": { "type": "string", "description": "Path to directory" },
            "max_depth": { "type": "number", "description": "Max depth", "default": 2 }
          },
          "required": ["path"]
        }
      }
    }
  ],
  "tool_choice": "auto"
}
```

When the model returns `finish_reason: "tool_calls"`, the client must:

1. Execute each tool with the arguments
2. Append `tool_calls` to `messages` (assistant message)
3. Append `role: "tool"` messages with `tool_call_id` and `content`
4. Send the updated `messages` array in a new request

## Extending

You can add more tools by:

1. Adding to the `tools` array
2. Implementing `executeTool` for your tool name
3. Including tools in the same `messages` array for multi-turn

## See Also

- [hi example](../hi/) — basic usage without tools
- [AGENTS.md](../../AGENTS.md) — tool calling and SSE contract
