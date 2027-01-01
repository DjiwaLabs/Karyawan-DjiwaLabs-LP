# siboru_scanner.py - Karyawan 1: Pencari Data (Siboru)
# Versi: migrasi lapisan Devnet (aditif, default paper tetap aman)

import os
import time
from urllib.request import Request, urlopen
import json
from config import MAX_DISCOVERY_TOKENS

BASE = "https://api.dexscreener.com"

# --- LAPISAN DEVNET (ADITIF) ---
def devnet_live_enabled():
    return os.getenv("DEVNET_LIVE", "false").lower() == "true"

# Venue devnet yang didukung saat ini: Orca Whirlpool SOL/tokenB
DEVNET_POOL_ID = os.getenv("DEVNET_POOL_ID", "3KBZiL2g8C7tiJ32hTv5v3KM7aK9htpqTw4cTXz1HvPt")
DEVNET_CHAIN = "solana"
DEVNET_TOKEN_SYMBOL = "DEVNET_TOKENB"

def mark_devnet_candidate(pair):
    """
    Tandai pair jika cocok dengan kandidat devnet (chain solana + pair Orca devnet).
    Tidak mengubah data asli; hanya menambah field devnet_*.
    """
    if not isinstance(pair, dict):
        return pair

    chain = str(pair.get("chainId") or "").lower()
    pair_addr = str(pair.get("pairAddress") or "")
    base_symbol = str(((pair.get("baseToken") or {}).get("symbol")) or "").upper()

    is_devnet_chain = (chain == DEVNET_CHAIN)
    is_devnet_pool = (pair_addr == DEVNET_POOL_ID)
    is_devnet_symbol = (base_symbol == DEVNET_TOKEN_SYMBOL)

    pair["devnet_ready"] = bool(is_devnet_chain and (is_devnet_pool or is_devnet_symbol))
    pair["devnet_pool_id"] = DEVNET_POOL_ID
    pair["devnet_chain"] = DEVNET_CHAIN
    pair["devnet_symbol"] = DEVNET_TOKEN_SYMBOL
    return pair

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

def scan_market():
    tokens, discovery_errors = discover_tokens()
    all_pairs, pair_errors = [], []
    
    for token in tokens:
        try:
            for pair in fetch_token_pairs(token["chainId"], token["tokenAddress"]):
                if devnet_live_enabled():
                    pair = mark_devnet_candidate(pair)
                all_pairs.append(pair)
        except Exception as exc:
            pair_errors.append(f'{token["chainId"]}/{token["tokenAddress"]}: {exc}')
        time.sleep(0.15)
        
    return all_pairs, discovery_errors, pair_errors, len(tokens)
