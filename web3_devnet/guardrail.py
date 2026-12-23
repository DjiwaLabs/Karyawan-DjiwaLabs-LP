"""
DJIWA LABS - GUARDRAIL
Menolak eksekusi jika bukan devnet, makro tidak aman, atau saldo kurang.
"""

from web3_devnet.devnet_config import (
    SOLANA_RPC_URL,
    SOLANA_NETWORK,
    REQUIRE_MACRO_SAFE,
    ABORT_ON_RPC_MISMATCH,
    MAX_SWAP_AMOUNT_SOL,
)

def is_devnet() -> bool:
    if "devnet" not in SOLANA_RPC_URL.lower():
        return False
    if SOLANA_NETWORK.lower() != "devnet":
        return False
    return True

def check_macro_safe(macro_status: str) -> bool:
    if not REQUIRE_MACRO_SAFE:
        return True
    return macro_status == "SAFE"

def check_balance(sol_balance: float, amount: float) -> bool:
    return sol_balance >= (amount + 0.001)

def validate_pre_swap(sol_balance: float, amount: float, macro_status: str) -> bool:
    if ABORT_ON_RPC_MISMATCH and not is_devnet():
        raise RuntimeError("GUARDRAIL: RPC bukan devnet. ABORT.")
    if not check_macro_safe(macro_status):
        raise RuntimeError("GUARDRAIL: Makro tidak aman (Parhulubalang). ABORT.")
    if amount > MAX_SWAP_AMOUNT_SOL:
        raise RuntimeError("GUARDRAIL: Amount melebihi batas aman. ABORT.")
    if not check_balance(sol_balance, amount):
        raise RuntimeError("GUARDRAIL: Saldo SOL tidak cukup + fee. ABORT.")
    return True
