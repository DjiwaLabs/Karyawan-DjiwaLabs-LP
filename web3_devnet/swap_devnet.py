"""
DJIWA LABS - FASE 4: SWAP / TRANSFER DEVNET (REAL SPL TX, DEFAULT DRY-RUN)
- dry-run: build tx saja, tidak kirim.
- execute: kirim transaksi nyata SPL token di Solana Devnet.
Tidak pernah mencetak private key.
"""

import os
import json
import base64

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

    try:
        arr = json.loads(pk_raw)
        if isinstance(arr, list) and len(arr) == 64:
            return Keypair.from_bytes(bytes(arr))
    except Exception:
        pass

    try:
        return Keypair.from_base58_string(pk_raw)
    except Exception:
        pass

    try:
        raw = base64.b64decode(pk_raw)
        if len(raw) == 64:
            return Keypair.from_bytes(raw)
    except Exception:
        pass

    raise RuntimeError("Format SOLANA_PRIVATE_KEY tidak dikenali.")


def get_quote(pair: dict, amount_in: float) -> dict:
    """
    Placeholder quote. Nanti diganti integrasi DEX devnet (Raydium/Orca)
    setelah pool devnet dipastikan likuid.
    """
    return {
        "pair_id": pair["id"],
        "amount_in": amount_in,
        "estimated_out": amount_in * 100.0,
        "slippage_bps": SLIPPAGE_BPS,
    }


def build_transaction(pair: dict, quote: dict, keypair) -> dict:
    """
    Build transaksi nyata SPL Token transfer di devnet:
    Kirim sedikit USDC devnet ke diri sendiri (self-transfer SPL)
    untuk menguji instruksi SPL Token + signing + broadcast.
    """
    from solana.rpc.api import Client
    from solders.pubkey import Pubkey
    from solders.transaction import Transaction
    from solders.message import Message
    from spl.token.instructions import transfer_checked, TransferCheckedParams
    from spl.token.constants import TOKEN_PROGRAM_ID

    client = Client(SOLANA_RPC_URL)
    sender = keypair.pubkey()

    # USDC devnet mint dari config
    usdc_mint = Pubkey.from_string(pair["token_out"])

    # Cari token account (ATA) untuk USDC milik sender
    # Untuk uji ini, kita asumsikan ATA sudah ada (dibuat oleh faucet Circle)
    from solders.associated_token_account import get_associated_token_address
    ata = get_associated_token_address(sender, usdc_mint)

    # Transfer 0.001 USDC (6 decimals) ke diri sendiri sebagai uji SPL transfer
    amount = int(0.001 * 10 ** pair["decimals_out"])

    ix = transfer_checked(
        TransferCheckedParams(
            program_id=TOKEN_PROGRAM_ID,
            source=ata,
            mint=usdc_mint,
            dest=ata,
            owner=sender,
            amount=amount,
            decimals=pair["decimals_out"],
            signers=[],
        )
    )

    recent = client.get_latest_blockhash()
    blockhash = recent.value.blockhash

    msg = Message.new_with_blockhash([ix], sender, blockhash)
    tx = Transaction.new_unsigned(msg)
    tx.sign([keypair], blockhash)

    raw = bytes(tx)
    return {
        "quote": quote,
        "priority_fee_microlamports": PRIORITY_FEE_MICROLAMPORTS,
        "status": "built",
        "raw_b64": base64.b64encode(raw).decode("ascii"),
        "signature_preview": str(tx.signatures[0]) if tx.signatures else None,
        "ata": str(ata),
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
    return {
        "tx_signature": str(resp.value),
        "status": "sent_to_devnet",
    }


def run_swap(pair_id: str, amount_in: float, sol_balance: float, macro_status: str) -> dict:
    pair = next((p for p in TOKEN_PAIRS if p["id"] == pair_id and p["enabled"]), None)
    if not pair:
        raise ValueError(f"Pair {pair_id} tidak ditemukan / disabled.")

    validate_pre_swap(sol_balance, amount_in, macro_status)

    keypair = load_keypair()
    log_event("WALLET_LOADED", {"pubkey": str(keypair.pubkey())})

    quote = get_quote(pair, amount_in)
    log_event("QUOTE", quote)

    tx = build_transaction(pair, quote, keypair)
    log_event("TX_BUILT", {
        "quote": tx["quote"],
        "priority_fee_microlamports": tx["priority_fee_microlamports"],
        "status": tx["status"],
        "signature_preview": tx.get("signature_preview"),
        "ata": tx.get("ata"),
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
    return {
        "mode": "execute",
        "tx": {k: v for k, v in tx.items() if k != "raw_b64"},
        "result": result,
    }
