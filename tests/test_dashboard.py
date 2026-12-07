import json
from unittest.mock import patch
import pytest
from app import app
from dashboard import REGIONS, validate_dashboard


def payload():
    return {'reference': 'Dezembro 2026', 'rows': [{'region': code, 'completed': 96.7, 'efficiency': 89.8, 'adherence': 83.2, 'efficacy': 13.61} for code in REGIONS]}


def test_shared_dashboard(monkeypatch):
    monkeypatch.setenv('MURAL_ADMIN_TOKEN', 'edit')
    stored = []
    def database(method, query='', body=None):
        if method == 'POST':
            stored[:] = [{**body, 'created_at': '2026-12-07T12:00:00Z'}]
        return stored
    client = app.test_client()
    with patch('dashboard.database', side_effect=database):
        assert client.get('/api/mural/dashboard').json['dashboard'] is None
        assert client.post('/api/mural/dashboard', json=payload()).status_code == 401
        assert client.post('/api/mural/dashboard', json=payload(), headers={'X-Mural-Token': 'edit'}).status_code == 201
        result = app.test_client().get('/api/mural/dashboard')
        assert result.json['dashboard'] == payload()
        assert result.headers['Cache-Control'] == 'no-store'
        assert len(stored[0]['text']) < 3000


@pytest.mark.parametrize('value', [-1, 101, float('nan'), float('inf'), True, 'abc', None])
def test_invalid_values(value):
    data = payload()
    data['rows'][0]['completed'] = value
    with pytest.raises(ValueError):
        validate_dashboard(data)


def test_missing_or_duplicate_region():
    data = payload()
    data['rows'][1]['region'] = 'GYN'
    with pytest.raises(ValueError):
        validate_dashboard(data)
