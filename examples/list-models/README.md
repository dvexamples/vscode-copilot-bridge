# List Models Example

Calls `GET /v1/models` and prints all available models from Copilot Bridge.

## Prerequisites

- Copilot Bridge enabled in VS Code
- Port and token from "Copilot Bridge: Status"

## Run

```powershell
cd examples\list-models
$env:BRIDGE_PORT = "7567"
$env:BRIDGE_TOKEN = "your-token"
npm run list-models
```

## Output

```
Available models (1):

  - copilot
```

## Environment Variables

| Variable | Description |
|----------|-------------|
| `BRIDGE_PORT` | Port from Copilot Bridge status |
| `BRIDGE_TOKEN` | Bridge auth token |
