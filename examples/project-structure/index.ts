/**
 * Example: Custom tools with Copilot Bridge.
 *
 * Demonstrates how to:
 * 1. Define tools (list_directory) in the chat completion request
 * 2. Execute tool calls returned by the model
 * 3. Send tool results back for multi-turn conversation
 * 4. Use Copilot to analyze project structure and build a report
 *
 * Usage:
 *   BRIDGE_PORT=12345 BRIDGE_TOKEN=your-token npx ts-node index.ts [path]
 *   BRIDGE_PORT=12345 BRIDGE_TOKEN=your-token node index.js [path]  (after: npm run build)
 *
 * Example:
 *   BRIDGE_PORT=12345 BRIDGE_TOKEN=secret npx ts-node index.ts .
 *   BRIDGE_PORT=12345 BRIDGE_TOKEN=secret npx ts-node index.ts ./src
 */

import * as fs from 'fs';
import * as path from 'path';

const PORT = process.env.BRIDGE_PORT ?? process.env.PORT ?? '0';
const TOKEN = process.env.BRIDGE_TOKEN ?? '';

if (!PORT || PORT === '0') {
  console.error('Set BRIDGE_PORT (or PORT) to the port from "Copilot Bridge: Status"');
  process.exit(1);
}

if (!TOKEN) {
  console.error('Set BRIDGE_TOKEN to your bridge.token value');
  process.exit(1);
}

const url = `http://127.0.0.1:${PORT}/v1/chat/completions`;

// --- Tool definitions (OpenAI-compatible)
const tools = [
  {
    type: 'function' as const,
    function: {
      name: 'list_directory',
      description: 'List files and folders in a directory. Returns the names of files and subdirectories. Use this to explore the project structure.',
      parameters: {
        type: 'object',
        properties: {
          path: {
            type: 'string',
            description: 'Path to the directory (relative to current working directory or absolute)',
          },
          max_depth: {
            type: 'number',
            description: 'Maximum depth to list (0 = only direct children, 1-2 = shallow, 3-4 = deeper). Use 4 for large projects. Default 4.',
            default: 4,
          },
        },
        required: ['path'],
      },
    },
  },
];

// --- Tool implementation (executed locally by the client)
function executeListDirectory(args: { path?: string; max_depth?: number }): string {
  const targetPath = args.path ?? '.';
  const maxDepth = args.max_depth ?? 4;
  const basePath = path.resolve(process.cwd(), targetPath);

  if (!fs.existsSync(basePath)) {
    return `Error: Directory does not exist: ${targetPath}`;
  }

  const stat = fs.statSync(basePath);
  if (!stat.isDirectory()) {
    return `Error: Not a directory: ${targetPath}`;
  }

  function listDir(dir: string, depth: number): string {
    if (depth > maxDepth) return '';
    const entries = fs.readdirSync(dir, { withFileTypes: true });
    const lines: string[] = [];
    for (const entry of entries.sort((a, b) => a.name.localeCompare(b.name))) {
      const fullPath = path.join(dir, entry.name);
      const relPath = path.relative(basePath, fullPath);
      const prefix = '  '.repeat(depth);
      if (entry.isDirectory()) {
        lines.push(`${prefix}📁 ${entry.name}/`);
        if (depth < maxDepth) {
          lines.push(listDir(fullPath, depth + 1));
        }
      } else {
        lines.push(`${prefix}📄 ${entry.name}`);
      }
    }
    return lines.filter(Boolean).join('\n');
  }

  return listDir(basePath, 0) || '(empty)';
}

// --- Execute a tool by name
function executeTool(name: string, argsJson: string): string {
  try {
    const args = JSON.parse(argsJson || '{}') as Record<string, unknown>;
    if (name === 'list_directory') {
      return executeListDirectory(args as { path?: string; max_depth?: number });
    }
    return `Error: Unknown tool: ${name}`;
  } catch (e) {
    return `Error executing ${name}: ${e instanceof Error ? e.message : String(e)}`;
  }
}

interface ChatMessage {
  role: 'user' | 'assistant' | 'system' | 'tool';
  content?: string | null;
  tool_calls?: Array<{ id: string; type: 'function'; function: { name: string; arguments: string } }>;
  tool_call_id?: string;
}

interface ChatResponse {
  choices?: Array<{
    message?: {
      content?: string | null;
      tool_calls?: Array<{ id: string; function: { name: string; arguments: string } }>;
    };
    finish_reason?: string;
  }>;
}

async function chat(messages: ChatMessage[], stream = false): Promise<ChatResponse> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 120_000);

  const res = await fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${TOKEN}`,
    },
    body: JSON.stringify({
      messages,
      tools,
      tool_choice: 'auto',
      stream,
    }),
    signal: controller.signal,
  });

  clearTimeout(timeout);

  if (!res.ok) {
    const text = await res.text();
    throw new Error(`HTTP ${res.status}: ${text}`);
  }

  return res.json();
}

async function main(): Promise<void> {
  const targetPath = process.argv[2] ?? '.';
  const userPrompt = `Analyze the project structure of "${targetPath}". Use the list_directory tool with max_depth: 4 to explore the directory comprehensively. Then write a report that explains:
1. What kind of project this is (based on files and folders)
2. The main structure and purpose of key directories
3. Any notable patterns or technologies (e.g. package.json, tsconfig, etc.)`;

  console.log('Sending request to Copilot Bridge...\n');
  console.log('User:', userPrompt);
  console.log('---\n');

  const messages: ChatMessage[] = [{ role: 'user', content: userPrompt }];
  let maxTurns = 10;
  let report = '';

  while (maxTurns-- > 0) {
    const data = await chat(messages);
    const choice = data.choices?.[0];
    const message = choice?.message;
    const finishReason = choice?.finish_reason;

    if (!message) {
      console.error('No message in response');
      break;
    }

    // Append assistant message (OpenAI format requires type: 'function' in tool_calls)
    messages.push({
      role: 'assistant',
      content: message.content ?? null,
      tool_calls: message.tool_calls?.map((tc) => ({
        id: tc.id,
        type: 'function' as const,
        function: tc.function,
      })),
    });

    if (finishReason === 'stop' || finishReason === 'length') {
      report = message.content ?? '(no content)';
      break;
    }

    if (finishReason === 'tool_calls' && message.tool_calls && message.tool_calls.length > 0) {
      for (const tc of message.tool_calls) {
        const result = executeTool(tc.function.name, tc.function.arguments);
        console.log(`Tool ${tc.function.name}(${tc.function.arguments}) =>`);
        console.log(result.slice(0, 500) + (result.length > 500 ? '...' : ''));
        console.log('');

        messages.push({
          role: 'tool',
          tool_call_id: tc.id,
          content: result,
        });
      }
      continue;
    }

    report = message.content ?? '(no content)';
    break;
  }

  if (maxTurns <= 0) {
    console.error('Max turns reached');
  }

  console.log('---\nReport:\n');
  console.log(report);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
