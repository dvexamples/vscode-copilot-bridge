# Hi Example

Sends a simple "hi" message to Copilot Bridge and prints the response.

## Prerequisites

- Copilot Bridge extension enabled in VS Code
- Port and token from "Copilot Bridge: Status"

## Run

```powershell
$env:BRIDGE_PORT = "12345"   # from status
$env:BRIDGE_TOKEN = "your-token"
npm run hi
```

Or with `ts-node` directly:

```powershell
$env:BRIDGE_PORT = "12345"; $env:BRIDGE_TOKEN = "your-token"; npx ts-node index.ts
```
