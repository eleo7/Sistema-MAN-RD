from app import app


def test_access_validation(monkeypatch):
    monkeypatch.setenv('MURAL_ADMIN_TOKEN','edit-token')
    client=app.test_client()
    assert client.post('/api/settings/access').status_code==401
    assert client.post('/api/settings/access',headers={'X-Mural-Token':'wrong'}).status_code==401
    response=client.post('/api/settings/access',headers={'X-Mural-Token':'edit-token'})
    assert response.status_code==200 and response.json=={'ok':True}
    assert response.headers['Cache-Control']=='no-store'
    assert b'edit-token' not in response.data


def test_settings_on_all_pages():
    client=app.test_client()
    for url in ['/','/oficio-amma','/cronograma-ptp']:
        page=client.get(url).text
        assert page.count('id="settings-dialog"')==1
        assert page.count('id="settings-open"')==1
        assert 'id="settings-theme"' in page
        assert 'id="settings-token"' in page
        assert 'id="ptp-token"' not in page
        assert 'id="mural-token"' not in page
        assert 'id="dashboard-token"' not in page


def test_shared_assets_have_same_release_version():
    import re
    from app import ASSET_VERSION
    client=app.test_client()
    for path in ['/','/cronograma-ptp','/oficio-amma']:
        page=client.get(path).text
        assets=re.findall(r'(?:src|href)="(/static/[^\"]+\.(?:js|css)[^\"]*)"',page)
        assert assets and all('?v='+ASSET_VERSION in url for url in assets)


def test_remembered_access_and_logout(monkeypatch):
    from unittest.mock import patch
    from mural import EDITOR_COOKIE
    monkeypatch.setenv('MURAL_ADMIN_TOKEN','remember-test-key')
    client=app.test_client()
    assert client.get('/api/settings/access').json=={'authorized':False}
    response=client.post('/api/settings/access',headers={'X-Mural-Token':'remember-test-key'})
    cookie=response.headers['Set-Cookie']
    assert 'HttpOnly' in cookie and 'SameSite=Strict' in cookie and 'Max-Age=2592000' in cookie
    assert 'remember-test-key' not in cookie
    assert client.get('/api/settings/access').json=={'authorized':True}
    with patch('mural.database') as database:
        assert client.post('/api/mural',json={'title':'Cookie autorizado'}).status_code==201
        database.assert_called_once()
    client.delete('/api/settings/access')
    assert client.get('/api/settings/access').json=={'authorized':False}
    assert client.get_cookie(EDITOR_COOKIE) is None
    assert client.post('/api/mural',json={'title':'Sem acesso'}).status_code==401


def test_expired_tampered_or_rotated_cookie(monkeypatch):
    from unittest.mock import patch
    from mural import EDITOR_COOKIE
    monkeypatch.setenv('MURAL_ADMIN_TOKEN','remember-test-key')
    client=app.test_client()
    with patch('itsdangerous.timed.TimestampSigner.get_timestamp',return_value=100):
        client.post('/api/settings/access',headers={'X-Mural-Token':'remember-test-key'})
    assert client.get('/api/settings/access').json=={'authorized':False}
    client.set_cookie(EDITOR_COOKIE,'tampered')
    assert client.get('/api/settings/access').json=={'authorized':False}
    client.post('/api/settings/access',headers={'X-Mural-Token':'remember-test-key'})
    monkeypatch.setenv('MURAL_ADMIN_TOKEN','new-key')
    assert client.get('/api/settings/access').json=={'authorized':False}


def test_secure_cookie_on_vercel(monkeypatch):
    monkeypatch.setenv('MURAL_ADMIN_TOKEN','remember-test-key')
    monkeypatch.setenv('VERCEL','1')
    response=app.test_client().post('/api/settings/access',headers={'X-Mural-Token':'remember-test-key'})
    assert 'Secure' in response.headers['Set-Cookie']
