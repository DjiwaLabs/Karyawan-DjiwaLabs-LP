// DJIWA LABS - FASE 5A-1: LP DEVNET EXECUTOR (DRY-RUN DEFAULT)
// Jembatan dari logika LP ke eksekusi nyata di Orca Devnet.
// Tidak mengubah paper (arsip). Fokus: Devnet Live.

import { Connection, PublicKey, Keypair } from '@solana/web3.js';
import {
  WhirlpoolContext,
  buildWhirlpoolClient,
  swapQuoteByInputToken,
  ORCA_WHIRLPOOL_PROGRAM_ID,
} from '@orca-so/whirlpools-sdk';
import { Wallet } from '@coral-xyz/anchor';
import anchorPkg from '@coral-xyz/anchor';
const { BN } = anchorPkg;
import { Percentage } from '@orca-so/common-sdk';
import bs58 from 'bs58';

const RPC_URL = process.env.SOLANA_RPC_URL || 'https://api.devnet.solana.com';
const SWAP_MODE = process.env.SWAP_MODE || 'dry-run';
const POOL_ID = process.env.DEVNET_POOL_ID || '3KBZiL2g8C7tiJ32hTv5v3KM7aK9htpqTw4cTXz1HvPt';

const AMOUNT_SOL = Number(process.env.LP_DEVNET_AMOUNT_SOL || '0.001');
const SLIPPAGE_BPS = Number(process.env.LP_DEVNET_SLIPPAGE_BPS || '100');

// Kandidat sinyal LP sederhana (bisa dikembangkan dari scanner paper nanti)
const LP_CANDIDATE = {
  symbol: 'DEVNET_TOKENB',
  action: 'OPEN_LP_SIM',
  direction: 'SOL_TO_TOKENB',
};

function loadKeypairFromEnv() {
  const raw = (process.env.SOLANA_PRIVATE_KEY || '').trim();
  if (!raw) throw new Error('SOLANA_PRIVATE_KEY kosong.');

  try {
    const arr = JSON.parse(raw);
    if (Array.isArray(arr) && arr.length === 64) {
      return Keypair.fromSecretKey(Uint8Array.from(arr));
    }
  } catch {}

  try {
    const decoded = bs58.decode(raw);
    if (decoded.length === 64) {
      return Keypair.fromSecretKey(decoded);
    }
  } catch {}

  try {
    const buf = Buffer.from(raw, 'base64');
    if (buf.length === 64) {
      return Keypair.fromSecretKey(new Uint8Array(buf));
    }
  } catch {}

  throw new Error('Format SOLANA_PRIVATE_KEY tidak dikenali.');
}

function safeJson(obj) {
  try {
    return JSON.stringify(obj, (key, value) => {
      if (typeof value === 'bigint') return value.toString();
      if (value && typeof value === 'object' && value._bn) return value.toString();
      if (value && typeof value === 'object' && typeof value.toBase58 === 'function') return value.toBase58();
      return value;
    }, 2);
  } catch (e) {
    return `[unserializable: ${e?.message || e}]`;
  }
}

async function main() {
  console.log('=== DJIWA LP DEVNET EXECUTOR (JEMBATAN) ===');
  console.log('Mode:', SWAP_MODE);
  console.log('Pool:', POOL_ID);
  console.log('Candidate:', safeJson(LP_CANDIDATE));
  console.log('Amount SOL:', AMOUNT_SOL);
  console.log('Slippage bps:', SLIPPAGE_BPS);

  // Guardrail dasar: devnet only
  if (!RPC_URL.toLowerCase().includes('devnet')) {
    throw new Error('GUARDRAIL: RPC bukan devnet. ABORT.');
  }

  const connection = new Connection(RPC_URL, 'confirmed');
  const keypair = loadKeypairFromEnv();
  const wallet = new Wallet(keypair);
  console.log('Wallet public key:', keypair.publicKey.toBase58());

  const ctx = WhirlpoolContext.from(connection, wallet, ORCA_WHIRLPOOL_PROGRAM_ID);
  const client = buildWhirlpoolClient(ctx);

  const poolPubkey = new PublicKey(POOL_ID);
  const pool = await client.getPool(poolPubkey);
  console.log('Pool loaded.');

  const poolData = pool.getData();
  const mintA = poolData.tokenMintA;
  const mintB = poolData.tokenMintB;
  console.log('Pool mintA:', mintA.toBase58());
  console.log('Pool mintB:', mintB.toBase58());

  // Sesuai arah kandidat
  const inputMint = LP_CANDIDATE.direction === 'TOKENB_TO_SOL' ? mintB : mintA;
  const amountIn = new BN(Math.floor(AMOUNT_SOL * 1e9));

  const slippage = Percentage.fromFraction(SLIPPAGE_BPS, 10000);

  const quote = await swapQuoteByInputToken(
    pool,
    inputMint,
    amountIn,
    slippage,
    ORCA_WHIRLPOOL_PROGRAM_ID,
    ctx.fetcher
  );

  console.log('Quote raw:', safeJson(quote));

  const txBuilder = await pool.swap(quote);

  if (SWAP_MODE === 'dry-run') {
    console.log('DRY-RUN: tx dibangun tapi TIDAK dikirim.');
    return;
  }

  console.log('Mengeksekusi swap via txBuilder.buildAndExecute()...');
  const signature = await txBuilder.buildAndExecute();
  console.log('LP DEVNET EXECUTE SELESAI.');
  console.log('Signature:', signature);
}

main().catch((err) => {
  console.error('ERROR LP DEVNET EXECUTOR:', err);
  process.exit(1);
});
