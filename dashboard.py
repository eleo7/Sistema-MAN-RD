"""Structured maintenance indicators stored as revisions in the shared mural table."""
import json
import math
import re
import os
import base64
from hashlib import sha256
from io import BytesIO
from datetime import datetime
from zoneinfo import ZoneInfo
from PIL import Image
from itsdangerous import URLSafeTimedSerializer, BadData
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
            rows = database('GET', '?link=eq.' + DASHBOARD_LINK + '&select=id,text,created_at,has_image&order=created_at.desc,id.desc&limit=1')
            if not rows:
                return jsonify(dashboard=None)
            try:
                stored = json.loads(rows[0]['text'])
                data = validate_dashboard(stored)
            except (ValueError, TypeError, KeyError):
                return jsonify(error='Os indicadores publicados são inválidos. Publique uma versão revisada.'), 503
            return jsonify(dashboard=data, source=stored.get('source'), updated_at=rows[0]['created_at'], image_url=('/api/mural/' + rows[0]['id'] + '/image') if rows[0].get('has_image') else None)
        if not authorized():
            return jsonify(error='Informe a chave de edição do mural.'), 401
        if request.content_length and request.content_length > 2000000:
            return jsonify(error='Dados muito grandes.'), 413
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            raise ValueError('Importe o Excel do BI para atualizar os indicadores.')
        try:
            proof = extraction_signer().loads(payload.get('proof', ''), max_age=1800)
        except BadData:
            raise ValueError('Importe o arquivo e confira os dados antes de publicar. A conferência vale por 30 minutos.')
        image = payload.get('image', '')
        if not isinstance(image, str) or sha256(image.encode()).hexdigest() != proof['image_hash']:
            raise ValueError('O print foi alterado. Faça a leitura novamente.')
        data = validate_dashboard(proof['dashboard'])
        if proof.get('source'):
            data['source'] = proof['source']
        text = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
        database('POST', '', {'id': str(uuid4()), 'title': 'Indicadores de manutenção', 'text': text, 'link': DASHBOARD_LINK, 'image': image})
        return jsonify(ok=True), 201
    except ValueError as error:
        return jsonify(error=str(error)), 422
    except RuntimeError as error:
        return jsonify(error=str(error)), 503


def extraction_signer():
    return URLSafeTimedSerializer(os.environ['MURAL_ADMIN_TOKEN'], salt='dashboard-print-v1')


def read_print(text):
    """Parse the browser's OCR transcript; never guess missing digits or values."""
    if not isinstance(text, str) or not text.strip() or len(text) > 50000:
        raise ValueError('Não foi possível ler o print. Envie a tabela completa e nítida.')
    found = {}
    region_pattern = r'^\s*(?:\d{1,2}[.\s-]*)?(' + '|'.join(REGIONS[:-1]) + r'|EQTL\s+GO)\b(.*)$'
    for line in text.upper().splitlines():
        # A common OCR label omission; require the known row number as corroboration.
        # Numeric indicators are never repaired or inferred.
        line = re.sub(r'^\s*10[.\s-]+LZ\b', '10.LUZ', line)
        match = re.match(region_pattern, line)
        if not match:
            continue
        region = re.sub(r'\s+', ' ', match[1])
        if region in found:
            raise ValueError(f'{region}: leitura duplicada. Envie apenas uma tabela.')
        values = re.findall(r'(\d{1,3}[,.]\d{1,2})\s*%', match[2])
        last = re.search(r'%[^\d]*?(\d{1,3}[,.]\d{1,2})\s*$', match[2])
        if len(values) != 3 or not last:
            raise ValueError(f'{region}: não foi possível ler os quatro indicadores. Envie um print mais nítido.')
        numbers = [float(value.replace(',', '.')) for value in values + [last[1]]]
        found[region] = dict(zip(['completed', 'efficiency', 'adherence', 'efficacy'], numbers), region=region)
    missing = [region for region in REGIONS if region not in found]
    if missing:
        raise ValueError('Print incompleto ou ilegível. Regionais não identificadas: ' + ', '.join(missing) + '.')
    return validate_dashboard({'reference': 'Print enviado em ' + datetime.now(ZoneInfo('America/Sao_Paulo')).strftime('%d/%m/%Y %H:%M'), 'rows': [found[region] for region in REGIONS]})


@dashboard.post('/api/mural/dashboard/extract')
def extract():
    if not authorized():
        return jsonify(error='Informe a chave de edição em Configurações.'), 401
    if request.content_length and request.content_length > 2000000:
        return jsonify(error='Print muito grande. Use uma imagem de até 1,3 MB.'), 413
    try:
        upload = request.files.get('image')
        if not upload:
            raise ValueError('Selecione o print dos indicadores.')
        raw = upload.read(1300001)
        if len(raw) > 1300000:
            raise ValueError('Use um print de até 1,3 MB.')
        try:
            with Image.open(BytesIO(raw)) as picture:
                if picture.format not in ('PNG', 'JPEG', 'WEBP') or picture.width * picture.height > 16000000:
                    raise ValueError('Use uma imagem PNG, JPG ou WebP de até 16 megapixels.')
                picture.load()
                # Store a consistent format compatible with the existing shared image endpoint.
                canvas = Image.new('RGB', picture.size, 'white')
                rgba = picture.convert('RGBA')
                canvas.paste(rgba, mask=rgba.getchannel('A'))
                out = BytesIO()
                canvas.save(out, format='JPEG', quality=95)
        except (OSError, Image.DecompressionBombError):
            raise ValueError('Arquivo de imagem inválido.') from None
        image = 'data:image/jpeg;base64,' + base64.b64encode(out.getvalue()).decode()
        if len(image) > 1800000:
            raise ValueError('Print muito grande para salvar. Recorte apenas a tabela e envie novamente.')
        data = read_print(request.form.get('ocr_text'))
        proof = extraction_signer().dumps({'dashboard': data, 'image_hash': sha256(image.encode()).hexdigest()})
        return jsonify(dashboard=data, image=image, proof=proof)
    except ValueError as error:
        return jsonify(error=str(error)), 422
    except RuntimeError as error:
        return jsonify(error=str(error)), 503


@dashboard.post('/api/mural/dashboard/import-excel')
def import_excel():
    from dashboard_excel import read_excel
    if not authorized():
        return jsonify(error='Informe a chave de edição em Configurações.'), 401
    if request.content_length and request.content_length > 3200000:
        return jsonify(error='Use um Excel de até 3 MB.'), 413
    try:
        upload = request.files.get('file')
        if not upload or not upload.filename.lower().endswith('.xlsx'):
            raise ValueError('Selecione um arquivo .xlsx exportado do painel de indicadores do BI.')
        raw = upload.read(3000001)
        if len(raw) > 3000000:
            raise ValueError('Use um Excel de até 3 MB.')
        rows, sheet = read_excel(raw)
        timestamp = datetime.now(ZoneInfo('America/Sao_Paulo')).strftime('%d/%m/%Y %H:%M')
        data = validate_dashboard({'reference': 'Excel do BI importado em ' + timestamp, 'rows': rows})
        source = {'type': 'excel-bi', 'filename': upload.filename.replace('\\', '/').split('/')[-1][:120],
                  'sheet': sheet[:80], 'sha256': sha256(raw).hexdigest()}
        proof = extraction_signer().dumps({'dashboard': data, 'image_hash': sha256(b'').hexdigest(), 'source': source})
        return jsonify(dashboard=data, source=source, image='', proof=proof)
    except ValueError as error:
        return jsonify(error=str(error)), 422
