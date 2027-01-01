# ompu_etika.py - Penjaga Etika & Keamanan (Ompu)
# Versi: migrasi lapisan Devnet (aditif, default paper tetap aman)

import os
import re

# --- LAPISAN DEVNET (ADITIF) ---
def devnet_live_enabled():
    return os.getenv("DEVNET_LIVE", "false").lower() == "true"

DEVNET_MAX_AMOUNT_SOL = float(os.getenv("DEVNET_MAX_AMOUNT_SOL", "0.001"))
DEVNET_MAX_SLIPPAGE_BPS = int(os.getenv("DEVNET_MAX_SLIPPAGE_BPS", "100"))

def is_devnet_rpc(rpc_url=None):
    url = (rpc_url or os.getenv("SOLANA_RPC_URL", "") or "").lower()
    return "devnet" in url

def sanitasi_error(pesan_error):
    """
    Menerjemahkan error mentah dari Blockchain/Python menjadi pesan manusiawi.
    """
    err = str(pesan_error)
    
    # Sembunyikan API Key RPC jika tidak sengaja tercetak
    err = re.sub(r'api-key=[a-zA-Z0-9\-]+', 'api-key=***', err)
    
    if "InsufficientFundsForRent" in err or "insufficient funds" in err.lower():
        return "Saldo SOL tidak cukup untuk biaya sewa akun token."
    elif "SlippageToleranceExceeded" in err or "slippage" in err.lower():
        return "Harga berubah terlalu cepat (Slippage). Transaksi dibatalkan demi keamanan."
    elif "BlockhashNotFound" in err:
        return "Jaringan Solana sedang sibuk. Transaksi kadaluarsa."
    elif "Transaction simulation failed" in err:
        return "Simulasi transaksi gagal. Periksa kembali parameter atau saldo."
    elif "HTTP Error 429" in err:
        return "Batas permintaan RPC tercapai. Bot butuh istirahat sejenak."
    else:
        return f"Error tidak dikenal: {err[:150]}..."

def validasi_transaksi(saldo_sekarang, jumlah_diminta, batas_maksimal):
    """
    Memastikan saldo cukup dan tidak melebihi batas maksimal.
    """
    if jumlah_diminta <= 0:
        return False, "Jumlah transaksi harus lebih dari 0."
    if saldo_sekarang < (jumlah_diminta + 0.005): # Sisakan 0.005 SOL untuk gas
        return False, f"Saldo kurang. Saldo saat ini: {saldo_sekarang:.4f} SOL, dibutuhkan: {jumlah_diminta + 0.005:.4f} SOL."
    if jumlah_diminta > batas_maksimal:
        return False, f"Jumlah {jumlah_diminta} SOL melebihi batas aman per transaksi ({batas_maksimal} SOL)."
    return True, "Validasi sukses."

def validasi_devnet(saldo_sekarang, jumlah_diminta, slippage_bps=None, rpc_url=None):
    """
    Guardrail khusus devnet live:
    - RPC wajib devnet
    - Amount <= DEVNET_MAX_AMOUNT_SOL
    - Slippage <= DEVNET_MAX_SLIPPAGE_BPS
    - Saldo cukup + gas
    """
    if not devnet_live_enabled():
        return True, "Devnet live tidak aktif (paper mode)."

    if not is_devnet_rpc(rpc_url):
        return False, "GUARDRAIL: RPC bukan devnet. Dibatalkan."

    if jumlah_diminta <= 0:
        return False, "Jumlah transaksi harus lebih dari 0."

    if jumlah_diminta > DEVNET_MAX_AMOUNT_SOL:
        return False, f"Jumlah {jumlah_diminta} SOL melebihi batas devnet ({DEVNET_MAX_AMOUNT_SOL} SOL)."

    if slippage_bps is not None and slippage_bps > DEVNET_MAX_SLIPPAGE_BPS:
        return False, f"Slippage {slippage_bps} bps melebihi batas devnet ({DEVNET_MAX_SLIPPAGE_BPS} bps)."

    if saldo_sekarang < (jumlah_diminta + 0.005):
        return False, f"Saldo SOL tidak cukup + gas. Saldo: {saldo_sekarang:.4f} SOL."

    return True, "Validasi devnet sukses."

def cek_anti_revenge(last_sl_time_iso, now_time_iso, min_gap_hours=1.0):
    """
    Guardrail anti-revenge trade sederhana:
    Re-entry setelah SL wajib jeda minimal (default 1 jam).
    Mengembalikan (ok, pesan).
    """
    try:
        from datetime import datetime
        t1 = datetime.fromisoformat(last_sl_time_iso)
        t2 = datetime.fromisoformat(now_time_iso)
        gap_hours = (t2 - t1).total_seconds() / 3600.0
        if gap_hours < min_gap_hours:
            return False, f"Anti-revenge: jeda sejak SL baru {gap_hours:.2f} jam (< {min_gap_hours} jam)."
        return True, "Jeda re-entry memenuhi syarat."
    except Exception as exc:
        return False, f"Anti-revenge: gagal parse waktu ({exc})."
