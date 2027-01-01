# pande_harta.py - Penjaga Harta & Web3 (Pande)
# Versi: migrasi lapisan Devnet (aditif, default paper tetap aman)

import os
import json
import subprocess
import requests
import base64
from solana.rpc.api import Client
from solders.keypair import Keypair
from solders.pubkey import Pubkey
from solders.message import Message
from solders.transaction import VersionedTransaction
from solders.system_program import TransferParams, transfer
from solders.transaction import Transaction
import base58

# --- LAPISAN DEVNET (ADITIF) ---
def devnet_live_enabled():
    return os.getenv("DEVNET_LIVE", "false").lower() == "true"

DEVNET_POOL_ID = os.getenv("DEVNET_POOL_ID", "3KBZiL2g8C7tiJ32hTv5v3KM7aK9htpqTw4cTXz1HvPt")
DEVNET_TOKENB_MINT = os.getenv("DEVNET_TOKENB_MINT", "BRjpCHtyQLNCo8ggqRUr8jtdAj5AjPYQaoqbvcZiHok1k")

def get_client():
    rpc_url = os.environ.get("SOLANA_RPC_URL")
    if not rpc_url:
        raise ValueError("SOLANA_RPC_URL tidak ditemukan di environment!")
    return Client(rpc_url)

def get_wallet():
    private_key_str = os.environ.get("SOLANA_PRIVATE_KEY")
    if not private_key_str:
        raise ValueError("SOLANA_PRIVATE_KEY tidak ditemukan!")
    
    try:
        if private_key_str.startswith('['):
            secret_key = bytes(json.loads(private_key_str))
        else:
            secret_key = base58.b58decode(private_key_str)
            
        return Keypair.from_bytes(secret_key)
    except Exception as e:
        print(f"Gagal membaca Private Key: {e}")
        return None

def cek_saldo():
    try:
        client = get_client()
        wallet = get_wallet()
        if not wallet:
            return 0.0
            
        response = client.get_balance(wallet.pubkey())
        saldo_sol = response.value / 1_000_000_000
        return saldo_sol
    except Exception as e:
        print(f"Error cek saldo: {e}")
        return 0.0

def kirim_sol(tujuan_address_str, jumlah_sol):
    try:
        client = get_client()
        wallet = get_wallet()
        if not wallet:
            return False, "Wallet tidak ditemukan"

        tujuan_pubkey = Pubkey.from_string(tujuan_address_str)
        lamports = int(jumlah_sol * 1_000_000_000)

        transfer_ix = transfer(
            TransferParams(
                from_pubkey=wallet.pubkey(),
                to_pubkey=tujuan_pubkey,
                lamports=lamports
            )
        )

        recent_blockhash = client.get_latest_blockhash().value.blockhash
        msg = Message.new_with_blockhash([transfer_ix], wallet.pubkey(), recent_blockhash)
        txn = Transaction([wallet], msg, recent_blockhash)

        print(f"Mengirim {jumlah_sol} SOL ke {tujuan_address_str}...")
        response = client.send_transaction(txn)
        return True, str(response.value)

    except Exception as e:
        return False, str(e)

def swap_token(jumlah_sol, target_mint_address, slippage_bps=200):
    """
    Fungsi paper/mainnet lama (Jupiter API).
    Di lapisan Devnet, ini TIDAK dipakai — gunakan swap_devnet_via_node().
    """
    client = get_client()
    wallet = get_wallet()
    if not wallet: return False, "Wallet tidak ditemukan"

    quote_url = f"https://quote-api.jup.ag/v6/quote?inputMint=So11111111111111111111111111111111111111112&outputMint={target_mint_address}&amount={int(jumlah_sol * 1_000_000_000)}&slippageBps={slippage_bps}"
    
    try:
        print("Meminta Quote dari Jupiter...")
        quote_res = requests.get(quote_url).json()
        if "error" in quote_res:
            return False, f"Jupiter Error: {quote_res['error']}"
            
        swap_url = "https://quote-api.jup.ag/v6/swap"
        swap_payload = {
            "quoteResponse": quote_res,
            "userPublicKey": str(wallet.pubkey()),
            "wrapAndUnwrapSol": True
        }
        
        print("Meminta Transaksi dari Jupiter...")
        swap_res = requests.post(swap_url, json=swap_payload).json()
        
        if "error" in swap_res:
            return False, f"Jupiter Swap Error: {swap_res['error']}"
            
        tx_base64 = swap_res["swapTransaction"]
        tx_bytes = base64.b64decode(tx_base64)
        
        txn = VersionedTransaction.from_bytes(tx_bytes)
        signed_txn = wallet.sign_message(txn.message)
        final_txn = VersionedTransaction(txn.message, [signed_txn])
        
        print("Mengirim transaksi Swap ke jaringan...")
        response = client.send_transaction(final_txn)
        tx_hash = response.value
        
        print("Menunggu konfirmasi (maksimal 30 detik)...")
        client.confirm_transaction(tx_hash, commitment="confirmed")
        
        return True, str(tx_hash)

    except Exception as e:
        return False, f"Error Swap: {e}"

# --- FUNGSI BARU: DEVNET VIA NODE ORCA ---
def swap_devnet_via_node(direction="SOL_TO_TOKENB", amount_sol=0.001, amount_tokenb_raw=1000):
    """
    Panggil modul Node Orca Devnet yang sudah terbukti.
    direction: 'SOL_TO_TOKENB' atau 'TOKENB_TO_SOL'
    """
    if not devnet_live_enabled():
        return False, "DEVNET_LIVE=false (tidak menjalankan swap devnet)."

    script = "web3_devnet/lp_devnet_executor.mjs" if direction == "SOL_TO_TOKENB" else "web3_devnet/swap_orca_devnet.mjs"
    env = os.environ.copy()
    env.update({
        "SWAP_MODE": os.getenv("DEVNET_SWAP_MODE", "dry-run"),
        "SWAP_DIRECTION": direction,
        "LP_DEVNET_AMOUNT_SOL": str(amount_sol),
        "AMOUNT_TOKENB_RAW": str(amount_tokenb_raw),
        "DEVNET_POOL_ID": DEVNET_POOL_ID,
    })

    try:
        proc = subprocess.run(
            ["node", script],
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )
        ok = proc.returncode == 0
        out = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        return ok, out[-800:]
    except Exception as exc:
        return False, f"DEVNET_NODE_ERROR: {exc}"

def laporan_kas_devnet(state=None):
    """
    Ringkasan kas devnet untuk dicatat di state (jika dipanggil).
    Mengembalikan dict saldo SOL + tokenB (tokenB dibaca best-effort via RPC token account).
    """
    info = {
        "devnet_live": devnet_live_enabled(),
        "sol_balance": 0.0,
        "tokenb_balance_raw": None,
        "pool_id": DEVNET_POOL_ID,
        "tokenb_mint": DEVNET_TOKENB_MINT,
    }
    try:
        info["sol_balance"] = cek_saldo()
    except Exception as e:
        info["sol_error"] = str(e)
    return info
