"""Structured maintenance indicators stored as revisions in the shared mural table."""
import json
import math
from uuid import uuid4
from flask import Blueprint, jsonify, request
from mural import authorized, database, no_cache

dashboard = Blueprint('dashboard', __name__)
dashboard.after_request(no_cache)
DASHBOARD_LINK = 'urn:man-rd:maintenance-dashboard'
REGIONS = ['GYN', 'MET', 'MOR', 'RIO', 'IPO', 'MBL', 'URU', 'ANA', 'FOR', 'LUZ', 'EQTL GO']


def validate_dashboard(data):
    if not isinstance(data, dict):
        raise ValueError('Informe os indicadores.')
    reference = data.get('reference', '')
    rows = data.get('rows')
    if not isinstance(reference, str) or not 1 <= len(reference.strip()) <= 80:
        raise ValueError('Informe uma referência de até 80 caracteres.')
    if not isinstance(rows, list) or len(rows) != len(REGIONS):
        raise ValueError('Preencha todas as regionais e o consolidado EQTL GO.')
    clean = []
    for code, row in zip(REGIONS, rows):
        if not isinstance(row, dict) or row.get('region') != code:
            raise ValueError('A lista de regionais está inválida.')
        item = {'region': code}
        for field in ['completed', 'efficiency', 'adherence', 'efficacy']:
            value = row.get(field)
            if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value) or not 0 <= value <= (1000 if field == 'efficacy' else 100):
                raise ValueError(f'{code}: indicador {field} inválido.')
            item[field] = round(value, 2)
        clean.append(item)
    return {'reference': reference.strip(), 'rows': clean}


@dashboard.route('/api/mural/dashboard', methods=['GET', 'POST'])
def indicators():
    try:
        if request.method == 'GET':
            rows = database('GET', '?link=eq.' + DASHBOARD_LINK + '&select=text,created_at&order=created_at.desc,id.desc&limit=1')
            if not rows:
                return jsonify(dashboard=None)
            try:
                data = validate_dashboard(json.loads(rows[0]['text']))
            except (ValueError, TypeError, KeyError):
                return jsonify(error='Os indicadores publicados são inválidos. Publique uma versão revisada.'), 503
            return jsonify(dashboard=data, updated_at=rows[0]['created_at'])
        if not authorized():
            return jsonify(error='Informe a chave de edição do mural.'), 401
        if request.content_length and request.content_length > 20000:
            return jsonify(error='Dados muito grandes.'), 413
        data = validate_dashboard(request.get_json(silent=True))
        text = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
        database('POST', '', {'id': str(uuid4()), 'title': 'Indicadores de manutenção', 'text': text, 'link': DASHBOARD_LINK, 'image': ''})
        return jsonify(ok=True), 201
    except ValueError as error:
        return jsonify(error=str(error)), 422
    except RuntimeError as error:
        return jsonify(error=str(error)), 503
