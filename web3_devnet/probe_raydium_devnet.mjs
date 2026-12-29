// DJIWA LABS - FASE 4: PROBE RAW POOL RAYDIUM DEVNET (READ-ONLY)
// Tujuan: dump struktur mentah hasil fetchRoutePoolBasicInfo untuk melihat field asli.

import { Connection } from '@solana/web3.js';
import { Raydium } from '@raydium-io/raydium-sdk-v2';

const RPC_URL = process.env.SOLANA_RPC_URL || 'https://api.devnet.solana.com';

function safeStringify(obj) {
  try {
    return JSON.stringify(obj, (key, value) => {
      if (typeof value === 'bigint') return value.toString();
      if (value && typeof value === 'object' && value._bn) return value.toString();
      return value;
    });
  } catch (e) {
    return `[unserializable: ${e?.message || e}]`;
  }
}

async function main() {
  console.log('=== DJIWA RAYDIUM DEVNET RAW PROBE (READ-ONLY) ===');
  console.log('RPC:', RPC_URL);

  const connection = new Connection(RPC_URL, 'confirmed');

  const raydium = await Raydium.load({
    connection,
    cluster: 'devnet',
    disableFeatureCheck: true,
    disableLoadToken: true,
    blockhashCommitment: 'finalized',
  });

  console.log('Raydium SDK loaded. cluster=devnet');

  let poolInfoRaw = null;
  try {
    poolInfoRaw = await raydium.tradeV2.fetchRoutePoolBasicInfo();
    console.log('fetchRoutePoolBasicInfo returned type:', typeof poolInfoRaw);
    console.log('Is Array:', Array.isArray(poolInfoRaw));
    console.log('Keys:', poolInfoRaw && typeof poolInfoRaw === 'object' ? Object.keys(poolInfoRaw) : null);
  } catch (err) {
    console.log('WARNING: fetchRoutePoolBasicInfo gagal:', err?.message || err);
  }

  if (poolInfoRaw) {
    const entries = Array.isArray(poolInfoRaw)
      ? poolInfoRaw.map((v, i) => [String(i), v])
      : Object.entries(poolInfoRaw);

    console.log(`Total entries: ${entries.length}`);

    entries.slice(0, 10).forEach(([k, v], idx) => {
      console.log(`--- ENTRY ${idx + 1} key=${k} ---`);
      console.log('type:', typeof v);
      console.log('constructor:', v?.constructor?.name);
      console.log('ownKeys:', v && typeof v === 'object' ? Object.keys(v) : null);
      console.log('raw:', safeStringify(v));
    });
  }

  console.log('=== RAW PROBE SELESAI (READ-ONLY) ===');
}

main().catch((err) => {
  console.error('ERROR PROBE:', err);
  process.exit(1);
});
