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
