"""
DJIWA LABS - FASE 4: SWAP DEVNET (DRY-RUN DEFAULT)
Catatan: Logika build/sign tx masih placeholder untuk dry-run.
"""

from web3_devnet.devnet_config import (
    SWAP_MODE,
    TOKEN_PAIRS,
    SLIPPAGE_BPS,
    PRIORITY_FEE_MICROLAMPORTS,
)
from web3_devnet.guardrail import validate_pre_swap
from web3_devnet.logger import log_event

def get_quote(pair: dict, amount_in: float) -> dict:
    return {
        "pair_id": pair["id"],
        "amount_in": amount_in,
        "estimated_out": amount_in * 100.0,  # placeholder
        "slippage_bps": SLIPPAGE_BPS,
    }

def build_transaction(quote: dict) -> dict:
    return {
        "quote": quote,
        "priority_fee_microlamports": PRIORITY_FEE_MICROLAMPORTS,
        "status": "built",
    }

def send_transaction(tx: dict) -> dict:
    return {
        "tx_signature": "SIMULATED_TX_SIGNATURE_DEVNET",
        "status": "confirmed_simulated",
    }

def run_swap(pair_id: str, amount_in: float, sol_balance: float, macro_status: str) -> dict:
    pair = next((p for p in TOKEN_PAIRS if p["id"] == pair_id and p["enabled"]), None)
    if not pair:
        raise ValueError(f"Pair {pair_id} tidak ditemukan / disabled.")

    validate_pre_swap(sol_balance, amount_in, macro_status)

    quote = get_quote(pair, amount_in)
    log_event("QUOTE", quote)

    tx = build_transaction(quote)

    if SWAP_MODE == "dry-run":
        log_event("DRY_RUN", {"tx": tx, "note": "Tidak dikirim."})
        return {"mode": "dry-run", "tx": tx, "status": "ok_dry_run"}

    result = send_transaction(tx)
    log_event("SWAP_SENT", result)
    return {"mode": "execute", "tx": tx, "result": result}
