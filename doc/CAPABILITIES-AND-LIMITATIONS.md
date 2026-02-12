# Copilot Bridge: Capabilities and Limitations

This document explains what the Copilot Bridge extension can and cannot do, with emphasis on how it interacts with your project and the Copilot model.

---

## What the Bridge Is

The bridge is a **local HTTP API** that forwards chat completion requests to VS Code's Language Model API (`vscode.lm`), which in turn uses Copilot (and other registered models). It is a **pass-through**: it receives requests, forwards them to the model, and returns responses. It does not execute code, read files, or perform operations on your behalf.

---

## What the Bridge Can Do

| Capability | Description |
|------------|-------------|
| **Chat completions** | Forward prompts to Copilot and return text responses. Supports streaming (SSE) and non-streaming. |
| **Model listing** | Expose available models via `/v1/models` for OpenAI-compatible clients. |
| **Tool calling** | Pass tool definitions to the model; the model can return tool call structures. (The client decides whether to execute them.) |
| **Workspace path** | Return the path of the project folder open in VS Code via `/v1/workspace`. |
| **Health checks** | Provide `/health` endpoint for availability and diagnostic info. |
| **Authentication** | Enforce bearer token on all non-health requests. |
| **Rate limiting** | Limit concurrent chat requests to keep VS Code responsive. |

---

## What the Bridge Cannot Do

| Limitation | Explanation |
|------------|-------------|
| **Execute operations** | The bridge does not read files, write files, run commands, or apply edits. It only sends text to the model and returns text. |
| **Access open files** | The bridge does not inject open file contents, cursor position, or selection into the prompt. Copilot sees only what the client includes in the request. |
| **Make Copilot "do" things** | The model generates text. It cannot touch your filesystem or VS Code. Any file I/O or command execution must be done by the client. |
| **Apply edits** | Unlike Copilot Chat in VS Code, the bridge does not apply suggested edits. It returns text; the client decides what to do with it. |

---

## How Context Reaches the Model

**The model only sees what the client sends.**

```
Client                    Bridge                    Copilot
  |                         |                         |
  |-- messages (prompt) --->|-- forward messages ---->|  (generates text)
  |                         |                         |
  |<-- response text -------|<-- return response ------|
```

- If the client wants Copilot to "see" file contents, the client must read those files and include them in the prompt.
- The bridge does not automatically add open files, workspace context, or editor state.
- Example (arch-doc): The script reads the file tree and key files, sends them in the prompt, receives the doc text, then writes it to disk. The script does the file I/O; the model only produces text.

---

## Client vs Bridge vs Model

| Role | Who | Responsibility |
|------|-----|----------------|
| **Client** | Your script, CLI, or agent | Reads files, sends prompts, receives responses, writes files, runs commands. |
| **Bridge** | VS Code extension | Forwards HTTP requests to the model, returns responses. Pass-through only. |
| **Model** | Copilot | Generates text (explanations, code, suggestions). Does not access files or execute anything. |

---

## Security-Related Limits

- **Local only**: Binds to `127.0.0.1`; not exposed to the network.
- **Token required**: All non-health endpoints require a bearer token.
- **No external calls**: The bridge does not contact external servers; it uses only `vscode.lm`.
- **No telemetry**: No data is collected or transmitted by the extension.

See [doc/SECURITY-REPORT.md](./SECURITY-REPORT.md) for a fuller security analysis.

---

## Optional: Ask Mode

A potential enhancement is `bridge.askModeOnly`: when enabled, the bridge would strip tools from requests so the model never sees tool definitions and cannot return tool calls. That would enforce a text-only, "ask mode" style of interaction. This is not implemented today.

---

## Summary

| Question | Answer |
|----------|--------|
| Can the bridge make Copilot edit files? | No. The bridge returns text; the client must apply edits. |
| Can Copilot see my open files? | Not automatically. Only if the client includes them in the prompt. |
| Can the bridge execute commands? | No. It is a pass-through API. |
| Who reads and writes files? | The client (your script). |
