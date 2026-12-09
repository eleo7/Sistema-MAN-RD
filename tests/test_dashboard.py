import json
from io import BytesIO
from PIL import Image
from hashlib import sha256
from unittest.mock import patch
import pytest
from app import app
from dashboard import REGIONS, validate_dashboard, extraction_signer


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
        assert client.post('/api/mural/dashboard', json=payload(), headers={'X-Mural-Token': 'edit'}).status_code == 422
        proof = extraction_signer().dumps({'dashboard': payload(), 'image_hash': sha256(b'original').hexdigest()})
        assert client.post('/api/mural/dashboard', json={'proof': proof, 'image': 'changed'}, headers={'X-Mural-Token': 'edit'}).status_code == 422
        assert client.post('/api/mural/dashboard', json={'proof': proof, 'image': 'original', 'rows': []}, headers={'X-Mural-Token': 'edit'}).status_code == 201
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


def test_extract_and_publish(monkeypatch):
    monkeypatch.setenv('MURAL_ADMIN_TOKEN', 'edit')
    client = app.test_client()
    headers = {'X-Mural-Token': 'edit'}
    def upload():
        buffer = BytesIO()
        Image.new('RGB', (800, 500), 'white').save(buffer, format='PNG')
        buffer.seek(0)
        return {'image': (buffer, 'print.png')}
    with patch('dashboard.read_print', return_value=payload()) as reader, patch('dashboard.database') as db:
        assert client.post('/api/mural/dashboard/extract', data=upload()).status_code == 401
        reader.assert_not_called()
        result = client.post('/api/mural/dashboard/extract', data=upload(), headers=headers)
        assert result.status_code == 200
        db.assert_not_called()
        body = result.json
        assert body['dashboard'] == payload()
        assert body['image'].startswith('data:image/jpeg;base64,')
        assert client.post('/api/mural/dashboard', json=body, headers=headers).status_code == 201
        assert db.call_args.args[2]['image'] == body['image']
        db.reset_mock()
        body['proof'] += 'tampered'
        assert client.post('/api/mural/dashboard', json=body, headers=headers).status_code == 422
        db.assert_not_called()
        reader.side_effect = ValueError('Imagem ilegível')
        assert client.post('/api/mural/dashboard/extract', data=upload(), headers=headers).status_code == 422
        db.assert_not_called()
        reader.reset_mock()
        assert client.post('/api/mural/dashboard/extract', data={'image': (BytesIO(b'bad'), 'bad.png')}, headers=headers).status_code == 422
        reader.assert_not_called()


def test_missing_reader_config(monkeypatch):
    from dashboard import read_print
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    with pytest.raises(RuntimeError, match='OPENAI_API_KEY'):
        read_print('image')


def test_reader_rejects_incomplete_or_invalid_output(monkeypatch):
    from dashboard import read_print
    from unittest.mock import MagicMock
    monkeypatch.setenv('OPENAI_API_KEY', 'test-only')
    response = MagicMock()
    response.__enter__.return_value = response
    with patch('dashboard.urlopen', return_value=response):
        for extracted in [{'readable': False, 'rows': []}, {'readable': True, 'rows': []}]:
            response.read.return_value = json.dumps({'choices': [{'message': {'content': json.dumps(extracted)}}]}).encode()
            with pytest.raises(ValueError):
                read_print('data:image/jpeg;base64,test')
        response.read.return_value = json.dumps({'choices': [{'message': {'content': json.dumps({'readable': True, 'rows': payload()['rows']})}}]}).encode()
        assert read_print('data:image/jpeg;base64,test')['rows'] == payload()['rows']


def test_expired_extraction_does_not_publish(monkeypatch):
    monkeypatch.setenv('MURAL_ADMIN_TOKEN', 'edit')
    with patch('itsdangerous.timed.TimestampSigner.get_timestamp', return_value=1):
        proof = extraction_signer().dumps({'dashboard': payload(), 'image_hash': sha256(b'image').hexdigest()})
    with patch('dashboard.database') as db:
        result = app.test_client().post('/api/mural/dashboard', json={'proof': proof, 'image': 'image'}, headers={'X-Mural-Token': 'edit'})
        assert result.status_code == 422
        db.assert_not_called()
