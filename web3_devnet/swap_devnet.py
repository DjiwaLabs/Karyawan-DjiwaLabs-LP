"""
DJIWA LABS - FASE 4: SWAP DEVNET (REAL SIGNING, DEFAULT DRY-RUN)
Mendukung:
- dry-run: build tx saja, tidak kirim.
- execute: kirim transaksi nyata ke Solana Devnet (uji signing & broadcast).
Tidak pernah mencetak private key.
"""

import os
import json
import base64
from datetime import datetime, timezone

from web3_devnet.devnet_config import (
    SWAP_MODE,
    TOKEN_PAIRS,
    SLIPPAGE_BPS,
    PRIORITY_FEE_MICROLAMPORTS,
    SOLANA_RPC_URL,
    SOLANA_PRIVATE_KEY,
)
from web3_devnet.guardrail import validate_pre_swap
from web3_devnet.logger import log_event


def load_keypair():
    """Baca keypair dari env SOLANA_PRIVATE_KEY tanpa mencetak isinya."""
    from solders.keypair import Keypair

    pk_raw = (SOLANA_PRIVATE_KEY or "").strip()
    if not pk_raw:
        raise RuntimeError("SOLANA_PRIVATE_KEY kosong.")

    # 1) JSON array 64 byte
    try:
        arr = json.loads(pk_raw)
        if isinstance(arr, list) and len(arr) == 64:
            return Keypair.from_bytes(bytes(arr))
    except Exception:
        pass

    # 2) Base58
    try:
        return Keypair.from_base58_string(pk_raw)
    except Exception:
        pass

    # 3) Base64
    try:
        raw = base64.b64decode(pk_raw)
        if len(raw) == 64:
            return Keypair.from_bytes(raw)
    except Exception:
        pass

    raise RuntimeError("Format SOLANA_PRIVATE_KEY tidak dikenali.")


def get_quote(pair: dict, amount_in: float) -> dict:
    """
    Placeholder quote. Nanti bisa diganti integrasi DEX devnet (Raydium/Orca).
    """
    return {
        "pair_id": pair["id"],
        "amount_in": amount_in,
        "estimated_out": amount_in * 100.0,
        "slippage_bps": SLIPPAGE_BPS,
    }


def build_transaction(pair: dict, quote: dict, keypair) -> dict:
    """
    Bangun transaksi devnet nyata (self-transfer 0 lamports + memo)
    sebagai uji signing & broadcast di devnet.
    """
    from solana.rpc.api import Client
    from solana.transaction import Transaction
    from solders.pubkey import Pubkey
    from solders.system_program import transfer, TransferParams

    client = Client(SOLANA_RPC_URL)
    sender = keypair.pubkey()

    # Self-transfer 1 lamport (0.000000001 SOL) — uji signing nyata di devnet
    ix = transfer(
        TransferParams(
            from_pubkey=sender,
            to_pubkey=sender,
            lamports=1,
        )
    )

    recent = client.get_latest_blockhash()
    blockhash = recent.value.blockhash

    tx = Transaction(fee_payer=sender, recent_blockhash=blockhash)
    tx.add(ix)
    tx.sign(keypair)

    raw = tx.serialize()
    return {
        "quote": quote,
        "priority_fee_microlamports": PRIORITY_FEE_MICROLAMPORTS,
        "status": "built",
        "raw_b64": base64.b64encode(raw).decode("ascii"),
        "signature_preview": str(tx.signatures[0]) if tx.signatures else None,
    }


def send_transaction(tx: dict) -> dict:
    """
    Kirim transaksi nyata ke Solana Devnet.
    Hanya dipanggil jika SWAP_MODE == 'execute'.
    """
    from solana.rpc.api import Client

    raw = base64.b64decode(tx["raw_b64"])
    client = Client(SOLANA_RPC_URL)
    resp = client.send_raw_transaction(raw)
    sig = str(resp.value)
    return {
        "tx_signature": sig,
        "status": "sent_to_devnet",
    }


def run_swap(pair_id: str, amount_in: float, sol_balance: float, macro_status: str) -> dict:
    pair = next((p for p in TOKEN_PAIRS if p["id"] == pair_id and p["enabled"]), None)
    if not pair:
        raise ValueError(f"Pair {pair_id} tidak ditemukan / disabled.")

    # Guardrail dulu sebelum apa pun
    validate_pre_swap(sol_balance, amount_in, macro_status)

    keypair = load_keypair()
    log_event("WALLET_LOADED", {"pubkey": str(keypair.pubkey())})

    quote = get_quote(pair, amount_in)
    log_event("QUOTE", quote)

    tx = build_transaction(pair, quote, keypair)
    # Jangan log raw_b64 penuh untuk menghindari noise
    log_event("TX_BUILT", {
        "quote": tx["quote"],
        "priority_fee_microlamports": tx["priority_fee_microlamports"],
        "status": tx["status"],
        "signature_preview": tx.get("signature_preview"),
    })

    if SWAP_MODE == "dry-run":
        log_event("DRY_RUN", {"note": "Tidak dikirim."})
        return {
            "mode": "dry-run",
            "tx": {k: v for k, v in tx.items() if k != "raw_b64"},
            "status": "ok_dry_run",
        }

    result = send_transaction(tx)
    log_event("SWAP_SENT", result)
    return {"mode": "execute", "tx": {k: v for k, v in tx.items() if k != "raw_b64"}, "result": result}
