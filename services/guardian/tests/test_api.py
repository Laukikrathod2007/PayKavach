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
