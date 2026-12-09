from guardian.services import redis_client
from guardian.services.redis_client import SessionStore

from .test_orchestrator import GuardianOrchestrator, make_payment


def dossier(txn_id):
    return GuardianOrchestrator.evaluate(make_payment(transaction_id=txn_id))


def test_store_evicts_least_recently_used(monkeypatch):
    monkeypatch.setattr(redis_client, 'MAX_CACHED_DOSSIERS', 2)
    redis_client._memory_cache.clear()
    SessionStore.save_dossier(dossier('a'))
    SessionStore.save_dossier(dossier('b'))
    SessionStore.get_dossier('a')  # touch a, so b is now the oldest
    SessionStore.save_dossier(dossier('c'))
    assert SessionStore.get_dossier('b') is None
    assert SessionStore.get_dossier('a') is not None
    assert SessionStore.get_dossier('c') is not None


def test_update_decision_unknown_returns_false():
    assert SessionStore.update_decision('missing', 'ALLOW') is False
