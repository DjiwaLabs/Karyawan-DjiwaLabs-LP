// DJIWA LABS - FASE 4: PROBE ORCA WHIRLPOOLS DEVNET (READ-ONLY)
// Tujuan: cek apakah pool SOL/devUSDC Orca benar-benar ada di RPC devnet.
// Tidak build tx, tidak swap, tidak kirim apa pun.

import { Connection, PublicKey } from '@solana/web3.js';

const RPC_URL = process.env.SOLANA_RPC_URL || 'https://api.devnet.solana.com';

// Pool SOL/devUSDC Whirlpool di Devnet (dari dokumentasi Orca)
const ORCA_DEVNET_POOL_ID = '3KBZiL2g8C7tiJ32hTv5v3KM7aK9htpqTw4cTXz1HvPt';

// Kandidat mint devUSDC
const USDC_CANDIDATES = [
  '4zMMC9srt5Ri5X14GAgXhaHii3GnPAEERYPJgZJDncDU', // Circle faucet (yang kita pegang)
  '9T7uw5dqaEmEC4McqyefzYsEg5hoC4e2oV8it1Uc4f1U', // kandidat lain
];

const SOL_MINT = 'So11111111111111111111111111111111111111112';

async function main() {
  console.log('=== DJIWA ORCA DEVNET PROBE (READ-ONLY) ===');
  console.log('RPC:', RPC_URL);
  console.log('ORCA_DEVNET_POOL_ID:', ORCA_DEVNET_POOL_ID);

  const connection = new Connection(RPC_URL, 'confirmed');

  try {
    const poolPubkey = new PublicKey(ORCA_DEVNET_POOL_ID);
    const accountInfo = await connection.getAccountInfo(poolPubkey);

    if (!accountInfo) {
      console.log('INFO: Pool Orca devnet tidak ditemukan di RPC.');
    } else {
      console.log('POOL DITEMUKAN!');
      console.log('owner:', accountInfo.owner.toBase58());
      console.log('dataLength:', accountInfo.data.length);
      console.log('lamports:', accountInfo.lamports);
      console.log('dataHex (first 256 bytes):', accountInfo.data.subarray(0, 256).toString('hex'));
    }
  } catch (err) {
    console.log('WARNING getAccountInfo gagal:', err?.message || err);
  }

  console.log('--- Cek kandidat mint USDC (read-only) ---');
  for (const mintStr of USDC_CANDIDATES) {
    try {
      const mintPubkey = new PublicKey(mintStr);
      const info = await connection.getAccountInfo(mintPubkey);
      console.log(`MINT ${mintStr} => exists: ${!!info}, owner: ${info?.owner?.toBase58() || 'n/a'}`);
    } catch (err) {
      console.log(`MINT ${mintStr} => ERROR: ${err?.message || err}`);
    }
  }

  console.log('--- Cek SOL mint ---');
  try {
    const solPubkey = new PublicKey(SOL_MINT);
    const solInfo = await connection.getAccountInfo(solPubkey);
    console.log(`SOL_MINT exists: ${!!solInfo}, owner: ${solInfo?.owner?.toBase58() || 'n/a'}`);
  } catch (err) {
    console.log(`SOL_MINT ERROR: ${err?.message || err}`);
  }

  console.log('=== ORCA PROBE SELESAI (READ-ONLY) ===');
}

main().catch((err) => {
  console.error('ERROR PROBE:', err);
  process.exit(1);
});
