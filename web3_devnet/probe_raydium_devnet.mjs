// DJIWA LABS - FASE 4: INSPECT SATU POOL VIA RPC (READ-ONLY)
// Tujuan: lihat isi akun pool (mintA/mintB asli) langsung dari RPC.

import { Connection, PublicKey } from '@solana/web3.js';
import { Raydium } from '@raydium-io/raydium-sdk-v2';

const RPC_URL = process.env.SOLANA_RPC_URL || 'https://api.devnet.solana.com';

// Pool ID dari log sebelumnya (CPMM sample index 0)
const POOL_ID = '14ZLUQR2K7vBcc9FJsuHyBv1eTxXpfRMBrR6pwHApqm4';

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
  console.log('=== DJIWA RAYDIUM DEVNET SINGLE POOL INSPECT (READ-ONLY) ===');
  console.log('RPC:', RPC_URL);
  console.log('POOL_ID:', POOL_ID);

  const connection = new Connection(RPC_URL, 'confirmed');

  const raydium = await Raydium.load({
    connection,
    cluster: 'devnet',
    disableFeatureCheck: true,
    disableLoadToken: true,
    blockhashCommitment: 'finalized',
  });

  console.log('Raydium SDK loaded. cluster=devnet');

  // 1) Coba ambil detail pool via SDK (getRpcPoolInfos)
  try {
    const poolPubkey = new PublicKey(POOL_ID);
    const poolInfos = await raydium.cpmm.getRpcPoolInfos([poolPubkey]);
    console.log('--- cpmm.getRpcPoolInfos ---');
    console.log(safeStringify(poolInfos));
  } catch (err) {
    console.log('WARNING cpmm.getRpcPoolInfos gagal:', err?.message || err);
  }

  // 2) Fetch raw account data dari RPC
  try {
    const poolPubkey = new PublicKey(POOL_ID);
    const accountInfo = await connection.getAccountInfo(poolPubkey);
    if (!accountInfo) {
      console.log('INFO: Account pool tidak ditemukan di RPC.');
    } else {
      console.log('--- RAW ACCOUNT INFO ---');
      console.log('owner:', accountInfo.owner.toBase58());
      console.log('dataLength:', accountInfo.data.length);
      console.log('lamports:', accountInfo.lamports);
      console.log('dataHex (first 256 bytes):', accountInfo.data.subarray(0, 256).toString('hex'));
    }
  } catch (err) {
    console.log('WARNING getAccountInfo gagal:', err?.message || err);
  }

  console.log('=== SINGLE POOL INSPECT SELESAI (READ-ONLY) ===');
}

main().catch((err) => {
  console.error('ERROR INSPECT:', err);
  process.exit(1);
});
