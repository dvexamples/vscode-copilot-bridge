/**
 * Lists all available models from Copilot Bridge.
 *
 * Usage:
 *   BRIDGE_PORT=7567 BRIDGE_TOKEN=your-token npm run list-models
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

const url = `http://127.0.0.1:${PORT}/v1/models`;

async function listModels(): Promise<void> {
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
    data?: Array<{ id: string; owned_by?: string }>;
  };

  const models = data.data ?? [];
  if (models.length === 0) {
    console.log('No models available.');
    return;
  }

  console.log(`Available models (${models.length}):\n`);
  for (const m of models) {
    console.log(`  - ${m.id} (owned_by: ${m.owned_by ?? 'unknown'})`);
  }
}

listModels().catch((err) => {
  console.error(err);
  process.exit(1);
});
