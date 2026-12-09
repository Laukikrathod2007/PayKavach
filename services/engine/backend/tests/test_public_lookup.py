"""Edge cases for the citizen-facing public scam lookup, which the Guardian relies on."""
import pytest
from starlette.testclient import TestClient

from main import app


@pytest.fixture
def client():
    c = TestClient(app)
    assert c.post('/api/ecosystem/reset-and-seed').status_code == 200
    return c


def lookup(client, ref):
    res = client.get(f'/api/ecosystem/public/lookup/{ref}')
    assert res.status_code == 200
    return res.json()


def test_unknown_vpa_is_reported_unregistered_without_error(client):
    body = lookup(client, 'nobody.at.all@okaxis')
    assert body['account_type'] == 'UNREGISTERED'
    assert body['registry_flags'] == []


def test_known_seeded_vpa_resolves_to_a_registered_account(client):
    body = lookup(client, 'aarav@oksbi')
    assert body['account_type'] != 'UNREGISTERED'
    assert body['risk_level'] == 'SAFE'


def test_citizen_lookup_alias_matches_public_lookup(client):
    direct = lookup(client, 'aarav@oksbi')
    alias = client.get('/api/ecosystem/citizen/lookup', params={'q': 'aarav@oksbi'}).json()
    assert alias['risk_level'] == direct['risk_level']
    assert alias['resolved_name'] == direct['resolved_name']


def test_community_reports_raise_the_risk_level(client):
    target = 'aarav@oksbi'
    before = lookup(client, target)
    for i in range(5):
        res = client.post(
            '/api/ecosystem/community/report',
            json={'target_ref': target, 'reporter_identity_hash': f'reporter_{i}', 'reason_code': 'SCAM'},
        )
        assert res.status_code == 200
    after = lookup(client, target)
    assert before['risk_level'] == 'SAFE'
    assert after['risk_level'] in ('HIGH_RISK', 'CRITICAL_BLOCKED')
    assert after['community_reporters'] > before['community_reporters']


def test_duplicate_report_from_same_reporter_is_rejected(client):
    body = {'target_ref': 'dup@ybl', 'reporter_identity_hash': 'same', 'reason_code': 'SCAM'}
    assert client.post('/api/ecosystem/community/report', json=body).json()['success'] is True
    assert client.post('/api/ecosystem/community/report', json=body).json()['success'] is False
