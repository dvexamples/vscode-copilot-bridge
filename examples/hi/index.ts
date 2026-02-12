/**
 * Simple test script: sends "hi" to Copilot Bridge and prints the response.
 *
 * Usage:
 *   BRIDGE_PORT=12345 BRIDGE_TOKEN=your-token npx ts-node index.ts
 *   BRIDGE_PORT=12345 BRIDGE_TOKEN=your-token node index.js  (after: npm run build)
 */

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

async function askHi(): Promise<void> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 60_000);

  const res = await fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${TOKEN}`,
    },
    body: JSON.stringify({
      messages: [{ role: 'user', content: 'hi' }],
      stream: false,
    }),
    signal: controller.signal,
  });

  clearTimeout(timeout);

  if (!res.ok) {
    console.error(`Error ${res.status}: ${res.statusText}`);
    console.error(await res.text());
    process.exit(1);
  }

  const data = (await res.json()) as {
    choices?: Array<{ message?: { content?: string } }>;
  };
  const content = data.choices?.[0]?.message?.content ?? '(no response)';
  console.log('Response:', content);
}

askHi().catch((err) => {
  console.error(err);
  process.exit(1);
});
