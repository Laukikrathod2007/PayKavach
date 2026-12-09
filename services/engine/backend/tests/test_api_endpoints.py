"""Live HTTP smoke test for the consolidated ecosystem FastAPI app.
"""
from __future__ import annotations

import pytest
from starlette.testclient import TestClient

from main import app


@pytest.fixture
def client():
    return TestClient(app)


def test_api_reset_and_seed(client):
    res = client.post("/api/ecosystem/reset-and-seed")
    assert res.status_code == 200
    assert res.json()["success"] is True


def test_api_login(client):
    # Valid credentials
    res_ok = client.post("/api/ecosystem/auth/login", json={"username": "android1", "password": "1234"})
    assert res_ok.status_code == 200
    data = res_ok.json()
    assert data["success"] is True
    assert data["user"]["name"] == "Aarav Sharma"
    assert data["user"]["account_id"] == "acc_aarav_sbi"
    assert data["user"]["role"] == "CITIZEN"

    # Invalid credentials
    res_bad = client.post("/api/ecosystem/auth/login", json={"username": "wrong", "password": "000"})
    assert res_bad.status_code == 401


def test_api_login_analyst_role(client):
    res = client.post("/api/ecosystem/auth/login", json={"username": "analyst", "password": "soc123"})
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["user"]["role"] == "ANALYST"


def test_api_check_balance(client):
    # Correct PIN
    res_ok = client.post("/api/ecosystem/upi/check-balance", json={"account_id": "acc_aarav_sbi", "pin": "1234"})
    assert res_ok.status_code == 200
    assert res_ok.json()["success"] is True
    assert "balance_formatted" in res_ok.json()

    # Wrong PIN
    res_bad = client.post("/api/ecosystem/upi/check-balance", json={"account_id": "acc_aarav_sbi", "pin": "9999"})
    assert res_bad.status_code == 403


def test_api_list_accounts(client):
    res = client.get("/api/ecosystem/accounts")
    assert res.status_code == 200
    accounts = res.json()
    assert len(accounts) >= 5
    acc_ids = {a["account_id"] for a in accounts}
    assert "acc_aarav_sbi" in acc_ids
    assert "acc_suresh_sbi" in acc_ids


def test_api_val_add_and_pay(client):
    # 1. ValAdd
    val_res = client.post(
        "/api/ecosystem/upi/val-add",
        json={
            "psp_id": "gpay",
            "payer_id": "cust_aarav",
            "payer_account_id": "acc_aarav_sbi",
            "payee_vpa": "grocer.local@oksbi",
        },
    )
    assert val_res.status_code == 200
    val_data = val_res.json()
    assert val_data["success"] is True
    assert val_data["risk"]["risk_zone"] == "ALLOW"
    txn_id = val_data["txn_id"]
    trace_id = val_data["trace_id"]

    # 2. Pay
    pay_res = client.post(
        "/api/ecosystem/upi/pay",
        json={
            "trace_id": trace_id,
            "txn_id": txn_id,
            "amount_rupees": 250.0,
            "user_acknowledged": True,
            "pin": "1234",
        },
    )
    assert pay_res.status_code == 200
    pay_data = pay_res.json()
    assert pay_data["status"] == "COMPLETED"

    # 3. Fetch Traces
    trace_res = client.get(f"/api/ecosystem/traces/{trace_id}")
    assert trace_res.status_code == 200
    events = trace_res.json()
    assert len(events) >= 6


def test_api_scenarios_run(client):
    for name in ["green", "yellow", "orange", "red", "blue"]:
        res = client.get(f"/api/ecosystem/scenarios/run/{name}")
        assert res.status_code == 200
        data = res.json()
        assert data["scenario"] == name.upper()


def test_api_audit_verify(client):
    res = client.get("/api/ecosystem/audit/verify")
    assert res.status_code == 200
    assert res.json()["valid"] is True


def test_api_known_beneficiary_check(client):
    # grocer.local@oksbi has real AppLocalHistory + a SavedBeneficiary row for
    # cust_aarav in seed.py -- a genuinely known recipient.
    known_res = client.get("/api/ecosystem/payer/cust_aarav/known-beneficiary/grocer.local@oksbi")
    assert known_res.status_code == 200
    assert known_res.json()["known"] is True

    # A VPA cust_aarav has never transacted with should come back unknown.
    unknown_res = client.get("/api/ecosystem/payer/cust_aarav/known-beneficiary/never.paid@upi")
    assert unknown_res.status_code == 200
    assert unknown_res.json()["known"] is False


def test_api_registry_graph_reflects_real_accounts(client):
    res = client.get("/api/ecosystem/registry/graph")
    assert res.status_code == 200
    data = res.json()
    # 5 curated scenario identities + ~100 bulk synthetic accounts (seed_bulk.py)
    assert len(data["nodes"]) >= 100
    node_ids = {n["id"] for n in data["nodes"]}
    assert "acc_aarav_sbi" in node_ids
    assert "acc_mule_axis" in node_ids
    sample = next(n for n in data["nodes"] if n["id"] == "acc_mule_axis")
    assert sample["vpa"] == "mule.syndicate@axis"


def test_api_stream_events_emits_real_decision_on_scenario_run(client):
    # Registry graph carries the recent-event ring buffer, which is simpler
    # to assert on synchronously than consuming the live SSE stream in a test.
    before = len(client.get("/api/ecosystem/registry/graph").json()["recent_events"])

    res = client.get("/api/ecosystem/scenarios/run/red")
    assert res.status_code == 200

    after_data = client.get("/api/ecosystem/registry/graph").json()
    after_events = after_data["recent_events"]
    assert len(after_events) > before

    freeze_events = [e for e in after_events if e["node"]["risk_zone"] == "FREEZE"]
    assert freeze_events, "expected at least one FREEZE event from the mule scenario"
    latest = freeze_events[-1]
    assert latest["source"] == "DETERMINISTIC_ENGINE"
    assert any(s["triggered"] for s in latest["signals"])

def test_qr_parse_rejects_malformed_amount(client):
    for bad in ("abc", "nan", "inf", "-5"):
        res = client.post("/api/ecosystem/qr/parse", json={"raw_uri": f"upi://pay?pa=a@oksbi&pn=A&am={bad}"})
        assert res.status_code == 422, bad
        assert res.json()["detail"] == "INVALID_QR_AMOUNT"


def test_qr_parse_valid_amount(client):
    res = client.post("/api/ecosystem/qr/parse", json={"raw_uri": "upi://pay?pa=a@oksbi&pn=A&am=250.50"})
    assert res.status_code == 200
    assert res.json()["amount_rupees"] == 250.5


def test_money_endpoints_reject_negative_amounts(client):
    assert client.post('/api/ecosystem/upi/pay', json={'trace_id': 't', 'txn_id': 'x', 'amount_rupees': -5}).status_code == 422
    assert client.post('/api/ecosystem/cards/checkout', json={'amount_rupees': -1}).status_code == 422
    nb = {'beneficiary_account_id': 'acc_x', 'amount_rupees': -1}
    assert client.post('/api/ecosystem/netbanking/transfer', json=nb).status_code == 422


def test_wrong_pin_is_rejected(client):
    res = client.post('/api/ecosystem/upi/check-balance', json={'account_id': 'acc_aarav_sbi', 'pin': '0000'})
    assert res.status_code == 403
    assert res.json()['detail'] == 'INCORRECT_UPI_PIN'


def test_login_failure_does_not_reveal_credentials(client):
    res = client.post('/api/ecosystem/auth/login', json={'username': 'android1', 'password': 'nope'})
    assert res.status_code == 401
    assert '1234' not in res.text and 'soc123' not in res.text

def test_cors_rejects_unlisted_origin(client):
    res = client.options(
        '/healthz', headers={'Origin': 'http://evil.example', 'Access-Control-Request-Method': 'GET'}
    )
    assert 'access-control-allow-origin' not in res.headers


def test_cors_allows_local_dev_origin(client):
    res = client.options(
        '/healthz', headers={'Origin': 'http://localhost:5173', 'Access-Control-Request-Method': 'GET'}
    )
    assert res.headers.get('access-control-allow-origin') == 'http://localhost:5173'


def test_admin_endpoints_open_when_no_token_configured(client, monkeypatch):
    monkeypatch.delenv('PAYKAVACH_ADMIN_TOKEN', raising=False)
    assert client.post('/api/ecosystem/system/reset').status_code == 200


def test_admin_endpoints_require_token_when_configured(client, monkeypatch):
    monkeypatch.setenv('PAYKAVACH_ADMIN_TOKEN', 's3cret')
    body = {'target_ref': 'someone@oksbi'}
    for path in ('/api/ecosystem/reset-and-seed', '/api/ecosystem/system/reset'):
        assert client.post(path).status_code == 401
    assert client.post('/api/ecosystem/npci/kill-switch', json=body).status_code == 401
    assert client.post('/api/ecosystem/kill-switch', json=body, headers={'X-Admin-Token': 'wrong'}).status_code == 401
    assert client.post('/api/ecosystem/system/reset', headers={'X-Admin-Token': 's3cret'}).status_code == 200
