"""Deepgram speech-to-text for the Voice Guardian.

The API key never leaves the server. Browsers get a short-lived JWT from
/v1/auth/grant and stream microphone audio straight to Deepgram's WebSocket;
recorded calls are transcribed here with the key.
Docs: https://developers.deepgram.com/guides/fundamentals/token-based-authentication
"""
import logging
from typing import Optional

import httpx

from ..config import settings

logger = logging.getLogger(__name__)

DEEPGRAM_API = "https://api.deepgram.com/v1"


def is_configured() -> bool:
    key = settings.deepgram_api_key or ""
    return bool(key) and not key.startswith(("your_", "dev_"))


def listen_params() -> dict:
    return {
        "model": settings.deepgram_model,
        "language": settings.deepgram_language,
        "smart_format": "true",
    }


async def create_temp_token(ttl_seconds: int = 30) -> dict:
    """Mint a temporary JWT (needs a key with Member role or higher)."""
    async with httpx.AsyncClient(timeout=10.0) as client:
        res = await client.post(
            f"{DEEPGRAM_API}/auth/grant",
            headers={"Authorization": f"Token {settings.deepgram_api_key}"},
            json={"ttl_seconds": ttl_seconds},
        )
    if res.status_code != 200:
        logger.error("Deepgram token grant failed: %s %s", res.status_code, res.text[:200])
        raise RuntimeError(f"Deepgram token grant failed ({res.status_code})")
    data = res.json()
    return {"access_token": data["access_token"], "expires_in": data.get("expires_in", ttl_seconds)}


async def transcribe(audio: bytes, content_type: Optional[str]) -> str:
    """Transcribe a recorded clip (e.g. a scam call) and return the transcript text."""
    async with httpx.AsyncClient(timeout=60.0) as client:
        res = await client.post(
            f"{DEEPGRAM_API}/listen",
            params=listen_params(),
            headers={
                "Authorization": f"Token {settings.deepgram_api_key}",
                "Content-Type": content_type or "application/octet-stream",
            },
            content=audio,
        )
    if res.status_code != 200:
        logger.error("Deepgram transcription failed: %s %s", res.status_code, res.text[:200])
        raise RuntimeError(f"Deepgram transcription failed ({res.status_code})")
    channels = res.json().get("results", {}).get("channels", [])
    if not channels or not channels[0].get("alternatives"):
        return ""
    return channels[0]["alternatives"][0].get("transcript", "")
