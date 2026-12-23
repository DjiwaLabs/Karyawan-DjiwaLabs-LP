"""
DJIWA LABS - LOGGER AUDIT
Tidak pernah mencetak private key / secret.
"""

import os
import json
from datetime import datetime, timezone
from web3_devnet.devnet_config import LOG_DIR

def ensure_log_dir():
    os.makedirs(LOG_DIR, exist_ok=True)

def log_event(event: str, data: dict):
    ensure_log_dir()
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "event": event,
        "data": data,
    }
    for forbidden in ("private_key", "secret", "keypair_content"):
        entry["data"].pop(forbidden, None)

    path = os.path.join(LOG_DIR, "swap_audit.log")
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    return entry
