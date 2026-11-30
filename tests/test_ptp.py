from app import app


def test_calendar_without_database(monkeypatch):
    monkeypatch.setenv('VERCEL', '1')
    monkeypatch.delenv('DATABASE_URL', raising=False)
    client = app.test_client()
    assert '/cronograma-ptp' in client.get('/').text
    page = client.get('/cronograma-ptp')
    assert page.status_code == 200
    assert 'Salvo neste navegador' in page.text
    assert 'Exportar backup' in page.text
    assert 'DATABASE_URL' not in page.text
    assert client.get('/api/ptp?month=2026-11').status_code == 404
