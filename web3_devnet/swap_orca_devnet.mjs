// DJIWA LABS - FASE 4: SWAP ORCA DEVNET (DRY-RUN DEFAULT)
// Pool: 3KBZiL2g8C7tiJ32hTv5v3KM7aK9htpqTw4cTXz1HvPt (SOL / tokenB)
// Wallet dibaca dari secret SOLANA_PRIVATE_KEY.

import { Connection, PublicKey, Keypair, Transaction, sendAndConfirmTransaction } from '@solana/web3.js';
import { WhirlpoolContext, buildWhirlpoolClient, swapQuoteByInputToken, PDAUtil, TickUtil } from '@orca-so/whirlpools-sdk';
import { getAssociatedTokenAddressSync, createAssociatedTokenAccountIdempotentInstruction, TOKEN_PROGRAM_ID } from '@solana/spl-token';
import anchorPkg from '@coral-xyz/anchor';
const { BN } = anchorPkg;
import Decimal from 'decimal.js';
import bs58 from 'bs58';

const RPC_URL = process.env.SOLANA_RPC_URL || 'https://api.devnet.solana.com';
const SWAP_MODE = process.env.SWAP_MODE || 'dry-run'; // dry-run | execute
const POOL_ID = '3KBZiL2g8C7tiJ32hTv5v3KM7aK9htpqTw4cTXz1HvPt';

// Amount SOL yang mau di-swap (dalam SOL, bukan lamports)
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

async function main() {
  console.log('=== DJIWA ORCA DEVNET SWAP ===');
  console.log('Mode:', SWAP_MODE);
  console.log('RPC:', RPC_URL);
  console.log('Pool:', POOL_ID);
  console.log('Amount SOL:', AMOUNT_SOL);
  console.log('Slippage bps:', SLIPPAGE_BPS);

  const connection = new Connection(RPC_URL, 'confirmed');
  const keypair = loadKeypairFromEnv();
  const wallet = keypair.publicKey;
  console.log('Wallet public key:', wallet.toBase58());

  const ctx = WhirlpoolContext.from(connection, {
    publicKey: wallet,
    signTransaction: async (tx) => { tx.sign(keypair); return tx; },
    signAllTransactions: async (txs) => txs.map((tx) => { tx.sign(keypair); return tx; }),
  }, new PublicKey('whirLbMiicVdio4qvUfM5KAg6Ct8VwpYzGff3uctyCc'));

  const client = buildWhirlpoolClient(ctx);
  const poolPubkey = new PublicKey(POOL_ID);
  const pool = await client.getPool(poolPubkey);

  console.log('Pool tokenMintA:', pool.getTokenMintA().toBase58());
  console.log('Pool tokenMintB:', pool.getTokenMintB().toBase58());
  console.log('Pool tickSpacing:', pool.getTickSpacing());

  // SOL sebagai token input (wrapped SOL mint)
  const SOL_MINT = new PublicKey('So11111111111111111111111111111111111111112');
  const amountIn = new BN(Math.floor(AMOUNT_SOL * 1e9));

  const slippage = new Decimal(SLIPPAGE_BPS / 10000);

  const quote = await swapQuoteByInputToken(
    pool,
    SOL_MINT,
    amountIn,
    slippage,
    ctx.program.programId,
    ctx.fetcher,
    ctx.getTokenAccount
  );

  console.log('Quote:', JSON.stringify({
    tokenIn: quote.tokenIn.toBase58(),
    tokenOut: quote.tokenOut.toBase58(),
    amountIn: quote.tokenAmountIn.amount.toString(),
    amountOut: quote.tokenAmountOut.amount.toString(),
    otherAmountThreshold: quote.otherAmountThreshold.toString(),
    sqrtPriceLimit: quote.sqrtPriceLimit.toString(),
    priceImpactPct: quote.priceImpactPercentage?.toString?.() || null,
  }, null, 2));

  // Build swap instructions
  const txBuilder = await pool.swap(quote);
  const txs = txBuilder.build();

  console.log('Swap tx built. jumlah tx:', txs.length);

  if (SWAP_MODE === 'dry-run') {
    console.log('DRY-RUN: tx dibangun tapi TIDAK dikirim.');
    // Preview instruction count
    console.log('Preview instruction count:', txs[0].instructions.length);
    return;
  }

  // Execute
  for (let i = 0; i < txs.length; i++) {
    const tx = txs[i];
    const sig = await sendAndConfirmTransaction(connection, tx, [keypair], { commitment: 'confirmed' });
    console.log(`TX ${i + 1} sent:`, sig);
  }

  console.log('SWAP EXECUTE SELESAI.');
}

main().catch((err) => {
  console.error('ERROR SWAP:', err);
  process.exit(1);
});
