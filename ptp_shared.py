"""Shared calendar storage with transactional writes and optimistic concurrency."""
from datetime import date
import json
import os
import re
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4
from flask import Blueprint, jsonify, request
from mural import authorized, no_cache

shared_ptp = Blueprint('shared_ptp', __name__)
shared_ptp.after_request(no_cache)
FIELDS = ['day','team','substation','team_type','service','priority','review','notes','ose','execution']


def normalize(value):
    return ' '.join(unicodedata.normalize('NFKC', value).lower().split())


def validate(raw):
    if not isinstance(raw, dict):
        raise ValueError('Agendamento inválido.')
    raw = {'ose': '', 'execution': 'programado', **raw}
    data = {}
    for field in FIELDS:
        value = raw.get(field)
        if not isinstance(value, str):
            raise ValueError('Campos do serviço inválidos.')
        value = value.strip()
        if (not value and field not in ('notes','ose')) or len(value) > (3000 if field in ('service','notes') else 160):
            raise ValueError('Preencha os campos obrigatórios e confira o tamanho dos textos.')
        data[field] = value
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', data['day']):
        raise ValueError('Data inválida.')
    date.fromisoformat(data['day'])
    if data['priority'] not in ('baixa','media','alta','urgente') or data['review'] not in ('pendente','coerente','revisar','improcedente') or data['execution'] not in ('programado','em_execucao','concluido','cancelado'):
        raise ValueError('Prioridade, validação ou execução inválida.')
    key = 'ose:'+normalize(data['ose']) if data['ose'] else 'team:'+data['day']+'|'+normalize(data['team'])
    return data, key


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r'[a-zA-Z0-9-]{1,80}', value):
        raise ValueError('Identificador inválido.')
    return value


def version(raw):
    value = raw.get('version') if isinstance(raw, dict) else None
    if type(value) is not int or not 1 <= value <= 2147483646:
        raise ValueError('Versão inválida. Atualize o calendário.')
    return value


def store(method, path, body=None):
    url = os.environ.get('SUPABASE_URL','').rstrip('/')
    key = os.environ.get('SUPABASE_SERVICE_ROLE_KEY','')
    if not url.startswith('https://') or not key:
        raise RuntimeError('Configure SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY na Vercel para compartilhar o cronograma.')
    req = Request(url+'/rest/v1/'+path, method=method, data=json.dumps(body).encode() if body is not None else None,
        headers={'apikey':key,'Authorization':'Bearer '+key,'Content-Type':'application/json'})
    try:
        with urlopen(req, timeout=20) as result:
            return json.loads(result.read())
    except HTTPError as error:
        if error.code in (400,404):
            raise RuntimeError('Verifique a instalação do cronograma no Supabase: execute o arquivo supabase/ptp.sql no SQL Editor.') from None
        raise RuntimeError('Não foi possível acessar o cronograma compartilhado. Tente novamente.') from None
    except (URLError,TimeoutError,ValueError):
        raise RuntimeError('Falha na conexão com o cronograma compartilhado. Seus dados locais foram preservados.') from None


@shared_ptp.before_request
def guard():
    if request.method != 'GET' and not authorized():
        return jsonify(error='Informe a chave de edição do mural no painel de sincronização do cronograma.'),401
    if request.content_length and request.content_length > 2000000:
        return jsonify(error='Lote muito grande. Envie até 100 serviços por vez.'),413


@shared_ptp.errorhandler(ValueError)
def invalid(error):
    return jsonify(error=str(error)),422


@shared_ptp.errorhandler(RuntimeError)
def unavailable(error):
    return jsonify(error=str(error)),503


@shared_ptp.get('/api/ptp')
def list_events():
    after = request.args.get('after','')
    query = {'select':'id,version,data','order':'id.asc','limit':'250'}
    if after:
        query['id']='gt.'+identifier(after)
    rows = store('GET','ptp_events?'+urlencode(query))
    return jsonify(events=[{**row['data'],'id':row['id'],'version':row['version']} for row in rows],next=rows[-1]['id'] if len(rows)==250 else None)


def rpc_result(name, body):
    result = store('POST','rpc/'+name,body)
    return jsonify(result),409 if result.get('error') else 200


@shared_ptp.post('/api/ptp')
def create_event():
    data,key=validate(request.get_json(silent=True))
    return rpc_result('ptp_save',{'p_id':str(uuid4()),'p_key':key,'p_data':data,'p_version':None})


@shared_ptp.route('/api/ptp/<event_id>',methods=['PUT','DELETE'])
def change_event(event_id):
    identifier(event_id)
    raw=request.get_json(silent=True)
    expected=version(raw)
    if request.method=='DELETE':
        return rpc_result('ptp_delete',{'p_id':event_id,'p_version':expected})
    data,key=validate(raw)
    return rpc_result('ptp_save',{'p_id':event_id,'p_key':key,'p_data':data,'p_version':expected})


@shared_ptp.post('/api/ptp/validate')
def check_event():
    raw=request.get_json(silent=True)
    data,key=validate(raw)
    query={'select':'id','record_key':'eq.'+key,'limit':'1'}
    rows=store('GET','ptp_events?'+urlencode(query))
    if rows and rows[0]['id'] != raw.get('id'):
        return jsonify(error='OSE já cadastrada, ou equipe sem OSE repetida neste dia.'),409
    return jsonify(message='Campos completos e sem duplicidade encontrada. A conferência técnica deve ser registrada na validação de coerência.')


@shared_ptp.post('/api/ptp/import')
def import_events():
    raw=request.get_json(silent=True)
    if not isinstance(raw,dict) or raw.get('mode') not in ('local','backup','spreadsheet') or not isinstance(raw.get('records'),list) or not 1 <= len(raw['records']) <= 100:
        raise ValueError('Envie de 1 a 100 serviços por lote.')
    records=[]
    for item in raw['records']:
        data,key=validate(item)
        records.append({'id':identifier(item['id']) if 'id' in item else str(uuid4()),'record_key':key,'data':data})
    return rpc_result('ptp_import',{'p_records':records,'p_mode':raw['mode']})
