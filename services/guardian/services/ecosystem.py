"""Client for the PayKavach ecosystem risk engine (services/engine/backend).

The Guardian agents only see the payment request. The ecosystem engine holds the
simulated bank ledger, NPCI mapper, cybercrime registry flags and mule forensics,
so the recipient agent asks it about the payee before scoring.
"""
import logging
from typing import Optional
from urllib.parse import quote

import httpx

from ..config import settings

logger = logging.getLogger(__name__)


def lookup_recipient(ref: str, timeout: float = 1.5) -> Optional[dict]:
    """Return the ecosystem public-lookup verdict for a VPA, or None if unavailable."""
    base = (settings.ecosystem_api_url or "").rstrip("/")
    if not base or not ref:
        return None
    try:
        res = httpx.get(f"{base}/api/ecosystem/public/lookup/{quote(ref, safe='@.')}", timeout=timeout)
        if res.status_code == 200:
            return res.json()
        logger.warning("Ecosystem lookup for %s returned %s", ref, res.status_code)
    except httpx.HTTPError as e:
        logger.info("Ecosystem engine unreachable (%s); recipient agent uses local heuristics only", e)
    return None
