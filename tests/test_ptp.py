import pytest
from app import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    monkeypatch.delenv('VERCEL', raising=False)
    app.config.update(TESTING=True, PTP_SQLITE_PATH=str(tmp_path / 'ptp.db'))
    with app.test_client() as client:
        yield client
    app.config.pop('PTP_SQLITE_PATH', None)


def event(**updates):
    return dict(day='2026-11-30', team='RD 01', substation='SE Goiânia', team_type='Linha viva', service='Inspecionar o alimentador', priority='alta', review='pendente', notes='', **updates)


def test_navigation(client):
    assert '/cronograma-ptp' in client.get('/').text
    page=client.get('/cronograma-ptp')
    assert page.status_code == 200
    assert 'Cronograma PTP' in page.text
    assert 'Validação de coerência' in page.text


def test_lifecycle_and_month_isolation(client):
    data=event()
    assert client.post('/api/ptp/validate',json=data).status_code == 200
    saved=client.post('/api/ptp',json=data)
    assert saved.status_code == 201
    saved=saved.json['event']
    assert len(client.get('/api/ptp?month=2026-11').json['events']) == 1
    assert client.get('/api/ptp?month=2026-12').json['events'] == []
    saved['day']='2026-12-01'
    saved['review']='coerente'
    result=client.put('/api/ptp/'+saved['id'],json=saved)
    assert result.status_code == 200
    assert result.json['event']['version'] == 2
    assert client.put('/api/ptp/'+saved['id'],json=saved).status_code == 409
    assert client.delete('/api/ptp/'+saved['id'],json={'version':1}).status_code == 409
    assert client.delete('/api/ptp/'+saved['id'],json={'version':2}).status_code == 204
    assert client.get('/api/ptp?month=2026-12').json['events'] == []


def test_conflict_normalizes_team_and_allows_other_dates(client):
    assert client.post('/api/ptp',json=event()).status_code == 201
    data=event();data['team']=' rd   01 '
    assert client.post('/api/ptp',json=data).status_code == 409
    assert client.post('/api/ptp/validate',json=data).status_code == 409
    data['day']='2026-12-01'
    assert client.post('/api/ptp',json=data).status_code == 201


def test_edit_excludes_self(client):
    data=client.post('/api/ptp',json=event()).json['event']
    assert client.post('/api/ptp/validate',json=data).status_code == 200
    assert client.put('/api/ptp/'+data['id'],json=data).status_code == 200


@pytest.mark.parametrize('field,value', [('day','2026-02-30'),('team',''),('service',''),('substation',''),('team_type',''),('priority','invalid'),('review','invalid'),('review','revisar'),('notes',5)])
def test_invalid(client,field,value):
    data=event();data[field]=value
    assert client.post('/api/ptp',json=data).status_code == 422
    assert client.get('/api/ptp?month=2026-11').json['events'] == []


def test_review_reason_and_stored_text(client):
    data=event();data.update(review='revisar',notes='Revisar capacidade da equipe',service='<script>alert(1)</script>')
    assert client.post('/api/ptp',json=data).status_code == 201
    assert client.get('/api/ptp?month=2026-11').json['events'][0]['notes'] == data['notes']


def test_vercel_requires_persistent_storage(client,monkeypatch):
    monkeypatch.setenv('VERCEL','1')
    response=client.get('/api/ptp?month=2026-11')
    assert response.status_code == 503
    assert 'DATABASE_URL' in response.json['errors'][0]


def test_bad_requests(client):
    assert client.get('/api/ptp?month=2026-13').status_code == 400
    assert client.post('/api/ptp',json=[]).status_code == 422
    assert client.put('/api/ptp/missing',json=event()).status_code == 404
