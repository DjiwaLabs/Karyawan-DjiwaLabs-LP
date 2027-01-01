# parhata_validator.py - Karyawan 2: Validasi Syarat & Anti-Scam (Parhata)
# Versi: migrasi lapisan Devnet (aditif, default paper tetap aman)

import os
from datetime import datetime, timezone
from config import (
    ALLOWED_QUOTE_TOKENS, MIN_LIQUIDITY_USD, MIN_VOLUME_24H_USD,
    MIN_TXNS_24H, MIN_POOL_AGE_HOURS, MAX_POOL_AGE_DAYS
)

# --- LAPISAN DEVNET (ADITIF) ---
def devnet_live_enabled():
    return os.getenv("DEVNET_LIVE", "false").lower() == "true"

DEVNET_POOL_ID = os.getenv("DEVNET_POOL_ID", "3KBZiL2g8C7tiJ32hTv5v3KM7aK9htpqTw4cTXz1HvPt")
DEVNET_CHAIN = os.getenv("DEVNET_CHAIN", "solana")
DEVNET_TOKEN_SYMBOL = os.getenv("DEVNET_TOKEN_SYMBOL", "DEVNET_TOKENB")

def now_utc(): return datetime.now(timezone.utc)
def number(value, default=0.0):
    try: return float(value) if value is not None and value != "" else default
    except (TypeError, ValueError): return default

def pair_metrics(pair):
    volume = pair.get("volume") or {}
    txns = pair.get("txns") or {}
    h24_txns = txns.get("h24") or {}
    liquidity = pair.get("liquidity") or {}
    price_change = pair.get("priceChange") or {}
    base, quote = pair.get("baseToken") or {}, pair.get("quoteToken") or {}
    created_ms = number(pair.get("pairCreatedAt"), 0)
    
    age_hours = max(0.0, (now_utc().timestamp() * 1000 - created_ms) / 3_600_000) if created_ms > 0 else None
    buys, sells = int(number(h24_txns.get("buys"), 0)), int(number(h24_txns.get("sells"), 0))
    
    return {
        "chain": str(pair.get("chainId") or ""), "dex": str(pair.get("dexId") or ""),
        "pair_address": str(pair.get("pairAddress") or ""), "pair_url": str(pair.get("url") or ""),
        "token_address": str(base.get("address") or ""), 
        "name": str(base.get("name") or "Unknown"),
        "symbol": str(base.get("symbol") or "UNKNOWN"),
        "quote_symbol": str(quote.get("symbol") or "").upper(),
        "price_usd": number(pair.get("priceUsd"), 0), "liquidity_usd": number(liquidity.get("usd"), 0),
        "volume_24h_usd": number(volume.get("h24"), 0), "buys_24h": buys, "sells_24h": sells,
        "txns_24h": buys + sells, "price_change_24h_pct": number(price_change.get("h24"), 0),
        "age_hours": age_hours, "pair_created_at_ms": int(created_ms) if created_ms > 0 else 0,
        # bawa penanda devnet dari Siboru (jika ada)
        "devnet_ready": bool(pair.get("devnet_ready", False)),
        "devnet_pool_id": pair.get("devnet_pool_id"),
        "devnet_chain": pair.get("devnet_chain"),
        "devnet_symbol": pair.get("devnet_symbol"),
    }

def is_eligible(m):
    if not m["pair_address"] or m["price_usd"] <= 0: return False
    if m["quote_symbol"] not in ALLOWED_QUOTE_TOKENS: return False 
    if m["liquidity_usd"] < MIN_LIQUIDITY_USD or m["volume_24h_usd"] < MIN_VOLUME_24H_USD: return False
    if m["txns_24h"] < MIN_TXNS_24H: return False
    if m["age_hours"] is None or m["age_hours"] < MIN_POOL_AGE_HOURS or m["age_hours"] > MAX_POOL_AGE_DAYS * 24: return False
    if m["price_change_24h_pct"] < -40 or m["price_change_24h_pct"] > 200: return False 
    return True

def score_pair(m):
    vol_liq_ratio = m["volume_24h_usd"] / max(m["liquidity_usd"], 1)
    txn_balance = min(m["buys_24h"], m["sells_24h"]) / max(m["txns_24h"], 1)
    age_bonus = min((m["age_hours"] or 0) / (24 * 7), 1.0) 
    return round(40 * min(vol_liq_ratio, 2.0) + 40 * txn_balance + 20 * age_bonus, 2)

def is_devnet_candidate(m):
    """
    Kandidat devnet: eligible di paper DAN cocok dengan venue devnet (chain/pool/symbol).
    Penanda ini aditif; tidak mengubah eligible paper.
    """
    if not m.get("eligible"):
        return False
    if not devnet_live_enabled():
        return False

    chain = str(m.get("chain") or "").lower()
    pair_addr = str(m.get("pair_address") or "")
    symbol = str(m.get("symbol") or "").upper()
    devnet_ready = bool(m.get("devnet_ready", False))

    return (
        devnet_ready
        or (chain == DEVNET_CHAIN and (pair_addr == DEVNET_POOL_ID or symbol == DEVNET_TOKEN_SYMBOL))
    )

def process_and_validate(raw_pairs):
    valid_pairs = []
    for pair in raw_pairs:
        m = pair_metrics(pair)
        if m["chain"] and m["pair_address"]:
            m["eligible"] = is_eligible(m)
            m["score"] = score_pair(m)
            m["devnet_candidate"] = is_devnet_candidate(m)
            valid_pairs.append(m)
    return valid_pairs
