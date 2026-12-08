from app import app


def test_calendar_without_database(monkeypatch):
    monkeypatch.delenv('SUPABASE_URL', raising=False)
    monkeypatch.delenv('SUPABASE_SERVICE_ROLE_KEY', raising=False)
    client = app.test_client()
    assert '/cronograma-ptp' in client.get('/').text
    page = client.get('/cronograma-ptp')
    assert page.status_code == 200
    assert 'Sincronização do cronograma' in page.text
    assert 'Publicar serviços deste navegador' in page.text
    assert 'Baixar cópia dos dados locais' in page.text
    assert 'Exportar backup' in page.text
    response = client.get('/api/ptp')
    assert response.status_code == 503
    assert 'SUPABASE_URL' in response.json['error']
