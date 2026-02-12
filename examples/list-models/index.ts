/**
 * Lists all available models from Copilot Bridge.
 *
 * Usage:
 *   BRIDGE_PORT=7567 BRIDGE_TOKEN=xxx npm run list-models
 */

const PORT = process.env.BRIDGE_PORT ?? process.env.PORT ?? '0';
const TOKEN = process.env.BRIDGE_TOKEN ?? '';

async function listModels(): Promise<void> {
  if (!PORT || PORT === '0') {
    console.error('Set BRIDGE_PORT (or PORT) to the port from "Copilot Bridge: Status"');
    process.exit(1);
  }
  if (!TOKEN) {
    console.error('Set BRIDGE_TOKEN to your bridge.token value');
    process.exit(1);
  }

  const url = `http://127.0.0.1:${PORT}/v1/models`;
  const res = await fetch(url, {
    headers: { Authorization: `Bearer ${TOKEN}` },
  });

  if (!res.ok) {
    console.error(`Error ${res.status}: ${res.statusText}`);
    console.error(await res.text());
    process.exit(1);
  }

  const data = (await res.json()) as {
    object?: string;
    data?: Array<{ id: string; object?: string; owned_by?: string }>;
  };

  if (!data.data || data.data.length === 0) {
    console.log('No models available.');
    return;
  }

  console.log(`Available models (${data.data.length}):\n`);
  for (const model of data.data) {
    console.log(`  - ${model.id}`);
  }
}

listModels().catch((err) => {
  console.error(err);
  process.exit(1);
});
