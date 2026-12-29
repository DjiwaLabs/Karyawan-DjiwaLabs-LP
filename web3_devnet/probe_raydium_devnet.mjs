// DJIWA LABS - FASE 4: PROBE RAYDIUM DEVNET (READ-ONLY)
// Tujuan: cek ketersediaan pool SOL/USDC di Raydium Devnet via RPC.
// Tidak build tx, tidak swap, tidak kirim apa pun.

import { Connection, PublicKey } from '@solana/web3.js';
import { Raydium, DEVNET_PROGRAM_ID } from '@raydium-io/raydium-sdk-v2';

const RPC_URL = process.env.SOLANA_RPC_URL || 'https://api.devnet.solana.com';

// Kandidat mint USDC Devnet yang perlu dicek
const USDC_CANDIDATES = [
  '9T7uw5dqaEmEC4McqyefzYsEg5hoC4e2oV8it1Uc4f1U',
  '4zMMC9srt5Ri5X14GAgXhaHii3GnPAEERYPJgZJDncDU',
];

const SOL_MINT = 'So11111111111111111111111111111111111111112';

async function main() {
  console.log('=== DJIWA RAYDIUM DEVNET PROBE (READ-ONLY) ===');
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
  console.log('DEVNET_PROGRAM_ID keys:', Object.keys(DEVNET_PROGRAM_ID));

  // Ambil pool basic info dari RPC (bukan API yang tidak mendukung devnet)
  let pools = [];
  try {
    const poolInfo = await raydium.tradeV2.fetchRoutePoolBasicInfo();
    pools = Object.values(poolInfo || {});
    console.log(`Total pool terdeteksi di devnet: ${pools.length}`);
  } catch (err) {
    console.log('WARNING: fetchRoutePoolBasicInfo gagal:', err?.message || err);
  }

  // Filter pool yang mengandung SOL dan kandidat USDC
  const solMintStr = SOL_MINT;
  const usdcSet = new Set(USDC_CANDIDATES);

  const matched = pools.filter((p) => {
    try {
      const mints = [
        p.mintA?.address || p.mintA,
        p.mintB?.address || p.mintB,
      ].filter(Boolean).map(String);

      const hasSol = mints.includes(solMintStr);
      const hasUsdc = mints.some((m) => usdcSet.has(m));
      return hasSol && hasUsdc;
    } catch {
      return false;
    }
  });

  console.log(`Pool SOL/USDC Devnet yang cocok: ${matched.length}`);

  for (const p of matched.slice(0, 10)) {
    console.log('POOL:', JSON.stringify({
      id: p.id || p.poolId || p.ammId,
      mintA: p.mintA?.address || p.mintA,
      mintB: p.mintB?.address || p.mintB,
      type: p.type || p.poolType,
      programId: p.programId,
    }));
  }

  if (matched.length === 0) {
    console.log('INFO: Tidak ada pool SOL/USDC Devnet yang cocok dengan kandidat mint USDC.');
  }

  console.log('=== PROBE SELESAI (READ-ONLY) ===');
}

main().catch((err) => {
  console.error('ERROR PROBE:', err);
  process.exit(1);
});
