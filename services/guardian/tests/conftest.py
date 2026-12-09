"""Test setup: make `guardian` importable and keep tests offline."""
import sys
from pathlib import Path

import pytest

SERVICES_DIR = Path(__file__).resolve().parents[2]
if str(SERVICES_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICES_DIR))

from guardian.config import settings  # noqa: E402


@pytest.fixture(autouse=True)
def offline_ecosystem(monkeypatch):
    """An empty URL disables the ecosystem lookup, so tests never wait on the network."""
    monkeypatch.setattr(settings, "ecosystem_api_url", "")
