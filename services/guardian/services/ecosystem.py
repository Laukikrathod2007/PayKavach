"""Client for the PayKavach ecosystem risk engine (services/engine/backend).

The Guardian agents only see the payment request. The ecosystem engine holds the
simulated bank ledger, NPCI mapper, cybercrime registry flags and mule forensics,
so the recipient agent asks it about the payee before scoring.
"""
import logging
import threading
import time
from typing import Dict, Optional, Tuple
from urllib.parse import quote

import httpx

from ..config import settings

logger = logging.getLogger(__name__)

# Short-lived cache so repeated analyses of the same payee (retries, the demo's
# scenario buttons) do not each pay the network round trip. Registry changes still
# show up within CACHE_TTL_SECONDS. Failed lookups are not cached.
CACHE_TTL_SECONDS = 30.0
CACHE_MAX_ENTRIES = 1000
_cache: Dict[str, Tuple[float, dict]] = {}
_cache_lock = threading.Lock()


def clear_cache() -> None:
    with _cache_lock:
        _cache.clear()


def _cached(ref: str) -> Optional[dict]:
    with _cache_lock:
        hit = _cache.get(ref)
        if hit and time.monotonic() - hit[0] < CACHE_TTL_SECONDS:
            return hit[1]
        _cache.pop(ref, None)
    return None


def _store(ref: str, value: dict) -> None:
    with _cache_lock:
        if len(_cache) >= CACHE_MAX_ENTRIES:
            _cache.pop(next(iter(_cache)))
        _cache[ref] = (time.monotonic(), value)


def lookup_recipient(ref: str, timeout: float = 1.5) -> Optional[dict]:
    """Return the ecosystem public-lookup verdict for a VPA, or None if unavailable."""
    base = (settings.ecosystem_api_url or "").rstrip("/")
    if not base or not ref:
        return None
    cached = _cached(ref)
    if cached is not None:
        return cached
    try:
        res = httpx.get(f"{base}/api/ecosystem/public/lookup/{quote(ref, safe='@.')}", timeout=timeout)
        if res.status_code == 200:
            data = res.json()
            _store(ref, data)
            return data
        logger.warning("Ecosystem lookup for %s returned %s", ref, res.status_code)
    except httpx.HTTPError as e:
        logger.info("Ecosystem engine unreachable (%s); recipient agent uses local heuristics only", e)
    return None
