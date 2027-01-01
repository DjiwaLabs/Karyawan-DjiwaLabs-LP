# main.py - Sang Manajer (Kepala Divisi)
# Versi: orkestrator Devnet Live (aditif, default paper aman)

import json
import os
import sys
import logging
import re
from pathlib import Path
from datetime import datetime, timezone

from siboru_scanner import scan_market, fetch_pair_by_address
from parhata_validator import process_and_validate, pair_metrics, score_pair, is_eligible
from raja_executor import execute_trades, position_value, number
from panongani_reporter import write_reports, send_discord_notification
from pande_harta import cek_saldo, get_wallet, kirim_sol, laporan_kas_devnet
from ompu_etika import sanitasi_error, validasi_transaksi
from parhulubalang_macro import cek_kondisi_pasar, cek_kondisi_pasar_devnet
from config import STARTING_CASH_USD

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
log = logging.getLogger("manajer")

DATA_DIR = Path("data")
STATE_FILE = DATA_DIR / "paper_state.json"

# --- KONFIGURASI FASE 3 (paper) ---
DRY_RUN = False
BATAS_MAKSIMAL_SOL = 0.05
JUMLAH_TRANSFER = 0.001

# --- LAPISAN DEVNET ---
def devnet_live_enabled():
    return os.getenv("DEVNET_LIVE", "false").lower() == "true"

def load_state():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not STATE_FILE.exists():
        return {"version": 2, "starting_cash_usd": STARTING_CASH_USD, "cash_usd": STARTING_CASH_USD, "positions": {}, "closed_trades": [], "events": [], "last_run_at": None}
    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        state.setdefault("positions", {})
        return state
    except Exception as exc:
        log.error(f"Gagal baca state: {exc}")
        return {"version": 2, "starting_cash_usd": STARTING_CASH_USD, "cash_usd": STARTING_CASH_USD, "positions": {}, "closed_trades": [], "events": [], "last_run_at": None}

def save_state(state):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    os.replace(tmp, STATE_FILE)

def main():
    log.info("=== MANAJER: Memulai Rapat Karyawan DJIWA LP ===")

    is_devnet = devnet_live_enabled()
    log.info(f"MODE: {'DEVNET LIVE' if is_devnet else 'PAPER (ARSIP)'}")

    # 1. Cek Pasar Makro (Parhulubalang)
    if is_devnet:
        macro_info = cek_kondisi_pasar_devnet()
        pasar_aman = bool(macro_info.get("safe", True))
        pesan_pasar = macro_info.get("message", "Status makro tidak diketahui.")
        devnet_macro_safe = macro_info.get("devnet_macro_safe", False)
    else:
        pasar_aman, pesan_pasar = cek_kondisi_pasar()
        devnet_macro_safe = False

    log.info(f"Parhulubalang: {pesan_pasar}")

    # 2. Cek Web3 Devnet (Pande)
    log.info("Memanggil Pande untuk mengecek saldo Dompet Web3...")
    saldo_devnet = cek_saldo()
    log.info(f"💰 SALDO DEVNET SAAT INI: {saldo_devnet} SOL")

    devnet_kas = laporan_kas_devnet() if is_devnet else None

    # 3. Latihan tembak paper (hanya saat mode paper)
    if not is_devnet:
        valid, pesan = validasi_transaksi(saldo_devnet, JUMLAH_TRANSFER, BATAS_MAKSIMAL_SOL)

        if valid and not DRY_RUN and pasar_aman:
            wallet = get_wallet()
            if wallet:
                alamat_sendiri = str(wallet.pubkey())
                log.info(f"🚀 RAJA LATIHAN TEMBAK! Mengirim {JUMLAH_TRANSFER} SOL ke diri sendiri...")

                for i in range(3):
                    sukses, hasil = kirim_sol(alamat_sendiri, JUMLAH_TRANSFER)
                    if sukses:
                        log.info(f"🎯 TEMBAKAN {i+1} BERHASIL! Hash: {hasil}")
                        log.info(f"Lihat: https://explorer.solana.com/tx/{hasil}?cluster=devnet")
                    else:
                        log.warning(f"❌ TEMBAKAN {i+1} GAGAL: {sanitasi_error(hasil)}")
        elif not pasar_aman:
            log.warning("Latihan tembak dibatalkan karena pasar sedang bahaya (Macro Guard).")
        elif DRY_RUN:
            log.info("[DRY_RUN] Mode simulasi aktif, tidak ada transaksi.")
        else:
            log.warning(f"❌ Validasi Gagal: {pesan}")

    # 4. Scanner & Eksekutor Simulasi / Devnet
    raw_pairs, disc_err, pair_err, token_count = scan_market()
    log.info(f"Siboru selesai: {len(raw_pairs)} data mentah ditemukan.")

    valid_pairs = process_and_validate(raw_pairs)
    eligible_count = sum(1 for p in valid_pairs if p['eligible'])
    devnet_candidates = sum(1 for p in valid_pairs if p.get("devnet_candidate"))
    log.info(f"Parhata selesai: {eligible_count} pool lolos seleksi, {devnet_candidates} kandidat devnet.")

    state = load_state()
    for pos in state["positions"].values():
        try:
            p = fetch_pair_by_address(pos["chain"], pos["pair_address"])
            if p:
                m = pair_metrics(p)
                m["score"] = score_pair(m)
                m["eligible"] = is_eligible(m)
                m["devnet_candidate"] = bool(m.get("devnet_ready") or m.get("devnet_candidate"))
                valid_pairs.append(m)
        except Exception as exc:
            log.warning(f"Gagal refresh {pos.get('symbol')}: {exc}")

    # Oper status pasar_aman ke Raja (Raja sudah sinkron Ompu & macro)
    execute_trades(valid_pairs, state, pasar_aman=pasar_aman)
    log.info(f"Raja selesai: {len(state['positions'])} posisi aktif saat ini.")

    state["last_run_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if devnet_kas:
        state["devnet_kas"] = devnet_kas
    save_state(state)

    write_reports(valid_pairs, state, disc_err, pair_err, token_count)

    total_position_value = 0.0
    for p in state["positions"].values():
        total_position_value += position_value(p, number(p.get("last_price_usd"), 0)) + number(p.get("estimated_fees_usd"), 0)

    cash = number(state.get("cash_usd"), 0)
    equity = cash + total_position_value
    pnl = equity - number(state.get("starting_cash_usd"), STARTING_CASH_USD)

    summary_for_discord = {
        "generated_at": state["last_run_at"],
        "equity_usd": equity,
        "total_pnl_usd": pnl,
        "cash_usd": cash,
        "open_positions": len(state["positions"]),
        "saldo_devnet": saldo_devnet,
        "macro_status": pesan_pasar,
        "devnet_live": is_devnet,
        "devnet_macro_safe": devnet_macro_safe,
        "devnet_kas": devnet_kas,
    }

    send_discord_notification(state, summary_for_discord)

    # 5. Update Kantor Virtual (HTML)
    try:
        html_path = Path("index.html")
        if html_path.exists():
            html_content = html_path.read_text(encoding="utf-8")

            pnl_str = f"+${pnl:.2f}" if pnl >= 0 else f"-${abs(pnl):.2f}"
            pnl_class = "profit" if pnl >= 0 else "loss"

            html_content = re.sub(r'<strong id="pnl-total" class="[^"]*">.*?</strong>',
                                  f'<strong id="pnl-total" class="{pnl_class}">{pnl_str}</strong>', html_content)
            html_content = re.sub(r'<strong id="pnl-mengambang" class="[^"]*">.*?</strong>',
                                  f'<strong id="pnl-mengambang" class="{pnl_class}">{pnl_str}</strong>', html_content)
            html_content = re.sub(r'<strong id="posisi-terbuka">.*?</strong>',
                                  f'<strong id="posisi-terbuka">{len(state["positions"])}/5</strong>', html_content)

            html_path.write_text(html_content, encoding="utf-8")
            log.info("Kantor Virtual berhasil diperbarui!")
    except Exception as e:
        log.error(f"Gagal update Kantor Virtual: {e}")

    log.info("=== RAPAT SELESAI ===")

if __name__ == "__main__":
    main()
