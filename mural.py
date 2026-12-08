"""Shared mural via Supabase REST; privileged credentials never reach the browser."""
import base64
import binascii
import hmac
import json
import os
from io import BytesIO
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4, uuid5, NAMESPACE_URL

from flask import Blueprint, jsonify, request, Response
from PIL import Image
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

mural = Blueprint('mural', __name__)
REPORT_LINK = 'urn:man-rd:maintenance-report'


def database(method, query='', body=None):
    url = os.environ.get('SUPABASE_URL', '').rstrip('/')
    key = os.environ.get('SUPABASE_SERVICE_ROLE_KEY', '')
    if not url or not key:
        raise RuntimeError('Mural compartilhado ainda não configurado. Configure a conexão Supabase na Vercel.')
    if urlsplit(url).scheme != 'https':
        raise RuntimeError('A conexão Supabase deve usar HTTPS.')
    headers = {'apikey': key, 'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json',
               'Prefer': 'resolution=ignore-duplicates,return=minimal'}
    req = Request(url + '/rest/v1/home_posts' + query, data=json.dumps(body).encode() if body is not None else None,
                  headers=headers, method=method)
    try:
        with urlopen(req, timeout=15) as result:
            raw = result.read()
            return json.loads(raw) if raw else None
    except (HTTPError, URLError, TimeoutError, ValueError):
        raise RuntimeError('Não foi possível acessar o mural compartilhado. Verifique a conexão e a tabela home_posts no Supabase.') from None


@mural.after_request
def no_cache(response):
    response.headers['Cache-Control'] = 'no-store'
    return response


EDITOR_COOKIE = 'man_rd_editor'
EDITOR_MAX_AGE = 30 * 24 * 60 * 60


def key_authorized():
    expected = os.environ.get('MURAL_ADMIN_TOKEN', '')
    supplied = request.headers.get('X-Mural-Token', '')
    return bool(expected and supplied and hmac.compare_digest(expected.encode(), supplied.encode()))


def editor_serializer():
    return URLSafeTimedSerializer(os.environ['MURAL_ADMIN_TOKEN'], salt='man-rd-editor-v1')


def authorized():
    if key_authorized():
        return True
    if not os.environ.get('MURAL_ADMIN_TOKEN'):
        return False
    try:
        return editor_serializer().loads(request.cookies.get(EDITOR_COOKIE, ''), max_age=EDITOR_MAX_AGE) == 'editor'
    except (BadSignature, SignatureExpired):
        return False


def validate(data):
    if not isinstance(data, dict):
        raise ValueError('Conteúdo inválido.')
    post = {}
    for field, limit in [('title', 120), ('text', 3000), ('link', 2000), ('image', 1800000)]:
        value = data.get(field, '')
        if not isinstance(value, str) or len(value) > limit:
            raise ValueError('Conteúdo muito grande ou inválido. Reduza o texto ou o print.')
        post[field] = value.strip()
    if not post['title']:
        raise ValueError('Informe o título.')
    if post['link']:
        url = urlsplit(post['link'])
        if url.scheme not in ('http', 'https') or not url.netloc:
            raise ValueError('Use um link HTTP ou HTTPS válido.')
    if post['image']:
        try:
            prefix, encoded = post['image'].split(',', 1)
            if prefix != 'data:image/jpeg;base64':
                raise ValueError()
            binary = base64.b64decode(encoded, validate=True)
            with Image.open(BytesIO(binary)) as image:
                if image.format != 'JPEG' or max(image.size) > 1600:
                    raise ValueError()
                image.verify()
        except (ValueError, OSError, binascii.Error):
            raise ValueError('Print inválido. Selecione novamente a imagem.') from None
    # Identical retries/imports cannot create duplicate posts.
    post['id'] = str(uuid5(NAMESPACE_URL, json.dumps(post, sort_keys=True, ensure_ascii=False)))
    return post


@mural.route('/api/mural', methods=['GET', 'POST'])
def posts():
    try:
        if request.method == 'GET':
            rows = database('GET', '?link=neq.' + REPORT_LINK + '&link=neq.urn:man-rd:maintenance-dashboard&select=id,title,text,link,created_at,has_image&order=created_at.desc,id.desc&limit=1000')
            return jsonify(posts=rows)
        if not authorized():
            return jsonify(error='Informe a chave de edição do mural configurada pelo administrador.'), 401
        if request.content_length and request.content_length > 2000000:
            return jsonify(error='Print muito grande. Reduza o tamanho da imagem.'), 413
        post = validate(request.get_json(silent=True))
        database('POST', '?on_conflict=id', post)
        return jsonify(id=post['id']), 201
    except ValueError as error:
        return jsonify(error=str(error)), 422
    except RuntimeError as error:
        return jsonify(error=str(error)), 503


@mural.route('/api/mural/<uuid:post_id>', methods=['DELETE'])
def delete_post(post_id):
    if not authorized():
        return jsonify(error='Informe a chave de edição do mural.'), 401
    try:
        database('DELETE', '?id=eq.' + str(post_id))
        return '', 204
    except RuntimeError as error:
        return jsonify(error=str(error)), 503


@mural.get('/api/mural/<uuid:post_id>/image')
def post_image(post_id):
    try:
        rows = database('GET', '?select=image&id=eq.' + str(post_id))
        if not rows or not rows[0].get('image'):
            return '', 404
        return Response(base64.b64decode(rows[0]['image'].split(',', 1)[1]), mimetype='image/jpeg')
    except (RuntimeError, ValueError, KeyError, IndexError):
        return '', 503


@mural.route('/api/mural/report', methods=['GET', 'POST'])
def maintenance_report():
    try:
        if request.method == 'GET':
            rows = database('GET', '?link=eq.' + REPORT_LINK + '&select=id,title,text,created_at&order=created_at.desc,id.desc&limit=1')
            return jsonify(report=rows[0] if rows else None)
        if not authorized():
            return jsonify(error='Informe a chave de edição do mural para atualizar o relatório.'), 401
        if request.content_length and request.content_length > 2000000:
            return jsonify(error='Print muito grande. Reduza o tamanho da imagem.'), 413
        post = validate(request.get_json(silent=True))
        if not post['image']:
            return jsonify(error='Selecione o print do relatório.'), 422
        post['id'] = str(uuid4())
        post['link'] = REPORT_LINK
        # Insert a revision atomically: failures never remove the previous report.
        database('POST', '', post)
        return jsonify(id=post['id']), 201
    except ValueError as error:
        return jsonify(error=str(error)), 422
    except RuntimeError as error:
        return jsonify(error=str(error)), 503
