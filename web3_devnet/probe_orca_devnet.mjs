// DJIWA LABS - FASE 4: PARSE DETAIL POOL ORCA DEVNET (READ-ONLY)
// Tujuan: baca tokenMintA, tokenMintB, tickSpacing, liquidity, vault.
// Tidak build tx, tidak swap, tidak kirim apa pun.

import { Connection, PublicKey } from '@solana/web3.js';
import { ParsableWhirlpool } from '@orca-so/whirlpools-sdk';

const RPC_URL = process.env.SOLANA_RPC_URL || 'https://api.devnet.solana.com';
const ORCA_DEVNET_POOL_ID = '3KBZiL2g8C7tiJ32hTv5v3KM7aK9htpqTw4cTXz1HvPt';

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
  console.log('=== DJIWA ORCA DEVNET POOL PARSE (READ-ONLY) ===');
  console.log('RPC:', RPC_URL);
  console.log('POOL_ID:', ORCA_DEVNET_POOL_ID);

  const connection = new Connection(RPC_URL, 'confirmed');
  const poolPubkey = new PublicKey(ORCA_DEVNET_POOL_ID);

  const accountInfo = await connection.getAccountInfo(poolPubkey);
  if (!accountInfo) {
    console.log('INFO: Pool tidak ditemukan.');
    return;
  }

  console.log('owner:', accountInfo.owner.toBase58());
  console.log('dataLength:', accountInfo.data.length);

  // Parse Whirlpool account
  try {
    const parsed = ParsableWhirlpool.parse(poolPubkey, accountInfo);
    if (!parsed) {
      console.log('WARNING: ParsableWhirlpool.parse mengembalikan null.');
    } else {
      console.log('--- PARSED WHIRLPOOL ---');
      console.log(safeStringify(parsed));
    }
  } catch (err) {
    console.log('WARNING parse gagal:', err?.message || err);
  }

  console.log('=== PARSE SELESAI (READ-ONLY) ===');
}

main().catch((err) => {
  console.error('ERROR PROBE:', err);
  process.exit(1);
});
