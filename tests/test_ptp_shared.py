from unittest.mock import patch
import pytest
from app import app
from ptp_shared import validate


def event(**kwargs):
    return dict(day='2026-12-07',team='RD A',substation='XAV 01',team_type='Poda',service='PODA MT/LV',priority='media',review='pendente',notes='',ose='600001',execution='programado',**kwargs)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv('MURAL_ADMIN_TOKEN','edit')
    return app.test_client()


def test_read_and_pagination(client):
    rows=[{'id':f'{i:04}', 'version':1, 'data':event()} for i in range(250)]
    with patch('ptp_shared.store',return_value=rows) as store:
        response=client.get('/api/ptp?after=0000')
        assert response.status_code==200
        assert response.json['next']=='0249'
        assert response.json['events'][0]['day']=='2026-12-07'
        assert 'id=gt.0000' in store.call_args.args[1]
        assert response.headers['Cache-Control']=='no-store'


@pytest.mark.parametrize('method,path', [('post','/api/ptp'),('put','/api/ptp/id'),('delete','/api/ptp/id'),('post','/api/ptp/import')])
def test_writes_require_token(client,method,path):
    with patch('ptp_shared.store') as store:
        assert getattr(client,method)(path,json=event()).status_code==401
        store.assert_not_called()


def test_server_duplicate_and_stale_version(client):
    with patch('ptp_shared.store',return_value={'error':'Conflito', 'conflict':True}) as store:
        response=client.put('/api/ptp/id',json=event(version=3),headers={'X-Mural-Token':'edit','X-PTP-Actor':'Leonardo'})
        assert response.status_code==409
        assert store.call_args.args[2]['p_args']['p_version']==3
        assert store.call_args.args[2]['p_args']['p_key']=='ose:600001'
        assert client.delete('/api/ptp/id',json={'version':True},headers={'X-Mural-Token':'edit','X-PTP-Actor':'Leonardo'}).status_code==422


def test_import_validation_before_write(client):
    with patch('ptp_shared.store') as store:
        raw=event();raw['day']='2026-02-30'
        response=client.post('/api/ptp/import',json={'mode':'local','records':[event(id='local-1'),raw]},headers={'X-Mural-Token':'edit','X-PTP-Actor':'Leonardo'})
        assert response.status_code==422
        store.assert_not_called()


def test_import_modes_and_result(client):
    result={'inserted':1,'duplicates':1,'conflicts':[{'ose':'600003','team':'RD A','day':'2026-12-07'}]}
    with patch('ptp_shared.store',return_value=result) as store:
        response=client.post('/api/ptp/import',json={'mode':'local','records':[event(id='local-1',version=4)]},headers={'X-Mural-Token':'edit','X-PTP-Actor':'Leonardo'})
        assert response.json==result
        record=store.call_args.args[2]['p_args']['p_records'][0]
        assert record['id']=='local-1'
        assert 'version' not in record['data']


def test_normalized_ose_and_legacy_execution():
    raw=event();raw['ose']='  ＡＢＣ  123 ';raw.pop('execution')
    data,key=validate(raw)
    assert key=='ose:abc 123'
    assert data['execution']=='programado'
    raw['ose']='';raw['team']=' RD   A '
    assert validate(raw)[1]=='team:2026-12-07|rd a'


def test_actor_required_and_forwarded(client):
    with patch('ptp_shared.store',return_value={'ok':True}) as store:
        assert client.post('/api/ptp',json=event(),headers={'X-Mural-Token':'edit'}).status_code==422
        store.assert_not_called()
        response=client.post('/api/ptp',json=event(),headers={'X-Mural-Token':'edit','X-PTP-Actor':'Jo%C3%A3o'})
        assert response.status_code==200
        assert store.call_args.args[1]=='rpc/ptp_mutate'
        assert store.call_args.args[2]['p_actor']=='João'


def test_revision_history_and_restore(client):
    with patch('ptp_shared.store',return_value=[{'version':42}]) as store:
        assert client.get('/api/ptp/revision').json['revision']=='42'
    with patch('ptp_shared.store',side_effect=[[{'version':4}],[{'id':1,'event_id':'x'}]]):
        result=client.get('/api/ptp/x/history').json
        assert result['current_version']==4 and result['history'][0]['id']==1
    with patch('ptp_shared.store',return_value={'ok':True}) as store:
        result=client.post('/api/ptp/x/restore',json={'version':4,'history_id':1},headers={'X-Mural-Token':'edit','X-PTP-Actor':'Ana'})
        assert result.status_code==200
        assert store.call_args.args[2]['p_operation']=='restore'
    assert client.get('/api/ptp/history?before=invalid').status_code==422
    assert client.post('/api/ptp/x/restore',json={'version':4,'history_id':-1},headers={'X-Mural-Token':'edit','X-PTP-Actor':'Ana'}).status_code==422
