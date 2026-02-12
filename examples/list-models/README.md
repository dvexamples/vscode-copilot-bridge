# List Models Example

Calls `GET /v1/models` to list all available models from Copilot Bridge.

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

  - copilot (owned_by: copilot)
```

Or with multiple models, one per line.
