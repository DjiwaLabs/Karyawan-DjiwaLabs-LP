# panongani_reporter.py - Karyawan 4: Laporan & Discord (Panongani)
# Versi: laporan khusus DEVNET LIVE + Detail Posisi Devnet

import csv, json, os
from pathlib import Path
from urllib.request import Request, urlopen
from datetime import datetime, timezone
from raja_executor import position_value, number, iso_now

REPORT_DIR = Path("reports")

def devnet_live_enabled():
    return os.getenv("DEVNET_LIVE", "false").lower() == "true"

DEVNET_POOL_ID = os.getenv("DEVNET_POOL_ID", "3KBZiL2g8C7tiJ32hTv5v3KM7aK9htpqTw4cTXz1HvPt")

def write_reports(pairs, state, discovery_errors, pair_errors, token_count):
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    is_devnet = devnet_live_enabled()

    open_rows = []
    total_position_value = 0.0
    for key, pos in state["positions"].items():
        value = position_value(pos, number(pos.get("last_price_usd"), number(pos.get("entry_price"), 0)))
        fees = number(pos.get("estimated_fees_usd"), 0)
        total_position_value += value + fees
        open_rows.append({
            "symbol": pos.get("symbol", ""), "chain": pos.get("chain", ""),
            "invested_usd": round(number(pos.get("invested_usd"), 0), 2),
            "current_value_usd": round(value + fees, 2),
            "pnl_usd": round(value + fees - number(pos.get("invested_usd"), 0), 2)
        })

    cash = number(state.get("cash_usd"), 0)
    equity = cash + total_position_value
    pnl = equity - number(state.get("starting_cash_usd"), 10000)

    summary = {
        "generated_at": iso_now(),
        "mode": "DEVNET_LIVE" if is_devnet else "PAPER",
        "devnet_live": is_devnet,
        "devnet_pool_id": DEVNET_POOL_ID,
        "devnet_kas": state.get("devnet_kas"),
        "tokens_checked": token_count,
        "pairs_seen": len(pairs),
        "open_positions": len(state["positions"]),
        "cash_usd": round(cash, 2),
        "equity_usd": round(equity, 2),
        "total_pnl_usd": round(pnl, 2),
        "errors": discovery_errors + pair_errors
    }

    (REPORT_DIR / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    if open_rows:
        with (REPORT_DIR / "open_positions.csv").open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=open_rows[0].keys())
            writer.writeheader()
            writer.writerows(open_rows)


def send_discord_notification(state, summary):
    webhook_url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if not webhook_url:
        print("Discord webhook not configured.")
        return

    def usd(val): return f"${val:,.2f}"
    is_devnet = summary.get("devnet_live", devnet_live_enabled())
    saldo_devnet = summary.get("saldo_devnet", 0.0)
    macro_status = summary.get("macro_status", "Status makro tidak diketahui.")
    mode_exec = os.getenv("DEVNET_SWAP_MODE", "dry-run")

    embed_color = 3447003
    if "BAHAYA" in macro_status:
        embed_color = 15158332

    if is_devnet:
        desc = "**🟢 DEVNET LIVE**\n\n"
        desc += (
            f"**🌐 DOMPET WEB3 (DEVNET)**\n"
            f"Saldo Web3: {saldo_devnet:.4f} SOL\n"
            f"Pool Devnet: `{summary.get('devnet_pool_id', DEVNET_POOL_ID)}`\n"
            f"Mode Eksekusi: {mode_exec.upper()}\n\n"
        )
        desc += (
            f"**🛡️ STATUS PASAR (MACRO)**\n"
            f"{macro_status}\n\n"
        )

        recent_events = [ev for ev in state.get("events", []) if str(ev.get("type", "")).startswith("DEVNET_")]
        recent_events = recent_events[-5:]
        if recent_events:
            desc += "**⚔️ Aksi Terakhir Devnet:**\n"
            for ev in reversed(recent_events):
                etype = ev.get("type", "")
                msg = ev.get("message", "")
                if etype in ("DEVNET_OPEN_OK", "DEVNET_CLOSE_OK"):
                    desc += f"🌐✅ {msg}\n"
                elif etype in ("DEVNET_GUARD_BLOCK", "DEVNET_ERROR"):
                    desc += f"🌐⛔ {msg}\n"
                elif etype == "DEVNET_SKIP":
                    desc += f"🌐⏭️ {msg}\n"
            desc += "\n"
        else:
            desc += "**⚔️ Aksi Terakhir Devnet:**\nBelum ada aksi devnet pada siklus ini.\n\n"

        # --- DETAIL POSISI DEVNET ---
        devnet_positions = state.get("positions", {})
        if devnet_positions:
            desc += "**📊 Detail Posisi Devnet:**\n"
            for key, pos in devnet_positions.items():
                symbol = pos.get("symbol", "UNKNOWN")
                chain = pos.get("chain", "")
                pair_addr = pos.get("pair_address", "")
                invested = number(pos.get("invested_usd"), 0)
                last_price = number(pos.get("last_price_usd"), 0)
                fees = number(pos.get("estimated_fees_usd"), 0)
                val = position_value(pos, last_price) + fees
                pnl_pos = val - invested
                roi = ((val / invested) - 1) * 100 if invested > 0 else 0
                note = pos.get("devnet_note", "")
                sig_line = ""
                if "Signature:" in note:
                    try:
                        sig_line = note.split("Signature:")[-1].strip().splitlines()[0]
                    except Exception:
                        pass
                desc += f"• {symbol} ({chain})\n"
                desc += f"  Pair: `{pair_addr}`\n"
                desc += f"  Invested: ${invested:.2f} | Val: ${val:.2f} | PnL: {pnl_pos:+.2f} ({roi:+.1f}%)\n"
                if sig_line:
                    desc += f"  Tx: `{sig_line}`\n"
            desc += "\n"
        else:
            desc += "**📊 Detail Posisi Devnet:**\nBelum ada posisi devnet aktif.\n\n"

        title = "📊 Laporan Karyawan Digital — DEVNET LIVE"
        footer = "DexScreener • Devnet Live Tracker • Bukan Saran Investasi"
    else:
        pnl = summary["total_pnl_usd"]
        desc = "**📄 PAPER (ARSIP)**\n\n"
        desc += (
            f"**📝 SIMULASI KERTAS (PAPER)**\n"
            f"Total Ekuitas: {usd(summary['equity_usd'])}\n"
            f"P/L Total: {'+' if pnl >= 0 else ''}{usd(pnl)}\n"
            f"Saldo Kas: {usd(summary['cash_usd'])}\n"
            f"Posisi Terbuka: {summary['open_positions']} / 5\n\n"
        )
        desc += f"**🛡️ STATUS PASAR (MACRO)**\n{macro_status}\n"
        title = "📊 Laporan Karyawan Digital"
        footer = "DexScreener • Paper & Web3 Tracker • Bukan Saran Investasi"

    payload = {
        "username": "Panongani (DJIWA LP)",
        "embeds": [{
            "title": title,
            "description": desc[:4000],
            "color": embed_color,
            "footer": {"text": footer}
        }]
    }

    try:
        req = Request(
            webhook_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            }
        )
        with urlopen(req, timeout=15) as response:
            if response.status not in (200, 204):
                raise Exception("HTTP Error")
        print("Discord notification sent.")
    except Exception as exc:
        print(f"WARNING: Discord failed: {exc}")
