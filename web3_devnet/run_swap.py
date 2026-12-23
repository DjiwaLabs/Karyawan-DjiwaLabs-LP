"""
DJIWA LABS - ENTRY POINT SWAP DEVNET
Default: dry-run. Eksekusi harus SWAP_MODE=execute.
"""

import sys
from web3_devnet.swap_devnet import run_swap
from web3_devnet.logger import log_event

def main():
    # Placeholder: ambil dari sistem/reporter yang sudah ada di repo
    pair_id = "SOL_TO_DEVNET_USDC"
    amount_in = 0.01
    sol_balance = 19.9953  # contoh dari laporan Panongani
    macro_status = "SAFE"

    try:
        result = run_swap(pair_id, amount_in, sol_balance, macro_status)
        print("RESULT:", result)
    except Exception as e:
        log_event("ERROR", {"message": str(e)})
        print("ERROR:", e)
        sys.exit(1)

if __name__ == "__main__":
    main()
