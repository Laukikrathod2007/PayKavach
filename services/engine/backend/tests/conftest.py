"""Run the suite against a throwaway SQLite file.

Many tests call reset_db(), which drops every table. Without this, running the tests
wipes the developer's real services/engine/ecosystem.db, and two overlapping runs
fight over one file ('database is locked'). DATABASE_URL must be set before
ecosystem.config is imported, which is why it happens at conftest import time.
"""
import os
import shutil
import tempfile
from pathlib import Path

_TMP_DIR = Path(tempfile.mkdtemp(prefix='paykavach-test-'))
os.environ['DATABASE_URL'] = f"sqlite:///{(_TMP_DIR / 'ecosystem-test.db').as_posix()}"


def pytest_sessionfinish(session, exitstatus):
    try:
        from ecosystem.db import ENGINE

        ENGINE.dispose()
    finally:
        shutil.rmtree(_TMP_DIR, ignore_errors=True)

