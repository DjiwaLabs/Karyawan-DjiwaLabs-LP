# parhulubalang_macro.py - Karyawan 7: Penjaga Pasar (Parhulubalang)
# Versi: migrasi lapisan Devnet (aditif, default paper tetap aman)

import os
import json
import logging
from urllib.request import Request, urlopen

log = logging.getLogger("parhulubalang")

# --- LAPISAN DEVNET (ADITIF) ---
def devnet_live_enabled():
    return os.getenv("DEVNET_LIVE", "false").lower() == "true"

def cek_kondisi_pasar():
    """
    Memantau pergerakan harga Bitcoin (BTC) dalam 1 jam terakhir.
    Jika turun lebih dari -7%, pasar dianggap bahaya (Crash).
    """
    try:
        # Menggunakan DexScreener untuk mencari pair WBTC dengan likuiditas tertinggi
        url = "https://api.dexscreener.com/latest/dex/search?q=WBTC"
        req = Request(url, headers={"User-Agent": "DJIWA-MacroWatcher/1.0"})
        
        with urlopen(req, timeout=10) as response:
            data = json.loads(response.read().decode("utf-8"))
            
        pairs = data.get("pairs", [])
        if not pairs:
            return True, "Data BTC tidak ditemukan. Asumsi pasar normal."
            
        # Ambil data pair BTC pertama (yang paling relevan)
        btc_pair = pairs[0]
        change_1h = float(btc_pair.get("priceChange", {}).get("h1", 0))
        
        # ATURAN CIRCUIT BREAKER:
        # Jika BTC turun lebih dari 7% dalam 1 jam terakhir
        if change_1h < -7.0:
            pesan = f"⚠️ BAHAYA! BTC turun {change_1h}% dalam 1 jam. Rem darurat aktif!"
            log.warning(pesan)
            return False, pesan
            
        pesan = f"✅ Pasar aman. BTC 1h: {change_1h:+.2f}%"
        log.info(pesan)
        return True, pesan

    except Exception as e:
        # Jika gagal ambil data, kita default-kan aman agar sistem tidak mati total
        pesan = f"Gagal cek pasar makro: {e}. Lanjut dengan hati-hati."
        log.warning(pesan)
        return True, pesan

def cek_kondisi_pasar_devnet():
    """
    Pembungkus untuk mode Devnet Live.
    Mengembalikan dict: {safe, message, devnet_macro_safe, devnet_live}
    """
    safe, message = cek_kondisi_pasar()
    is_dev = devnet_live_enabled()
    return {
        "safe": safe,
        "message": message,
        "devnet_live": is_dev,
        "devnet_macro_safe": bool(safe and is_dev),
    }
