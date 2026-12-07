import json
from io import BytesIO
from unittest.mock import patch

import pytest
from PIL import Image
import base64
from app import app
import mural


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv('MURAL_ADMIN_TOKEN', 'test-edit-token')
    return app.test_client()


def test_requires_editor_token(client):
    with patch.object(mural, 'database') as db:
        assert client.post('/api/mural', json={'title': 'Teste'}).status_code == 401
        assert client.delete('/api/mural/00000000-0000-0000-0000-000000000000').status_code == 401
        db.assert_not_called()


def test_missing_configuration_is_explicit(client, monkeypatch):
    monkeypatch.delenv('SUPABASE_URL', raising=False)
    monkeypatch.delenv('SUPABASE_SERVICE_ROLE_KEY', raising=False)
    response = client.get('/api/mural')
    assert response.status_code == 503
    assert 'não configurado' in response.json['error']
    assert response.headers['Cache-Control'] == 'no-store'


def test_shared_posts_and_retry_deduplication(client):
    rows = {}
    def database(method, query='', body=None):
        if method == 'POST':
            rows.setdefault(body['id'], body)
        elif method == 'GET':
            return list(rows.values())
        elif method == 'DELETE':
            rows.pop(query.split('eq.')[1], None)
    with patch.object(mural, 'database', side_effect=database):
        headers = {'X-Mural-Token': 'test-edit-token'}
        post = {'title': 'Relatório', 'text': 'Compartilhado', 'link': 'https://example.com'}
        first = client.post('/api/mural', json=post, headers=headers)
        retry = client.post('/api/mural', json=post, headers=headers)
        assert first.status_code == retry.status_code == 201
        assert first.json['id'] == retry.json['id']
        other_browser = app.test_client()
        assert len(other_browser.get('/api/mural').json['posts']) == 1
        assert client.delete('/api/mural/' + first.json['id'], headers=headers).status_code == 204
        assert other_browser.get('/api/mural').json['posts'] == []


@pytest.mark.parametrize('post', [None, {'title': ''}, {'title': 'x', 'link': 'javascript:alert(1)'}, {'title': 'x', 'image': 'data:image/jpeg;base64,bad'}, {'title': 'x'*121}])
def test_invalid_posts(client, post):
    with patch.object(mural, 'database') as db:
        assert client.post('/api/mural', data=json.dumps(post), content_type='application/json', headers={'X-Mural-Token': 'test-edit-token'}).status_code == 422
        db.assert_not_called()


def test_image_validated_and_served(client):
    buffer = BytesIO()
    Image.new('RGB', (20, 20)).save(buffer, 'JPEG')
    image = 'data:image/jpeg;base64,' + base64.b64encode(buffer.getvalue()).decode()
    post = mural.validate({'title': 'Print', 'image': image})
    with patch.object(mural, 'database', return_value=[post]):
        response = client.get('/api/mural/' + post['id'] + '/image')
        assert response.mimetype == 'image/jpeg'
        assert response.data == buffer.getvalue()
