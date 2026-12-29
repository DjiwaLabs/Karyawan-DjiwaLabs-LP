// DJIWA LABS - FASE 4: PROBE VAULT & DOMPET ORCA DEVNET (READ-ONLY)
// Wallet dibaca dari secret SOLANA_PRIVATE_KEY, bukan hardcode.

import { Connection, PublicKey, Keypair } from '@solana/web3.js';
import { ParsableWhirlpool } from '@orca-so/whirlpools-sdk';
import { getAssociatedTokenAddressSync, unpackAccount } from '@solana/spl-token';
import bs58 from 'bs58';

const RPC_URL = process.env.SOLANA_RPC_URL || 'https://api.devnet.solana.com';
const ORCA_DEVNET_POOL_ID = '3KBZiL2g8C7tiJ32hTv5v3KM7aK9htpqTw4cTXz1HvPt';

function loadKeypairFromEnv() {
  const raw = (process.env.SOLANA_PRIVATE_KEY || '').trim();
  if (!raw) throw new Error('SOLANA_PRIVATE_KEY kosong.');

  // 1) JSON array
  try {
    const arr = JSON.parse(raw);
    if (Array.isArray(arr) && arr.length === 64) {
      return Keypair.fromSecretKey(Uint8Array.from(arr));
    }
  } catch {}

  // 2) Base58
  try {
    const decoded = bs58.decode(raw);
    if (decoded.length === 64) {
      return Keypair.fromSecretKey(decoded);
    }
  } catch {}

  // 3) Base64
  try {
    const buf = Buffer.from(raw, 'base64');
    if (buf.length === 64) {
      return Keypair.fromSecretKey(new Uint8Array(buf));
    }
  } catch {}

  throw new Error('Format SOLANA_PRIVATE_KEY tidak dikenali.');
}

async function main() {
  console.log('=== DJIWA ORCA DEVNET VAULT PROBE (READ-ONLY) ===');
  const connection = new Connection(RPC_URL, 'confirmed');
  const poolPubkey = new PublicKey(ORCA_DEVNET_POOL_ID);

  const accountInfo = await connection.getAccountInfo(poolPubkey);
  if (!accountInfo) {
    console.log('Pool tidak ditemukan.');
    return;
  }

  const parsed = ParsableWhirlpool.parse(poolPubkey, accountInfo);
  const tokenMintA = parsed.tokenMintA.toBase58();
  const tokenMintB = parsed.tokenMintB.toBase58();
  const vaultA = parsed.tokenVaultA.toBase58();
  const vaultB = parsed.tokenVaultB.toBase58();

  console.log('tokenMintA:', tokenMintA);
  console.log('tokenMintB:', tokenMintB);
  console.log('vaultA:', vaultA);
  console.log('vaultB:', vaultB);

  // Load wallet dari secret
  const keypair = loadKeypairFromEnv();
  const walletPubkey = keypair.publicKey;
  console.log('Wallet public key (from secret):', walletPubkey.toBase58());

  const solBalance = await connection.getBalance(walletPubkey);
  console.log(`Wallet SOL balance: ${solBalance / 1e9} SOL`);

  // Cek saldo token di vault A dan B
  for (const [label, vaultAddr] of [['vaultA', vaultA], ['vaultB', vaultB]]) {
    try {
      const vPubkey = new PublicKey(vaultAddr);
      const vInfo = await connection.getAccountInfo(vPubkey);
      if (!vInfo) {
        console.log(`${label} tidak ditemukan di RPC.`);
        continue;
      }
      const unpacked = unpackAccount(vPubkey, vInfo);
      console.log(`${label} raw amount: ${unpacked.amount.toString()}`);
    } catch (err) {
      console.log(`${label} ERROR: ${err?.message || err}`);
    }
  }

  // Cek saldo token B di dompet kita
  try {
    const mintB = new PublicKey(tokenMintB);
    const ataB = getAssociatedTokenAddressSync(mintB, walletPubkey);
    console.log('Wallet ATA for tokenB:', ataB.toBase58());
    const ataBInfo = await connection.getAccountInfo(ataB);
    if (!ataBInfo) {
      console.log('Wallet belum punya token account untuk tokenB.');
    } else {
      const unpacked = unpackAccount(ataB, ataBInfo);
      console.log(`Wallet tokenB balance raw: ${unpacked.amount.toString()}`);
    }
  } catch (err) {
    console.log('ERROR cek ATA tokenB:', err?.message || err);
  }

  console.log('=== VAULT PROBE SELESAI (READ-ONLY) ===');
}

main().catch((err) => {
  console.error('ERROR PROBE:', err);
  process.exit(1);
});
