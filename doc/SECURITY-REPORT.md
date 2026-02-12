# Security Analysis: Copilot Bridge VS Code Extension

This document provides a security review of the **Copilot Bridge** VS Code extension—a local HTTP bridge that exposes GitHub Copilot via an OpenAI-compatible API on localhost.

---

## Strengths

| Aspect | Details |
|--------|---------|
| **Binding** | Server binds only to `127.0.0.1` (hardcoded in `config.ts`). No config to bind to `0.0.0.0` or other interfaces. |
| **Authentication** | Bearer token required for all routes except `/health`. Empty token blocks access. |
| **No External Calls** | Uses only VS Code's `vscode.lm` API. No `fetch`, `http.request`, or other outbound network calls. |
| **No Code Execution** | No `eval`, `Function()`, `child_process`, or similar. |
| **Token Handling** | Tokens are not logged. AGENTS.md explicitly forbids logging bearer tokens. |
| **Untrusted Workspaces** | `untrustedWorkspaces: false` – extension does not run in untrusted workspaces. |
| **Rate Limiting** | Concurrency limited via `bridge.maxConcurrent` (default 1). |

---

## Risks and Concerns

### 1. No Request Body Size Limit (Moderate)

The `readJson` function in `src/http/utils.ts` accumulates the entire request body without any limit:

```typescript
export const readJson = <T = unknown>(req: IncomingMessage): Promise<T> =>
  new Promise<T>((resolve, reject) => {
    let data = '';
    req.on('data', (c) => (data += c));
    req.on('end', () => {
      try {
        resolve((data ? JSON.parse(data) : {}) as T);
      } catch (e) {
        reject(e);
      }
    });
    req.on('error', reject);
  });
```

- A local client could send arbitrarily large JSON payloads.
- **Risk:** Memory exhaustion or high CPU from parsing huge payloads.
- **Mitigation:** Add a max body size (e.g., 1–5 MB) before parsing.

---

### 2. Token Stored in VS Code Settings (Low–Moderate)

- The token is stored in `bridge.token` (plain text in VS Code settings).
- If Settings Sync is enabled, it may sync across devices.
- Settings files can be backed up or shared by mistake.
- **Mitigation:** Be aware of Settings Sync; avoid sharing settings files containing the token.

---

### 3. Unauthenticated `/health` Endpoint (Low)

- `/health` returns info without auth: version, copilot status, active requests, model info.
- Since it's localhost-only, this is mainly informational for attackers on the same machine.
- **Risk:** Low for typical use.

---

### 4. Timing Attack on Auth (Low)

- `isAuthorized` uses direct string comparison:  
  `req.headers.authorization === cachedAuthHeader`
- Comparison is not constant-time.
- **Risk:** Very low for localhost; an attacker would need high-precision timing on the same machine.

---

### 5. Token and User Data in Memory (Low)

- Token is cached in module scope in `auth.ts`.
- User and assistant messages are passed through memory.
- If the process is memory-dumped, sensitive data could be extracted.
- **Risk:** Low under normal usage; only relevant for targeted attacks.

---

### 6. Dependency Supply Chain (Low)

- Dependencies: `polka` (and its deps).
- No known CVEs for Polka.
- **Risk:** Low, but ongoing; keep dependencies updated.

---

## Overall Risk Assessment

| Dimension | Assessment |
|-----------|------------|
| **Severity** | Low to moderate |
| **Scope** | Local only (loopback) |
| **Confidentiality** | Token in settings; user/assistant content in memory |
| **Integrity** | No obvious modification paths beyond the VS Code LM API |
| **Availability** | Potential DoS from large request bodies |

---

## Practical Recommendations

1. **Set a strong token** – Use a long, random value for `bridge.token` (e.g., from a password manager).
2. **Check Settings Sync** – If you use it, decide whether `bridge.token` should be synced.
3. **Turn off when not needed** – Disable the bridge when you're not using it.
4. **Optional hardening** – Add a maximum request body size in `readJson` to reduce DoS risk.

---

## Summary

The extension is designed for local use only: loopback binding, no external network calls, and no dynamic code execution. The main concerns are:

- Possible DoS from unbounded request bodies.
- Token and data in settings and process memory.
- Minor exposure from `/health` and string comparison in auth.

If you run it on your own machine with a strong token and awareness of settings sync, the risk is acceptable for typical local use.
