// DJIWA LABS - FASE 4: PROBE VAULT & DOMPET ORCA DEVNET (READ-ONLY)
// Cek saldo vault A/B pool dan saldo dompet kita.

import { Connection, PublicKey } from '@solana/web3.js';
import { ParsableWhirlpool } from '@orca-so/whirlpools-sdk';
import { getAssociatedTokenAddressSync, unpackAccount } from '@solana/spl-token';
import { TOKEN_PROGRAM_ID } from '@solana/spl-token';

const RPC_URL = process.env.SOLANA_RPC_URL || 'https://api.devnet.solana.com';
const ORCA_DEVNET_POOL_ID = '3KBZiL2g8C7tiJ32hTv5v3KM7aK9htpqTw4cTXz1HvPt';

// Ambil wallet pubkey dari secret private key? Tidak — kita baca alamat publik yang sudah diketahui.
// Alamat dompet devnet kita:
const OUR_WALLET = 'DW95DL5LQa9WrFeMtr8uCjFCLADprPAjCehQ9bSgtk3W';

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

  // Cek saldo SOL dompet kita
  const walletPubkey = new PublicKey(OUR_WALLET);
  const solBalance = await connection.getBalance(walletPubkey);
  console.log(`Wallet SOL balance: ${solBalance / 1e9} SOL`);

  // Cek saldo token di vault A dan B (raw token account)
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
