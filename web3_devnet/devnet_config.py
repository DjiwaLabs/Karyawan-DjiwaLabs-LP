"""
DJIWA LABS - FASE 4: WEB3 DEVNET CONFIG
DEVNET ONLY. Tidak ada private key di file ini.
"""

import os

# --- NETWORK ---
SOLANA_RPC_URL = os.getenv("SOLANA_RPC_URL", "https://api.devnet.solana.com")
SOLANA_NETWORK = os.getenv("SOLANA_NETWORK", "devnet")

# --- WALLET ---
# Keypair dibaca dari GitHub Secret SOLANA_PRIVATE_KEY (jangan pernah dicetak).
SOLANA_PRIVATE_KEY = os.getenv("SOLANA_PRIVATE_KEY", "")

# --- SWAP PARAMS (KONSERVATIF) ---
SWAP_MODE = os.getenv("SWAP_MODE", "dry-run")  # dry-run | execute
SLIPPAGE_BPS = int(os.getenv("SLIPPAGE_BPS", "50"))
PRIORITY_FEE_MICROLAMPORTS = int(os.getenv("PRIORITY_FEE_MICROLAMPORTS", "10000"))
MAX_SWAP_AMOUNT_SOL = float(os.getenv("MAX_SWAP_AMOUNT_SOL", "0.01"))
MAX_DAILY_SWAPS = int(os.getenv("MAX_DAILY_SWAPS", "1"))

# --- GUARDRAIL ---
REQUIRE_MACRO_SAFE = os.getenv("REQUIRE_MACRO_SAFE", "true").lower() == "true"
ABORT_ON_RPC_MISMATCH = os.getenv("ABORT_ON_RPC_MISMATCH", "true").lower() == "true"
LOG_PRIVATE_KEY = False  # HARDCODED: TIDAK BOLEH TRUE

# --- TOKEN PAIR (DEVNET) ---
TOKEN_PAIRS = [
    {
        "id": "SOL_TO_DEVNET_USDC",
        "token_in": "So11111111111111111111111111111111111111112",
        "token_out": "4zMMC9srt5Ri5X14GAgXhaHii3GnPAEERYPJgZJDncDU",
        "decimals_in": 9,
        "decimals_out": 6,
        "max_amount_in": MAX_SWAP_AMOUNT_SOL,
        "enabled": True,
        "note": "Uji coba swap kecil SOL -> devnet USDC",
    }
]

# --- LOGGING ---
LOG_DIR = os.getenv("LOG_DIR", "./web3_devnet/logs")
LOG_LEVEL = os.getenv("LOG_LEVEL", "info")
