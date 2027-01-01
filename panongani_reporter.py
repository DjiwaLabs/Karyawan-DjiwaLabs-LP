# panongani_reporter.py - Karyawan 4: Laporan & Discord (Panongani)
# Versi: migrasi lapisan Devnet (label + info devnet, aditif)

import csv, json, os
from pathlib import Path
from urllib.request import Request, urlopen
from datetime import datetime, timezone
from raja_executor import position_value, number, iso_now

REPORT_DIR = Path("reports")

# --- LAPISAN DEVNET (ADITIF) ---
def devnet_live_enabled():
    return os.getenv("DEVNET_LIVE", "false").lower() == "true"

DEVNET_POOL_ID = os.getenv("DEVNET_POOL_ID", "3KBZiL2g8C7tiJ32hTv5v3KM7aK9htpqTw4cTXz1HvPt")

def write_reports(pairs, state, discovery_errors, pair_errors, token_count):
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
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
        "generated_at": iso_now(), "tokens_checked": token_count, "pairs_seen": len(pairs),
        "open_positions": len(state["positions"]), "cash_usd": round(cash, 2),
        "equity_usd": round(equity, 2), "total_pnl_usd": round(pnl, 2),
        "devnet_live": devnet_live_enabled(),
        "devnet_pool_id": DEVNET_POOL_ID,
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
    pnl = summary["total_pnl_usd"]
    saldo_devnet = summary.get("saldo_devnet", 0.0)
    macro_status = summary.get("macro_status", "Status makro tidak diketahui.")
    is_devnet_live = summary.get("devnet_live", devnet_live_enabled())

    embed_color = 3447003
    if pnl < 0 or "BAHAYA" in macro_status:
        embed_color = 15158332

    mode_label = "🟢 DEVNET LIVE" if is_devnet_live else "📄 PAPER (ARSIP)"

    desc = f"**{mode_label}**\n"
    desc += (
        f"**📝 SIMULASI KERTAS (PAPER)**\n"
        f"Total Ekuitas: {usd(summary['equity_usd'])}\n"
        f"P/L Total: {'+' if pnl >= 0 else ''}{usd(pnl)}\n"
        f"Saldo Kas: {usd(summary['cash_usd'])}\n"
        f"Posisi Terbuka: {summary['open_positions']} / 5\n\n"
    )
    
    desc += (
        f"**🌐 DOMPET WEB3 (DEVNET)**\n"
        f"Saldo Web3: {saldo_devnet:.4f} SOL\n"
        f"Pool Devnet: `{summary.get('devnet_pool_id', DEVNET_POOL_ID)}`\n"
        f"Mode Eksekusi: {'LIVE (execute)' if os.getenv('DEVNET_SWAP_MODE', 'dry-run') == 'execute' else 'DRY-RUN (simulasi tx)'}\n\n"
    )
    
    desc += (
        f"**🛡️ STATUS PASAR (MACRO)**\n"
        f"{macro_status}\n\n"
    )

    recent_events = state.get("events", [])[-5:]
    if recent_events:
        desc += "**⚔️ Aksi Terakhir Raja:**\n"
        for ev in reversed(recent_events):
            etype = ev.get("type", "")
            msg = ev.get("message", "")
            if etype == "LP_OPEN":
                desc += f"🟢 {msg}\n"
            elif etype == "LP_CLOSE":
                pnl_trade = ev.get("pnl_usd", 0)
                desc += f"🔴 {msg} (PnL: {'+' if pnl_trade >= 0 else ''}{usd(pnl_trade)})\n"
            elif etype == "MACRO_GUARD":
                desc += f"⚠️ {msg}\n"
            elif etype in ("DEVNET_OPEN_OK", "DEVNET_CLOSE_OK"):
                desc += f"🌐✅ {msg}\n"
            elif etype in ("DEVNET_GUARD_BLOCK", "DEVNET_ERROR"):
                desc += f"🌐⛔ {msg}\n"
        desc += "\n"
    
    if state["positions"]:
        desc += "**📊 Detail Posisi (Simulasi):**\n"
        for pos in state["positions"].values():
            val = position_value(pos, number(pos.get("last_price_usd"), 0)) + number(pos.get("estimated_fees_usd"), 0)
            roi = ((val / number(pos.get("invested_usd"), 1)) - 1) * 100
            warning = " ⚠️" if roi < -20 else ""
            desc += f"• {pos['symbol']} ({pos['chain']}): {roi:+.1f}% | {usd(val)}{warning}\n"
            
    payload = {
        "username": "Panongani (DJIWA LP)",
        "embeds": [{
            "title": "📊 Laporan Karyawan Digital",
            "description": desc[:4000],
            "color": embed_color,
            "footer": {"text": "DexScreener • Paper & Web3 Tracker • Bukan Saran Investasi"}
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
