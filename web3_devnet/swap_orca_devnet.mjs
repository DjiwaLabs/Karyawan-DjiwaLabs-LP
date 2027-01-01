// DJIWA LABS - FASE 4: SWAP ORCA DEVNET (DRY-RUN DEFAULT)
// Legacy SDK: WhirlpoolContext + swapQuoteByInputToken.

import { Connection, PublicKey, Keypair, sendAndConfirmTransaction } from '@solana/web3.js';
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
const POOL_ID = '3KBZiL2g8C7tiJ32hTv5v3KM7aK9htpqTw4cTXz1HvPt';
const AMOUNT_SOL = Number(process.env.MAX_SWAP_AMOUNT_SOL || '0.001');
const SLIPPAGE_BPS = Number(process.env.SLIPPAGE_BPS || '100');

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
  console.log('=== DJIWA ORCA DEVNET SWAP ===');
  console.log('Mode:', SWAP_MODE);
  console.log('RPC:', RPC_URL);
  console.log('Pool:', POOL_ID);
  console.log('Amount SOL:', AMOUNT_SOL);
  console.log('Slippage bps:', SLIPPAGE_BPS);

  const connection = new Connection(RPC_URL, 'confirmed');
  const keypair = loadKeypairFromEnv();
  const wallet = new Wallet(keypair);
  console.log('Wallet public key:', keypair.publicKey.toBase58());

  const ctx = WhirlpoolContext.from(connection, wallet, ORCA_WHIRLPOOL_PROGRAM_ID);
  const client = buildWhirlpoolClient(ctx);

  const poolPubkey = new PublicKey(POOL_ID);
  const pool = await client.getPool(poolPubkey);

  console.log('Pool loaded.');

  const SOL_MINT = new PublicKey('So11111111111111111111111111111111111111112');
  const amountIn = new BN(Math.floor(AMOUNT_SOL * 1e9));
  const slippage = Percentage.fromFraction(SLIPPAGE_BPS, 10000);

  const quote = await swapQuoteByInputToken(
    pool,
    SOL_MINT,
    amountIn,
    slippage,
    ORCA_WHIRLPOOL_PROGRAM_ID,
    ctx.fetcher
  );

  console.log('Quote raw:', safeJson(quote));

  const txBuilder = await pool.swap(quote);
  const built = txBuilder.build();

  // build() bisa array atau objek tunggal
  const txs = Array.isArray(built) ? built : [built];
  console.log('Swap tx built. jumlah tx:', txs.length);

  // Preview instruction count tanpa asumsi .instructions ada
  txs.forEach((t, idx) => {
    const keys = t && typeof t === 'object' ? Object.keys(t) : [];
    console.log(`TX[${idx}] keys:`, keys.join(', '));
    if (t?.instructions) {
      console.log(`TX[${idx}] instruction count:`, t.instructions.length);
    } else if (t?.transaction?.instructions) {
      console.log(`TX[${idx}] transaction.instructions count:`, t.transaction.instructions.length);
    }
  });

  if (SWAP_MODE === 'dry-run') {
    console.log('DRY-RUN: tx dibangun tapi TIDAK dikirim.');
    return;
  }

  for (let i = 0; i < txs.length; i++) {
    const t = txs[i];
    const tx = t.transaction || t;
    const signers = t.signers ? [keypair, ...t.signers] : [keypair];
    const sig = await sendAndConfirmTransaction(connection, tx, signers, { commitment: 'confirmed' });
    console.log(`TX ${i + 1} sent:`, sig);
  }

  console.log('SWAP EXECUTE SELESAI.');
}

main().catch((err) => {
  console.error('ERROR SWAP:', err);
  process.exit(1);
});
