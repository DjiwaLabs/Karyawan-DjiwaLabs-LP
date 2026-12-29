// DJIWA LABS - FASE 4: INSPECT DETAIL POOL RAYDIUM DEVNET (READ-ONLY)
// Tujuan: lihat struktur lengkap 1 AMM pool + 2 CPMM pool.

import { Connection } from '@solana/web3.js';
import { Raydium } from '@raydium-io/raydium-sdk-v2';

const RPC_URL = process.env.SOLANA_RPC_URL || 'https://api.devnet.solana.com';

function safeStringify(obj) {
  try {
    return JSON.stringify(obj, (key, value) => {
      if (typeof value === 'bigint') return value.toString();
      if (value && typeof value === 'object' && value._bn) return value.toString();
      return value;
    }, 2);
  } catch (e) {
    return `[unserializable: ${e?.message || e}]`;
  }
}

async function main() {
  console.log('=== DJIWA RAYDIUM DEVNET POOL INSPECT (READ-ONLY) ===');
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

  let info = null;
  try {
    info = await raydium.tradeV2.fetchRoutePoolBasicInfo();
  } catch (err) {
    console.log('WARNING: fetchRoutePoolBasicInfo gagal:', err?.message || err);
    process.exit(1);
  }

  const ammPools = info?.ammPools || [];
  const cpmmPools = info?.cpmmPools || [];
  const clmmPools = info?.clmmPools || [];

  console.log(`ammPools: ${ammPools.length}, cpmmPools: ${cpmmPools.length}, clmmPools: ${clmmPools.length}`);

  console.log('--- AMM POOL SAMPLE (index 0) ---');
  if (ammPools.length > 0) {
    console.log(safeStringify(ammPools[0]));
  } else {
    console.log('(kosong)');
  }

  console.log('--- CPMM POOL SAMPLE (index 0) ---');
  if (cpmmPools.length > 0) {
    console.log(safeStringify(cpmmPools[0]));
  } else {
    console.log('(kosong)');
  }

  console.log('--- CPMM POOL SAMPLE (index 1) ---');
  if (cpmmPools.length > 1) {
    console.log(safeStringify(cpmmPools[1]));
  } else {
    console.log('(kosong)');
  }

  console.log('=== INSPECT SELESAI (READ-ONLY) ===');
}

main().catch((err) => {
  console.error('ERROR INSPECT:', err);
  process.exit(1);
});
