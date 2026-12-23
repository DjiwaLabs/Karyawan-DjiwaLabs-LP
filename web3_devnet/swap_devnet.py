"""
DJIWA LABS - FASE 4: TRANSFER SPL DEVNET (DENGAN ATA CHECK, DEFAULT DRY-RUN)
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
    return {
        "pair_id": pair["id"],
        "amount_in": amount_in,
        "estimated_out": amount_in * 100.0,
        "slippage_bps": SLIPPAGE_BPS,
    }


def _get_associated_token_address(owner, mint):
    """Hitung ATA (Associated Token Account) secara manual pakai solders."""
    from solders.pubkey import Pubkey

    ASSOCIATED_TOKEN_PROGRAM_ID = Pubkey.from_string(
        "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL"
    )
    seeds = [bytes(owner), bytes(mint)]
    ata, _ = Pubkey.find_program_address(seeds, ASSOCIATED_TOKEN_PROGRAM_ID)
    return ata


def _build_create_ata_idempotent_ix(payer, ata, owner, mint):
    """Bangun instruksi create_idempotent_associated_token_account manual."""
    from solders.instruction import AccountMeta, Instruction
    from solders.pubkey import Pubkey

    ASSOCIATED_TOKEN_PROGRAM_ID = Pubkey.from_string(
        "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL"
    )
    TOKEN_PROGRAM_ID = Pubkey.from_string(
        "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
    )
    SYSTEM_PROGRAM_ID = Pubkey.from_string("11111111111111111111111111111111")

    # Discriminator untuk CreateIdempotent = 1
    data = bytes([1])

    accounts = [
        AccountMeta(payer, is_signer=True, is_writable=True),
        AccountMeta(ata, is_signer=False, is_writable=True),
        AccountMeta(owner, is_signer=False, is_writable=False),
        AccountMeta(mint, is_signer=False, is_writable=False),
        AccountMeta(SYSTEM_PROGRAM_ID, is_signer=False, is_writable=False),
        AccountMeta(TOKEN_PROGRAM_ID, is_signer=False, is_writable=False),
    ]

    return Instruction(ASSOCIATED_TOKEN_PROGRAM_ID, data, accounts)


def _build_transfer_checked_ix(source, mint, dest, owner, amount, decimals):
    """
    Bangun instruksi SPL transferChecked secara manual (tanpa spl-token package).
    Layout data: [discriminant (1 byte)] + [amount (8 bytes LE)] + [decimals (1 byte)]
    """
    from solders.instruction import AccountMeta, Instruction
    from solders.pubkey import Pubkey

    TOKEN_PROGRAM_ID = Pubkey.from_string(
        "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
    )
    TRANSFER_CHECKED_DISCRIMINANT = 12

    data = (
        bytes([TRANSFER_CHECKED_DISCRIMINANT])
        + amount.to_bytes(8, "little")
        + bytes([decimals])
    )

    accounts = [
        AccountMeta(source, is_signer=False, is_writable=True),
        AccountMeta(mint, is_signer=False, is_writable=False),
        AccountMeta(dest, is_signer=False, is_writable=True),
        AccountMeta(owner, is_signer=True, is_writable=False),
    ]

    return Instruction(TOKEN_PROGRAM_ID, data, accounts)


def build_transaction(pair: dict, quote: dict, keypair) -> dict:
    """
    Build transaksi SPL Token transfer nyata di devnet:
    - Cek apakah ATA USDC sudah ada.
    - Jika belum, tambahkan create_idempotent_associated_token_account.
    - Lalu transfer_checked self-transfer USDC 0.001.
    """
    from solana.rpc.api import Client
    from solders.pubkey import Pubkey
    from solders.transaction import Transaction
    from solders.message import Message

    client = Client(SOLANA_RPC_URL)
    sender = keypair.pubkey()

    usdc_mint = Pubkey.from_string(pair["token_out"])
    ata = _get_associated_token_address(sender, usdc_mint)

    # Cek apakah ATA sudah ada
    ata_info = client.get_account_info(ata)
    ata_exists = ata_info.value is not None

    instructions = []

    if not ata_exists:
        create_ix = _build_create_ata_idempotent_ix(
            payer=sender,
            ata=ata,
            owner=sender,
            mint=usdc_mint,
        )
        instructions.append(create_ix)

    amount = int(0.001 * 10 ** pair["decimals_out"])

    transfer_ix = _build_transfer_checked_ix(
        source=ata,
        mint=usdc_mint,
        dest=ata,
        owner=sender,
        amount=amount,
        decimals=pair["decimals_out"],
    )
    instructions.append(transfer_ix)

    recent = client.get_latest_blockhash()
    blockhash = recent.value.blockhash

    msg = Message.new_with_blockhash(instructions, sender, blockhash)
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
        "ata_exists": ata_exists,
        "instructions_count": len(instructions),
    }


def send_transaction(tx: dict) -> dict:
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
        "ata_exists": tx.get("ata_exists"),
        "instructions_count": tx.get("instructions_count"),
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
