// DJIWA LABS - FASE 4: PROBE DETAIL POOL RAYDIUM DEVNET (READ-ONLY)
// Tujuan: tampilkan detail semua pool devnet yang terdeteksi.
// Tidak build tx, tidak swap, tidak kirim apa pun.

import { Connection } from '@solana/web3.js';
import { Raydium } from '@raydium-io/raydium-sdk-v2';

const RPC_URL = process.env.SOLANA_RPC_URL || 'https://api.devnet.solana.com';

async function main() {
  console.log('=== DJIWA RAYDIUM DEVNET POOL DETAIL PROBE (READ-ONLY) ===');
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

  let pools = [];
  try {
    const poolInfo = await raydium.tradeV2.fetchRoutePoolBasicInfo();
    pools = Object.values(poolInfo || {});
    console.log(`Total pool terdeteksi di devnet: ${pools.length}`);
  } catch (err) {
    console.log('WARNING: fetchRoutePoolBasicInfo gagal:', err?.message || err);
  }

  if (pools.length === 0) {
    console.log('INFO: Tidak ada pool yang terdeteksi via tradeV2.');
  }

  pools.forEach((p, idx) => {
    try {
      const detail = {
        index: idx + 1,
        id: p.id || p.poolId || p.ammId || null,
        type: p.type || p.poolType || null,
        programId: p.programId || null,
        mintA: p.mintA?.address || p.mintA || null,
        mintB: p.mintB?.address || p.mintB || null,
        symbolA: p.mintA?.symbol || p.symbolA || null,
        symbolB: p.mintB?.symbol || p.symbolB || null,
        decimalsA: p.mintA?.decimals ?? null,
        decimalsB: p.mintB?.decimals ?? null,
      };
      console.log('POOL:', JSON.stringify(detail));
    } catch (e) {
      console.log('POOL parse error at index', idx, e?.message || e);
    }
  });

  console.log('=== PROBE DETAIL SELESAI (READ-ONLY) ===');
}

main().catch((err) => {
  console.error('ERROR PROBE:', err);
  process.exit(1);
});
