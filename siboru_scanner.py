# siboru_scanner.py - Karyawan 1: Pencari Data (Siboru)
# Versi: baca DexScreener + sumber Devnet (Orca, Raydium, Meteora, Kinetic)

import os
import time
import json
from urllib.request import Request, urlopen
from config import MAX_DISCOVERY_TOKENS

BASE = "https://api.dexscreener.com"

# --- LAPISAN DEVNET (ADITIF) ---
def devnet_live_enabled():
    return os.getenv("DEVNET_LIVE", "false").lower() == "true"

DEVNET_SOURCES = {
    "orca_api": "https://api.orca.so/v2/solana",
    "orca_pool_id": os.getenv("DEVNET_POOL_ID", "3KBZiL2g8C7tiJ32hTv5v3KM7aK9htpqTw4cTXz1HvPt"),
    "raydium_api": "https://api-v3-devnet.raydium.io",
    "meteora_damm_devnet": "https://damm-api.devnet.meteora.ag",
    "kinetic_api": os.getenv("KINETIC_API_URL", "https://api.kinetic.trade"),
}

def get_json(url, timeout=20, retries=3):
    for attempt in range(retries):
        try:
            req = Request(url, headers={"User-Agent": "DJIWA-Siboru/1.0"})
            with urlopen(req, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except Exception:
            if attempt == retries - 1: raise
            time.sleep(2 ** attempt)

def api_list(path):
    data = get_json(BASE + path)
    return data if isinstance(data, list) else []

def discover_tokens():
    candidates, errors = [], []
    for endpoint in ("/token-profiles/latest/v1", "/token-boosts/latest/v1"):
        try: candidates.extend(api_list(endpoint))
        except Exception as exc: errors.append(f"{endpoint}: {exc}")

    seen, unique = set(), []
    for item in candidates:
        chain, address = str(item.get("chainId") or "").strip(), str(item.get("tokenAddress") or "").strip()
        key = (chain.lower(), address.lower())
        if chain and address and key not in seen:
            seen.add(key)
            unique.append({"chainId": chain, "tokenAddress": address})
    return unique[:MAX_DISCOVERY_TOKENS], errors

def fetch_token_pairs(chain, address):
    data = get_json(f"{BASE}/token-pairs/v1/{chain}/{address}")
    return data if isinstance(data, list) else []

def fetch_pair_by_address(chain, pair_address):
    data = get_json(f"{BASE}/latest/dex/pairs/{chain}/{pair_address}")
    pairs = data.get("pairs") or [] if isinstance(data, dict) else []
    return pairs[0] if pairs else None

# --- DEVNET SOURCES (READ-ONLY, RAW) ---
def scan_orca_devnet():
    """Ambil pool Orca devnet (API + fallback pool resmi)."""
    pairs, errors = [], []
    # Coba API Orca
    try:
        data = get_json(f"{DEVNET_SOURCES['orca_api']}/pools/search?q=SOL-USDC", timeout=15)
        pools = data.get("data", []) if isinstance(data, dict) else []
        for p in pools:
            pairs.append({
                "chainId": "solana",
                "dexId": "orca",
                "pairAddress": str(p.get("address") or p.get("poolAddress") or ""),
                "url": f"https://explorer.solana.com/address/{p.get('address')}?cluster=devnet",
                "baseToken": {"address": str(p.get("tokenA") or ""), "symbol": str(p.get("symbolA") or "UNKNOWN"), "name": str(p.get("nameA") or "Unknown")},
                "quoteToken": {"address": str(p.get("tokenB") or ""), "symbol": str(p.get("symbolB") or "USDC")},
                "priceUsd": p.get("price") or 0,
                "liquidity": {"usd": p.get("tvl") or 0},
                "volume": {"h24": p.get("volume24h") or 0},
                "txns": {"h24": {"buys": 0, "sells": 0}},
                "priceChange": {"h24": 0},
                "pairCreatedAt": 0,
                "devnet_ready": True,
            })
    except Exception as exc:
        errors.append(f"orca_api: {exc}")

    # Fallback: pool resmi Orca devnet (jika API tidak mengembalikan)
    if not pairs:
        pid = DEVNET_SOURCES["orca_pool_id"]
        pairs.append({
            "chainId": "solana",
            "dexId": "orca",
            "pairAddress": pid,
            "url": f"https://explorer.solana.com/address/{pid}?cluster=devnet",
            "baseToken": {"address": "So11111111111111111111111111111111111111112", "symbol": "SOL", "name": "Wrapped SOL"},
            "quoteToken": {"address": "BRjpCHtyQLNCo8ggqRUr8jtdAj5AjPYQaoqbvcZiHok1k", "symbol": "USDC"},
            "priceUsd": 0,
            "liquidity": {"usd": 0},
            "volume": {"h24": 0},
            "txns": {"h24": {"buys": 0, "sells": 0}},
            "priceChange": {"h24": 0},
            "pairCreatedAt": 0,
            "devnet_ready": True,
        })
    return pairs, errors

def scan_raydium_devnet():
    pairs, errors = [], []
    try:
        data = get_json(f"{DEVNET_SOURCES['raydium_api']}/pools/info/list?poolType=all&poolSortField=default&sortType=desc&pageSize=50&page=1", timeout=15)
        items = data.get("data", {}).get("data", []) if isinstance(data, dict) else []
        for p in items:
            pairs.append({
                "chainId": "solana",
                "dexId": "raydium",
                "pairAddress": str(p.get("id") or ""),
                "url": f"https://explorer.solana.com/address/{p.get('id')}?cluster=devnet",
                "baseToken": {"address": str((p.get("mintA") or {}).get("address") or ""), "symbol": str((p.get("mintA") or {}).get("symbol") or "UNKNOWN"), "name": str((p.get("mintA") or {}).get("name") or "Unknown")},
                "quoteToken": {"address": str((p.get("mintB") or {}).get("address") or ""), "symbol": str((p.get("mintB") or {}).get("symbol") or "USDC")},
                "priceUsd": p.get("price") or 0,
                "liquidity": {"usd": p.get("tvl") or 0},
                "volume": {"h24": p.get("day", {}).get("volume") or 0},
                "txns": {"h24": {"buys": 0, "sells": 0}},
                "priceChange": {"h24": 0},
                "pairCreatedAt": 0,
                "devnet_ready": True,
            })
    except Exception as exc:
        errors.append(f"raydium_devnet: {exc}")
    return pairs, errors

def scan_meteora_devnet():
    pairs, errors = [], []
    try:
        data = get_json(f"{DEVNET_SOURCES['meteora_damm_devnet']}/pools", timeout=15)
        items = data.get("data", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
        for p in items:
            pairs.append({
                "chainId": "solana",
                "dexId": "meteora",
                "pairAddress": str(p.get("address") or p.get("poolAddress") or ""),
                "url": f"https://explorer.solana.com/address/{p.get('address')}?cluster=devnet",
                "baseToken": {"address": str(p.get("mintA") or ""), "symbol": str(p.get("symbolA") or "UNKNOWN"), "name": str(p.get("nameA") or "Unknown")},
                "quoteToken": {"address": str(p.get("mintB") or ""), "symbol": str(p.get("symbolB") or "USDC")},
                "priceUsd": p.get("price") or 0,
                "liquidity": {"usd": p.get("tvl") or 0},
                "volume": {"h24": p.get("volume24h") or 0},
                "txns": {"h24": {"buys": 0, "sells": 0}},
                "priceChange": {"h24": 0},
                "pairCreatedAt": 0,
                "devnet_ready": True,
            })
    except Exception as exc:
        errors.append(f"meteora_devnet: {exc}")
    return pairs, errors

def scan_kinetic_devnet():
    pairs, errors = [], []
    try:
        data = get_json(f"{DEVNET_SOURCES['kinetic_api']}/v1/pools/cpmm", timeout=15)
        items = data.get("pools", data.get("data", [])) if isinstance(data, dict) else (data if isinstance(data, list) else [])
        for p in items:
            pairs.append({
                "chainId": "solana",
                "dexId": "kinetic",
                "pairAddress": str(p.get("address") or p.get("poolAddress") or ""),
                "url": f"https://explorer.solana.com/address/{p.get('address')}?cluster=devnet",
                "baseToken": {"address": str(p.get("mintA") or ""), "symbol": str(p.get("symbolA") or "UNKNOWN"), "name": str(p.get("nameA") or "Unknown")},
                "quoteToken": {"address": str(p.get("mintB") or ""), "symbol": str(p.get("symbolB") or "USDC")},
                "priceUsd": p.get("price") or 0,
                "liquidity": {"usd": p.get("tvl") or 0},
                "volume": {"h24": p.get("volume24h") or 0},
                "txns": {"h24": {"buys": 0, "sells": 0}},
                "priceChange": {"h24": 0},
                "pairCreatedAt": 0,
                "devnet_ready": True,
            })
    except Exception as exc:
        errors.append(f"kinetic_devnet: {exc}")
    return pairs, errors

def scan_market():
    tokens, discovery_errors = discover_tokens()
    all_pairs, pair_errors = [], []

    for token in tokens:
        try:
            for pair in fetch_token_pairs(token["chainId"], token["tokenAddress"]):
                all_pairs.append(pair)
        except Exception as exc:
            pair_errors.append(f'{token["chainId"]}/{token["tokenAddress"]}: {exc}')
        time.sleep(0.15)

    # Tambahan Devnet (jika DEVNET_LIVE=true)
    if devnet_live_enabled():
        for fn in (scan_orca_devnet, scan_raydium_devnet, scan_meteora_devnet, scan_kinetic_devnet):
            try:
                dp, de = fn()
                all_pairs.extend(dp)
                pair_errors.extend(de)
            except Exception as exc:
                pair_errors.append(f"devnet_source_error: {exc}")

    return all_pairs, discovery_errors, pair_errors, len(tokens)
