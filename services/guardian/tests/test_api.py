import pytest
from fastapi.testclient import TestClient

from guardian.main import app


@pytest.fixture
def client():
    return TestClient(app)


def payload(**overrides):
    data = {"transaction_id": "api-1", "amount": 500, "recipient_id": "friend@okaxis", "recipient_name": "Friend"}
    data.update(overrides)
    return data


def test_analyze_returns_dossier(client):
    res = client.post("/analyze", json=payload())
    assert res.status_code == 200
    assert res.json()["transaction_id"] == "api-1"


@pytest.mark.parametrize("amount", [0, -100])
def test_analyze_rejects_non_positive_amount(client, amount):
    assert client.post("/analyze", json=payload(amount=amount)).status_code == 422


def test_analyze_rejects_oversized_note(client):
    assert client.post("/analyze", json=payload(payment_note="x" * 501)).status_code == 422


def test_analyze_rejects_empty_transaction_id(client):
    assert client.post("/analyze", json=payload(transaction_id="")).status_code == 422

def test_decision_records_valid_action(client):
    client.post('/analyze', json=payload(transaction_id='dec-1'))
    res = client.post('/decision/dec-1', json={'action': 'BLOCK', 'reason': 'looks like a scam'})
    assert res.status_code == 200
    assert res.json()['action'] == 'BLOCK'


def test_decision_rejects_unknown_action(client):
    client.post('/analyze', json=payload(transaction_id='dec-2'))
    assert client.post('/decision/dec-2', json={'action': 'HACK'}).status_code == 422


def test_decision_unknown_transaction_is_404(client):
    assert client.post('/decision/does-not-exist', json={'action': 'ALLOW'}).status_code == 404

def test_recorded_decision_is_returned_with_dossier(client):
    client.post('/analyze', json=payload(transaction_id='dec-3'))
    client.post('/decision/dec-3', json={'action': 'BLOCK', 'reason': 'called my bank'})
    body = client.get('/dossier/dec-3').json()
    assert body['final_action'] == 'BLOCK'
    assert body['resolution_note'] == 'called my bank'

def test_internal_errors_do_not_leak_details(client, monkeypatch):
    from guardian.main import GuardianOrchestrator

    def boom(_payment):
        raise RuntimeError('secret-db-password')

    monkeypatch.setattr(GuardianOrchestrator, 'evaluate', staticmethod(boom))
    res = client.post('/analyze', json=payload(transaction_id='err-1'))
    assert res.status_code == 500
    assert 'secret-db-password' not in res.text


@pytest.mark.parametrize("phone", ["12345", "+0123456789", "1900-PREMIUM", "+91 98200 11223"])
def test_call_rejects_non_e164_phone(client, phone):
    client.post("/analyze", json=payload(transaction_id="call-1"))
    assert client.post("/aria/call", json={"transaction_id": "call-1", "phone_number": phone}).status_code == 422


def test_call_accepts_e164_phone(client):
    client.post("/analyze", json=payload(transaction_id="call-2"))
    res = client.post("/aria/call", json={"transaction_id": "call-2", "phone_number": "+919820011223"})
    assert res.status_code == 200
    assert res.json()["phone_number"] == "+919820011223"


def test_health_handles_unset_keys(client, monkeypatch):
    from guardian.config import settings

    monkeypatch.setattr(settings, "vapi_api_key", None)
    monkeypatch.setattr(settings, "trugen_api_key", "")
    body = client.get("/health").json()
    assert body["vapi_configured"] is False
    assert body["trugen_configured"] is False


def test_voice_ask_rejects_oversized_question(client):
    assert client.post("/voice/ask", json={"question": "x" * 1001}).status_code == 422
    assert client.post("/voice/ask", json={"question": "why?"}).status_code == 200


def test_transcribe_rejects_oversized_declared_length(client, monkeypatch):
    from guardian.main import deepgram

    monkeypatch.setattr(deepgram, "is_configured", lambda: True)
    res = client.post("/voice/transcribe", content=b"x", headers={"content-length": str(26 * 1024 * 1024)})
    assert res.status_code == 413
